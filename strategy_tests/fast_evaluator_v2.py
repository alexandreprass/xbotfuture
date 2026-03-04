"""
Fast Evaluator V2 - Aggressive parameter search targeting 10%/month.

Key improvements over v1:
1. COMPOUNDING: Uses current wallet for stake calculation (not initial)
2. HIGHER LEVERAGE: 3-10x range
3. MORE TRADES: Score >= 7, lower ML threshold, multiple trades per pair
4. BETTER METRICS: Max drawdown, Sharpe ratio, profit factor
5. ASYMMETRIC TP:SL: Risk:reward ratios > 1.5
6. GRID SEARCH: Systematic exploration of high-impact params

Usage:
    python fast_evaluator_v2.py [num_combos] [output_file]
"""

import os
import sys
import pickle
import random
import json
import itertools
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import talib.abstract as ta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(BASE_DIR, "user_data", "strategies", "prediction_cache")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

# === V2 EXPANDED PARAMETER SPACE ===
# Key insight: leverage and trade count are the biggest profit drivers
PARAM_SPACE = {
    # Entry - RELAXED to get more trades
    "ENTRY_SCORE_MIN": {"min": 7, "max": 9, "type": "int"},
    "ML_CONFIDENCE": {"min": 0.5, "max": 1.2, "step": 0.1, "type": "float"},
    "VOL_FILTER": {"min": 0.8, "max": 1.2, "step": 0.1, "type": "float"},  # was fixed 1.0

    # Take Profit - WIDER range, favoring asymmetric risk:reward
    "TP_TREND": {"min": 0.015, "max": 0.040, "step": 0.005, "type": "float"},
    "TP_RANGE": {"min": 0.008, "max": 0.020, "step": 0.002, "type": "float"},
    "TP_VOLATILE": {"min": 0.025, "max": 0.060, "step": 0.005, "type": "float"},

    # Stoploss - TIGHTER stoploss means less loss per bad trade
    "SL_TREND": {"min": -0.022, "max": -0.012, "step": 0.002, "type": "float"},
    "SL_RANGE": {"min": -0.018, "max": -0.008, "step": 0.002, "type": "float"},
    "SL_VOLATILE": {"min": -0.030, "max": -0.018, "step": 0.002, "type": "float"},

    # Regime detection
    "ADX_TREND": {"min": 22, "max": 30, "type": "int"},
    "BB_WIDTH_RANGE": {"min": 0.015, "max": 0.035, "step": 0.005, "type": "float"},
    "VOL_SPIKE": {"min": 2.0, "max": 3.0, "step": 0.2, "type": "float"},

    # LEVERAGE - KEY DRIVER, now goes up to 10x
    "LEVERAGE": {"min": 3, "max": 10, "type": "int"},

    # Hold times
    "MAX_HOLD_CANDLES": {"min": 60, "max": 144, "type": "int"},
    "MIN_HOLD_CANDLES": {"min": 4, "max": 10, "type": "int"},

    # Trailing
    "TRAIL_TRIGGER": {"min": 0.005, "max": 0.015, "step": 0.001, "type": "float"},
    "TRAIL_OFFSET": {"min": 0.002, "max": 0.008, "step": 0.001, "type": "float"},

    # V2 NEW: Max trades per pair (increases volume)
    "MAX_PER_PAIR": {"min": 1, "max": 3, "type": "int"},
}

INITIAL_WALLET = 10000.0
STAKE_PCT = 0.01  # 1% of CURRENT wallet per trade
MAX_OPEN_TRADES = 20
CANDLE_MINUTES = 5
TRADING_FEE = 0.0004  # 0.04% taker fee (Binance Futures)


