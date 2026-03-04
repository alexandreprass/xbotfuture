"""
Fast Evaluator - Tests 100+ parameter combinations in seconds.
Uses cached ML predictions from HFTBrain_cacher backtest.

Workflow:
1. Run ONE backtest with HFTBrain_cacher to generate prediction cache
2. Run this script to test many parameter combos without retraining

Usage:
    python fast_evaluator.py [num_combos] [output_file]
"""

import os
import sys
import pickle
import random
import json
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import talib.abstract as ta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(BASE_DIR, "user_data", "strategies", "prediction_cache")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

# Parameter space - NARROWED based on Round 2 winners (v58, v55, v43, v48)
# Winners: ENTRY_SCORE=9, ML_CONF=1.0-1.3, LEV=2-3, MIN_HOLD=8-11, ~80-130 trades
PARAM_SPACE = {
    "ENTRY_SCORE_MIN": {"min": 8, "max": 9, "type": "int"},
    "ML_CONFIDENCE": {"min": 0.9, "max": 1.3, "step": 0.1, "type": "float"},
    "TP_TREND": {"min": 0.020, "max": 0.032, "step": 0.002, "type": "float"},
    "TP_RANGE": {"min": 0.012, "max": 0.018, "step": 0.002, "type": "float"},
    "TP_VOLATILE": {"min": 0.028, "max": 0.040, "step": 0.002, "type": "float"},
    "SL_TREND": {"min": -0.028, "max": -0.020, "step": 0.002, "type": "float"},
    "SL_RANGE": {"min": -0.023, "max": -0.015, "step": 0.002, "type": "float"},
    "SL_VOLATILE": {"min": -0.035, "max": -0.025, "step": 0.005, "type": "float"},
    "ADX_TREND": {"min": 25, "max": 30, "type": "int"},
    "BB_WIDTH_RANGE": {"min": 0.020, "max": 0.030, "step": 0.005, "type": "float"},
    "VOL_SPIKE": {"min": 2.3, "max": 2.8, "step": 0.1, "type": "float"},
    "LEVERAGE": {"min": 2, "max": 3, "type": "int"},
    "MAX_HOLD_CANDLES": {"min": 90, "max": 130, "type": "int"},
    "MIN_HOLD_CANDLES": {"min": 8, "max": 12, "type": "int"},
    "TRAIL_TRIGGER": {"min": 0.007, "max": 0.012, "step": 0.001, "type": "float"},
    "TRAIL_OFFSET": {"min": 0.004, "max": 0.008, "step": 0.001, "type": "float"},
}

INITIAL_WALLET = 10000.0
STAKE_PCT = 0.01  # 1% per trade
MAX_OPEN_TRADES = 20
CANDLE_MINUTES = 5


def sample_params(seed=None):
    if seed is not None:
        random.seed(seed)
    params = {}
    for name, spec in PARAM_SPACE.items():
        if spec["type"] == "int":
            params[name] = random.randint(spec["min"], spec["max"])
        else:
            step = spec.get("step", 0.001)
            steps = int((spec["max"] - spec["min"]) / step)
            params[name] = round(spec["min"] + random.randint(0, steps) * step, 3)
    params["TP_VOLATILE"] = max(params["TP_VOLATILE"], params["TP_TREND"])
    params["TP_TREND"] = max(params["TP_TREND"], params["TP_RANGE"])
    params["SL_VOLATILE"] = min(params["SL_VOLATILE"], params["SL_TREND"])
    params["SL_TREND"] = min(params["SL_TREND"], params["SL_RANGE"])
    return params


def load_cache():
    """Load all cached dataframes and precompute expensive indicators."""
    if not os.path.exists(CACHE_DIR):
        print(f"[ERROR] Cache dir not found: {CACHE_DIR}")
        print("Run HFTBrain_cacher backtest first!")
        sys.exit(1)

    cache_files = [f for f in os.listdir(CACHE_DIR) if f.endswith(".pkl")]
    if not cache_files:
        print("[ERROR] No cache files found")
        sys.exit(1)

    pair_data = {}
    for cf in cache_files:
        df = pd.read_pickle(os.path.join(CACHE_DIR, cf))
        # Precompute expensive TA indicators ONCE
        atr14 = ta.ATR(df, timeperiod=14)
        df["_atr_pct"] = atr14 / (df["close"] + 1e-9)
        df["_atr_pct_ma50"] = df["_atr_pct"].rolling(50).mean()
        bb = ta.BBANDS(df, timeperiod=20, nbdevup=2.0, nbdevdn=2.0)
        df["_bb_width"] = (bb["upperband"] - bb["lowerband"]) / (df["close"] + 1e-9)
        pair_data[cf.replace(".pkl", "")] = df
        print(f"  Loaded {cf}: {len(df)} rows")

    return pair_data