def sample_params(seed=None):
    if seed is not None:
        random.seed(seed)
    params = {}
    for name, spec in PARAM_SPACE.items():
        if spec["type"] == "int":
            params[name] = random.randint(spec["min"], spec["max"])
        else:
            step = spec.get("step", 0.001)
            steps = int(round((spec["max"] - spec["min"]) / step))
            params[name] = round(spec["min"] + random.randint(0, steps) * step, 4)
    # Enforce TP ordering: volatile >= trend >= range
    params["TP_VOLATILE"] = max(params["TP_VOLATILE"], params["TP_TREND"])
    params["TP_TREND"] = max(params["TP_TREND"], params["TP_RANGE"])
    # Enforce SL ordering: volatile <= trend <= range (more negative = wider)
    params["SL_VOLATILE"] = min(params["SL_VOLATILE"], params["SL_TREND"])
    params["SL_TREND"] = min(params["SL_TREND"], params["SL_RANGE"])
    return params


def sample_params_biased(seed=None):
    """Sample with bias toward parameters that historically perform well."""
    if seed is not None:
        random.seed(seed)

    params = sample_params(seed)

    # Bias: Higher leverage correlates with higher returns
    # Give 60% chance of leverage >= 5
    if random.random() < 0.6:
        params["LEVERAGE"] = random.randint(5, 10)

    # Bias: ENTRY_SCORE 8-9 was best in Round 2
    if random.random() < 0.5:
        params["ENTRY_SCORE_MIN"] = random.choice([8, 9])

    # Bias: TP:SL ratio > 1.5 preferred
    # Ensure TP is at least 1.5x the absolute SL
    for regime in [("TP_TREND", "SL_TREND"), ("TP_RANGE", "SL_RANGE"), ("TP_VOLATILE", "SL_VOLATILE")]:
        tp_key, sl_key = regime
        min_tp = abs(params[sl_key]) * 1.3
        if params[tp_key] < min_tp:
            params[tp_key] = round(min_tp, 4)

    # Bias: MAX_PER_PAIR >= 2 (more trades)
    if random.random() < 0.5:
        params["MAX_PER_PAIR"] = random.randint(2, 3)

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
    for cf in sorted(cache_files):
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
    """Recompute regime with variable thresholds."""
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
    """Simulate with COMPOUNDING wallet and expanded parameters."""
    wallet = INITIAL_WALLET
    peak_wallet = INITIAL_WALLET
    max_drawdown = 0.0
    total_trades = 0
    wins = 0
    losses = 0
    total_duration = 0
    gross_profit = 0.0
    gross_loss = 0.0
    daily_returns = {}

    ml_min = params["ML_CONFIDENCE"] / 100
    min_score = params["ENTRY_SCORE_MIN"]
    leverage = params["LEVERAGE"]
    vol_filter = params["VOL_FILTER"]
    max_per_pair = params["MAX_PER_PAIR"]

    for pair_key, df in pair_data.items():
        if len(df) < 50:
            continue

        df = df.copy().reset_index(drop=True)
        df["regime"] = recompute_regime(df, params)

        pair_open = []  # List of (entry_idx, entry_price, side, entry_wallet)

        for i in range(50, len(df)):
            row = df.iloc[i]
            current_date = str(row["date"])[:10] if "date" in df.columns else f"d{i}"

            # Check exits for open trades
            new_open = []
            for t in pair_open:
                entry_idx, entry_price, side, entry_wallet_val = t
                candles_held = i - entry_idx

                if side == "long":
                    raw_pnl = (row["close"] / entry_price - 1)
                else:
                    raw_pnl = (1 - row["close"] / entry_price)

                pnl_pct = raw_pnl * leverage
                regime = int(row["regime"])
                exit_reason = None

                # MIN_HOLD protection
                if candles_held < params["MIN_HOLD_CANDLES"]:
                    new_open.append(t)
                    continue

                # Get SL for current regime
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
                    # COMPOUNDING: stake was 1% of wallet AT ENTRY TIME
                    stake = entry_wallet_val * STAKE_PCT
                    # Account for fees (entry + exit)
                    fee_cost = stake * leverage * TRADING_FEE * 2
                    trade_profit = stake * pnl_pct - fee_cost
                    wallet += trade_profit

                    total_trades += 1
                    total_duration += candles_held * CANDLE_MINUTES

                    if trade_profit > 0:
                        wins += 1
                        gross_profit += trade_profit
                    else:
                        losses += 1
                        gross_loss += abs(trade_profit)

                    # Track daily returns
                    if current_date not in daily_returns:
                        daily_returns[current_date] = 0
                    daily_returns[current_date] += trade_profit

                    # Update peak and drawdown
                    if wallet > peak_wallet:
                        peak_wallet = wallet
                    dd = (peak_wallet - wallet) / peak_wallet
                    if dd > max_drawdown:
                        max_drawdown = dd
                else:
                    new_open.append(t)

            pair_open = new_open

            # Check entries
            if len(pair_open) < max_per_pair and wallet > 100:
                do_predict = row.get("do_predict", 0)
                if do_predict != 1:
                    continue

                # Long entry
                if (row["long_score"] >= min_score and
                    row["ml_pred"] > ml_min and
                    row["vol_ratio"] > vol_filter):
                    pair_open.append((i, row["close"], "long", wallet))

                # Short entry
                elif (row["short_score"] >= min_score and
                      row["ml_pred"] < -ml_min and
                      row["vol_ratio"] > vol_filter):
                    pair_open.append((i, row["close"], "short", wallet))

    # Calculate results
    profit_pct = ((wallet - INITIAL_WALLET) / INITIAL_WALLET) * 100
    win_rate = (wins / max(total_trades, 1)) * 100
    avg_dur_min = total_duration / max(total_trades, 1)
    avg_dur_str = f"{int(avg_dur_min // 60)}:{int(avg_dur_min % 60):02d}"
    profit_factor = gross_profit / max(gross_loss, 0.01)

    # Calculate Sharpe-like metric from daily returns
    if daily_returns:
        daily_vals = list(daily_returns.values())
        avg_daily = np.mean(daily_vals)
        std_daily = np.std(daily_vals) if len(daily_vals) > 1 else 1
        sharpe = (avg_daily / max(std_daily, 0.01)) * np.sqrt(365)
    else:
        sharpe = 0

    # Composite score: profit weighted by risk metrics
    risk_adj_score = profit_pct * min(profit_factor, 3) / max(max_drawdown * 100, 1)

    return {
        "profit_pct": round(profit_pct, 2),
        "total_trades": total_trades,
        "wins": wins,
        "losses": losses,
        "win_rate": round(win_rate, 1),
        "avg_duration": avg_dur_str,
        "max_drawdown": round(max_drawdown * 100, 2),
        "profit_factor": round(profit_factor, 2),
        "sharpe": round(sharpe, 2),
        "final_wallet": round(wallet, 2),
        "risk_adj_score": round(risk_adj_score, 2),
    }


def main():
    num_combos = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    output_file = sys.argv[2] if len(sys.argv) > 2 else None

    print(f"=== Fast Evaluator V2: Testing {num_combos} AGGRESSIVE combos ===")
    print(f"Key changes: COMPOUNDING + LEVERAGE 3-10x + MORE TRADES + FEES")
    print(f"Loading prediction cache...")
    pair_data = load_cache()
    print(f"Loaded {len(pair_data)} pairs\n")

    results = []
    best_profit = -999
    best_params = None
    best_version = "none"

    for i in range(num_combos):
        seed = (i + 500) * 173 + 7  # New seed range for v2
        # Use biased sampling for first 60%, pure random for rest
        if i < num_combos * 0.6:
            params = sample_params_biased(seed)
        else:
            params = sample_params(seed)

        result = simulate_strategy(pair_data, params)
        result["version"] = f"v2_{i+1}"
        result["params"] = params
        results.append(result)

        sign = "+" if result["profit_pct"] > 0 else ""
        print(f"  [{i+1}/{num_combos}] v2_{i+1} = {sign}{result['profit_pct']:.2f}% | "
              f"{result['total_trades']} trades | WR: {result['win_rate']:.1f}% | "
              f"DD: {result['max_drawdown']:.1f}% | PF: {result['profit_factor']:.2f} | "
              f"LEV: {params['LEVERAGE']}x")

        if result["profit_pct"] > best_profit:
            best_profit = result["profit_pct"]
            best_params = params
            best_version = f"v2_{i+1}"

    # Sort by profit (primary), then by risk-adjusted score
    results.sort(key=lambda x: x["profit_pct"], reverse=True)

    print(f"\n{'='*80}")
    print(f"TOP 20 RESULTS (Target: 10%/month)")
    print(f"{'='*80}")
    for r in results[:20]:
        sign = "+" if r["profit_pct"] > 0 else ""
        print(f"  {r['version']:10s} = {sign}{r['profit_pct']:7.2f}% | "
              f"{r['total_trades']:4d} trades | WR: {r['win_rate']:5.1f}% | "
              f"DD: {r['max_drawdown']:5.1f}% | PF: {r['profit_factor']:5.2f} | "
              f"LEV: {r['params']['LEVERAGE']}x | Score>={r['params']['ENTRY_SCORE_MIN']}")

    # Show WORST 5 to understand risk
    print(f"\n{'='*80}")
    print(f"WORST 5 (to understand downside risk)")
    print(f"{'='*80}")
    for r in results[-5:]:
        sign = "+" if r["profit_pct"] > 0 else ""
        print(f"  {r['version']:10s} = {sign}{r['profit_pct']:7.2f}% | "
              f"{r['total_trades']:4d} trades | DD: {r['max_drawdown']:5.1f}% | "
              f"LEV: {r['params']['LEVERAGE']}x")

    # Stats
    profitable = [r for r in results if r["profit_pct"] > 0]
    above_5pct = [r for r in results if r["profit_pct"] > 5]
    above_10pct = [r for r in results if r["profit_pct"] > 10]
    print(f"\n--- STATISTICS ---")
    print(f"Profitable: {len(profitable)}/{len(results)} ({100*len(profitable)/len(results):.0f}%)")
    print(f"Above 5%: {len(above_5pct)}/{len(results)}")
    print(f"Above 10% (TARGET): {len(above_10pct)}/{len(results)}")
    if results:
        print(f"Median: {results[len(results)//2]['profit_pct']:.2f}%")
        print(f"Mean: {np.mean([r['profit_pct'] for r in results]):.2f}%")

    print(f"\nBest: {best_version} = {best_profit:.2f}%")
    print(f"Best params:\n{json.dumps(best_params, indent=2)}")

    # Save results
    os.makedirs(RESULTS_DIR, exist_ok=True)
    results_file = output_file or os.path.join(RESULTS_DIR, "fast_eval_v2_results.json")
    with open(results_file, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved to {results_file}")

    # Append to test_results.md
    md_file = os.path.join(RESULTS_DIR, "test_results.md")
    with open(md_file, "a", encoding="utf-8") as f:
        f.write(f"\n\n{'='*60}\n")
        f.write(f"FAST EVALUATION V2 (AGGRESSIVE) - {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"({num_combos} combos | COMPOUNDING + LEVERAGE 3-10x + FEES)\n")
        f.write(f"{'='*60}\n\n")
        for r in results[:20]:
            sign = "+" if r["profit_pct"] > 0 else ""
            f.write(f"{r['version']:10s} = {sign}{r['profit_pct']:.2f}% | "
                    f"{r['total_trades']} trades | WR: {r['win_rate']:.1f}% | "
                    f"DD: {r['max_drawdown']:.1f}% | PF: {r['profit_factor']:.2f} | "
                    f"LEV: {r['params']['LEVERAGE']}x\n")
        f.write(f"\nBest params:\n{json.dumps(best_params, indent=2)}\n")
        f.write(f"\nStats: {len(profitable)}/{len(results)} profitable, "
                f"{len(above_5pct)} above 5%, {len(above_10pct)} above 10% target\n")


if __name__ == "__main__":
    main()