def recompute_regime(df, params):
    """Recompute regime with variable thresholds (FAST - uses precomputed indicators)."""
    adx = df["adx14"]
    vol_ratio = df["vol_ratio"]

    is_trending = adx > params["ADX_TREND"]
    is_volatile = (vol_ratio > params["VOL_SPIKE"]) | (df["_atr_pct"] > df["_atr_pct_ma50"] * 1.5)
    is_ranging = (~is_trending) & (df["_bb_width"] < params["BB_WIDTH_RANGE"])

    regime = pd.Series(0, index=df.index)
    regime[is_ranging] = 0
    regime[is_trending] = 1
    regime[is_volatile] = 2
    return regime


def simulate_strategy(pair_data, params):
    """Simulate a full trading strategy across all pairs."""
    wallet = INITIAL_WALLET
    trades = []
    open_trades = []  # List of (pair, entry_time, entry_price, side, leverage, entry_idx)

    # Merge all pairs into a timeline
    all_candles = []
    for pair_key, df in pair_data.items():
        df = df.copy()
        df["pair"] = pair_key
        # Recompute regime with these params
        df["regime"] = recompute_regime(df, params)
        all_candles.append(df)

    # Sort by date across all pairs
    combined = pd.concat(all_candles, ignore_index=True)
    combined.sort_values("date", inplace=True)

    # Group by date for candle-by-candle processing
    ml_min = params["ML_CONFIDENCE"] / 100
    min_score = params["ENTRY_SCORE_MIN"]
    leverage = params["LEVERAGE"]

    # Process each pair independently for simplicity
    total_profit = 0
    total_trades = 0
    wins = 0
    losses = 0
    total_duration = 0

    for pair_key, df in pair_data.items():
        if len(df) < 10:
            continue

        df = df.copy().reset_index(drop=True)
        df["regime"] = recompute_regime(df, params)

        pair_trades = []
        pair_open = []  # (entry_idx, entry_price, side)

        for i in range(len(df)):
            row = df.iloc[i]

            # Check exits for open trades
            new_open = []
            for t in pair_open:
                entry_idx, entry_price, side = t
                candles_held = i - entry_idx

                if side == "long":
                    pnl_pct = (row["close"] / entry_price - 1) * leverage
                else:
                    pnl_pct = (1 - row["close"] / entry_price) * leverage

                regime = int(row["regime"])
                exit_reason = None

                # MIN_HOLD protection (stoploss disabled)
                if candles_held < params["MIN_HOLD_CANDLES"]:
                    new_open.append(t)
                    continue

                # Stoploss check
                if regime == 2:
                    sl = params["SL_VOLATILE"]
                elif regime == 1:
                    sl = params["SL_TREND"]
                else:
                    sl = params["SL_RANGE"]

                # Trailing stoploss
                if pnl_pct > params["TRAIL_TRIGGER"]:
                    trail_sl = -(pnl_pct - params["TRAIL_OFFSET"])
                    sl = max(sl, trail_sl)

                if pnl_pct <= sl:
                    exit_reason = "stoploss"

                # Take profit
                if regime == 2:
                    tp = params["TP_VOLATILE"]
                elif regime == 1:
                    tp = params["TP_TREND"]
                else:
                    tp = params["TP_RANGE"]

                if pnl_pct >= tp:
                    exit_reason = "takeprofit"

                # Timeout
                if candles_held > params["MAX_HOLD_CANDLES"] and pnl_pct < 0.002:
                    exit_reason = "timeout"

                # ML reversal
                if candles_held > params["MIN_HOLD_CANDLES"] * 2:
                    ml = row["ml_pred"]
                    if side == "short" and ml > 0.008 and pnl_pct < -0.005:
                        exit_reason = "ml_reversal"
                    elif side == "long" and ml < -0.008 and pnl_pct < -0.005:
                        exit_reason = "ml_reversal"

                if exit_reason:
                    # Close trade
                    stake = INITIAL_WALLET * STAKE_PCT
                    trade_profit = stake * pnl_pct
                    total_profit += trade_profit
                    total_trades += 1
                    total_duration += candles_held * CANDLE_MINUTES
                    if pnl_pct > 0:
                        wins += 1
                    else:
                        losses += 1
                else:
                    new_open.append(t)

            pair_open = new_open

            # Check entries (respect max open trades globally - approximated per pair)
            max_per_pair = max(1, MAX_OPEN_TRADES // max(len(pair_data), 1))
            if len(pair_open) < max_per_pair:
                do_predict = row.get("do_predict", 0)
                if do_predict != 1:
                    continue

                # Long entry
                if (row["long_score"] >= min_score and
                    row["ml_pred"] > ml_min and
                    row["vol_ratio"] > 1.0):
                    pair_open.append((i, row["close"], "long"))

                # Short entry
                elif (row["short_score"] >= min_score and
                      row["ml_pred"] < -ml_min and
                      row["vol_ratio"] > 1.0):
                    pair_open.append((i, row["close"], "short"))

    # Calculate results
    profit_pct = (total_profit / INITIAL_WALLET) * 100
    win_rate = (wins / max(total_trades, 1)) * 100
    avg_dur_min = total_duration / max(total_trades, 1)
    avg_dur_str = f"{int(avg_dur_min // 60)}:{int(avg_dur_min % 60):02d}"

    return {
        "profit_pct": round(profit_pct, 2),
        "total_trades": total_trades,
        "wins": wins,
        "losses": losses,
        "win_rate": round(win_rate, 1),
        "avg_duration": avg_dur_str,
    }


def main():
    num_combos = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    output_file = sys.argv[2] if len(sys.argv) > 2 else None

    print(f"=== Fast Evaluator: Testing {num_combos} parameter combos ===")
    print(f"Loading prediction cache...")
    pair_data = load_cache()
    print(f"Loaded {len(pair_data)} pairs\n")

    results = []
    best_profit = -999
    best_params = None

    for i in range(num_combos):
        seed = (i + 100) * 137 + 42  # Different seed range than generator
        params = sample_params(seed)

        result = simulate_strategy(pair_data, params)
        result["version"] = f"fast_v{i+1}"
        result["params"] = params
        results.append(result)

        emoji = "+" if result["profit_pct"] > 0 else ""
        print(f"  [{i+1}/{num_combos}] fast_v{i+1} = {emoji}{result['profit_pct']:.2f}% | "
              f"{result['total_trades']} trades | WR: {result['win_rate']:.1f}% | "
              f"dur: {result['avg_duration']}")

        if result["profit_pct"] > best_profit:
            best_profit = result["profit_pct"]
            best_params = params
            best_version = f"fast_v{i+1}"

    # Sort by profit
    results.sort(key=lambda x: x["profit_pct"], reverse=True)

    print(f"\n{'='*60}")
    print(f"TOP 10 RESULTS")
    print(f"{'='*60}")
    for r in results[:10]:
        emoji = "+" if r["profit_pct"] > 0 else ""
        print(f"  {r['version']:12s} = {emoji}{r['profit_pct']:7.2f}% | "
              f"{r['total_trades']:4d} trades | WR: {r['win_rate']:5.1f}% | "
              f"dur: {r['avg_duration']}")

    print(f"\nBest: {best_version} = {best_profit:.2f}%")
    print(f"Best params: {json.dumps(best_params, indent=2)}")

    # Save results
    os.makedirs(RESULTS_DIR, exist_ok=True)
    results_file = output_file or os.path.join(RESULTS_DIR, "fast_eval_results.json")
    with open(results_file, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved to {results_file}")

    # Append to test_results.md
    md_file = os.path.join(RESULTS_DIR, "test_results.md")
    with open(md_file, "a", encoding="utf-8") as f:
        f.write(f"\n\n{'='*60}\n")
        f.write(f"FAST EVALUATION - {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"({num_combos} combos tested in seconds)\n")
        f.write(f"{'='*60}\n\n")
        for r in results[:20]:
            emoji = "+" if r["profit_pct"] > 0 else ""
            f.write(f"{r['version']:12s} = {emoji}{r['profit_pct']:.2f}% | "
                    f"{r['total_trades']} trades | WR: {r['win_rate']:.1f}% | "
                    f"dur: {r['avg_duration']}\n")
        f.write(f"\nBest params:\n{json.dumps(best_params, indent=2)}\n")


if __name__ == "__main__":
    main()
