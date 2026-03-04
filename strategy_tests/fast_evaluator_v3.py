"""
Fast Evaluator V3 - Structural changes based on ML analysis.

Key findings from ML analysis:
- ML model has ~50% direction accuracy (barely above random)
- LONGS at Score>=9 have +3% avg return (huge asymmetry)
- SHORTS consistently lose money across all thresholds
- The edge is in EXIT management, not entry prediction

V3 structural changes:
1. LONG-ONLY mode option (shorts are net negative)
2. DYNAMIC LEVERAGE: scale leverage by ML confidence
3. AGGRESSIVE trailing: widen TP, let winners run
4. REDUCED MIN_HOLD: shorter hold for losers
5. SCORE-WEIGHTED entries: score 9 gets full size, 7-8 gets partial
6. COMPOUNDING + FEES included

Usage:
    python fast_evaluator_v3.py [num_combos]
"""

import os
import sys
import pickle
import random
import json
from datetime import datetime
import numpy as np
import pandas as pd
import talib.abstract as ta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(BASE_DIR, "user_data", "strategies", "prediction_cache")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

# V3 PARAM SPACE: includes structural parameters
PARAM_SPACE = {
    # Entry
    "ENTRY_SCORE_MIN": {"min": 7, "max": 9, "type": "int"},
    "ML_CONFIDENCE": {"min": 0.4, "max": 1.0, "step": 0.1, "type": "float"},
    "VOL_FILTER": {"min": 0.7, "max": 1.2, "step": 0.1, "type": "float"},

    # STRUCTURAL: long-only vs both
    "LONG_ONLY": {"min": 0, "max": 1, "type": "int"},  # 1 = long only

    # Take Profit - WIDER to let winners run
    "TP_TREND": {"min": 0.015, "max": 0.050, "step": 0.005, "type": "float"},
    "TP_RANGE": {"min": 0.010, "max": 0.025, "step": 0.005, "type": "float"},
    "TP_VOLATILE": {"min": 0.025, "max": 0.080, "step": 0.005, "type": "float"},

    # Stoploss - TIGHTER for quick cut
    "SL_TREND": {"min": -0.020, "max": -0.010, "step": 0.002, "type": "float"},
    "SL_RANGE": {"min": -0.015, "max": -0.006, "step": 0.002, "type": "float"},  # tighter for ranging
    "SL_VOLATILE": {"min": -0.028, "max": -0.014, "step": 0.002, "type": "float"},

    # Regime detection
    "ADX_TREND": {"min": 22, "max": 30, "type": "int"},
    "BB_WIDTH_RANGE": {"min": 0.015, "max": 0.035, "step": 0.005, "type": "float"},
    "VOL_SPIKE": {"min": 2.0, "max": 3.0, "step": 0.2, "type": "float"},

    # LEVERAGE - base leverage (can be scaled by ML confidence)
    "LEVERAGE_BASE": {"min": 3, "max": 8, "type": "int"},
    "LEVERAGE_MAX": {"min": 7, "max": 15, "type": "int"},  # max when ML very confident
    "LEVERAGE_SCALE": {"min": 0, "max": 1, "type": "int"},  # 1 = scale by ML

    # Hold times - shorter min hold to cut losers faster
    "MAX_HOLD_CANDLES": {"min": 48, "max": 144, "type": "int"},
    "MIN_HOLD_CANDLES": {"min": 3, "max": 8, "type": "int"},

    # Trailing - more aggressive
    "TRAIL_TRIGGER": {"min": 0.004, "max": 0.015, "step": 0.001, "type": "float"},
    "TRAIL_OFFSET": {"min": 0.002, "max": 0.006, "step": 0.001, "type": "float"},

    # V3: Max trades per pair
    "MAX_PER_PAIR": {"min": 1, "max": 3, "type": "int"},

    # V3: PARTIAL TP - take N% profit at first TP, let rest run
    "PARTIAL_TP_PCT": {"min": 0, "max": 80, "type": "int"},  # 0=disabled, 50=take half
}

INITIAL_WALLET = 10000.0
STAKE_PCT = 0.01
MAX_OPEN_TRADES = 20
CANDLE_MINUTES = 5
TRADING_FEE = 0.0004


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
            params[name] = round(spec["min"] + random.randint(0, max(steps, 1)) * step, 4)
    # Enforce ordering
    params["TP_VOLATILE"] = max(params["TP_VOLATILE"], params["TP_TREND"])
    params["TP_TREND"] = max(params["TP_TREND"], params["TP_RANGE"])
    params["SL_VOLATILE"] = min(params["SL_VOLATILE"], params["SL_TREND"])
    params["SL_TREND"] = min(params["SL_TREND"], params["SL_RANGE"])
    params["LEVERAGE_MAX"] = max(params["LEVERAGE_MAX"], params["LEVERAGE_BASE"])
    # Partial TP in steps of 10
    params["PARTIAL_TP_PCT"] = (params["PARTIAL_TP_PCT"] // 10) * 10
    return params


def sample_params_smart(seed=None):
    """Sample with strong bias toward what ML analysis showed works."""
    params = sample_params(seed)
    if seed is not None:
        random.seed(seed + 9999)

    # 70% chance long-only (shorts lose money per ML analysis)
    if random.random() < 0.7:
        params["LONG_ONLY"] = 1

    # Bias toward higher leverage
    if random.random() < 0.6:
        params["LEVERAGE_BASE"] = random.randint(5, 8)
        params["LEVERAGE_MAX"] = random.randint(8, 15)
        params["LEVERAGE_SCALE"] = 1  # Scale by ML confidence

    # Bias toward wider TP (let winners run)
    if random.random() < 0.5:
        params["TP_TREND"] = round(random.uniform(0.025, 0.050), 3)
        params["TP_RANGE"] = round(random.uniform(0.015, 0.025), 3)
        params["TP_VOLATILE"] = round(random.uniform(0.040, 0.080), 3)

    # Bias toward tighter SL (cut losers fast)
    if random.random() < 0.5:
        params["SL_TREND"] = round(random.uniform(-0.016, -0.010), 3)
        params["SL_RANGE"] = round(random.uniform(-0.012, -0.006), 3)
        params["SL_VOLATILE"] = round(random.uniform(-0.022, -0.014), 3)

    # Partial TP 50% or 0%
    if random.random() < 0.4:
        params["PARTIAL_TP_PCT"] = 50

    # Re-enforce ordering
    params["TP_VOLATILE"] = max(params["TP_VOLATILE"], params["TP_TREND"])
    params["TP_TREND"] = max(params["TP_TREND"], params["TP_RANGE"])
    params["SL_VOLATILE"] = min(params["SL_VOLATILE"], params["SL_TREND"])
    params["SL_TREND"] = min(params["SL_TREND"], params["SL_RANGE"])
    params["LEVERAGE_MAX"] = max(params["LEVERAGE_MAX"], params["LEVERAGE_BASE"])
    return params


def load_cache():
    cache_files = [f for f in os.listdir(CACHE_DIR) if f.endswith(".pkl")]
    pair_data = {}
    for cf in sorted(cache_files):
        df = pd.read_pickle(os.path.join(CACHE_DIR, cf))
        atr14 = ta.ATR(df, timeperiod=14)
        df["_atr_pct"] = atr14 / (df["close"] + 1e-9)
        df["_atr_pct_ma50"] = df["_atr_pct"].rolling(50).mean()
        bb = ta.BBANDS(df, timeperiod=20, nbdevup=2.0, nbdevdn=2.0)
        df["_bb_width"] = (bb["upperband"] - bb["lowerband"]) / (df["close"] + 1e-9)
        pair_data[cf.replace(".pkl", "")] = df
        print(f"  Loaded {cf}: {len(df)} rows")
    return pair_data


def recompute_regime(df, params):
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


def get_dynamic_leverage(ml_pred, params):
    """Scale leverage by ML confidence if enabled."""
    if not params["LEVERAGE_SCALE"]:
        return params["LEVERAGE_BASE"]
    # Scale: base leverage at ML=0.5%, max at ML=2%+
    ml_abs = abs(ml_pred) * 100  # Convert to percentage
    if ml_abs < 0.5:
        return params["LEVERAGE_BASE"]
    ratio = min((ml_abs - 0.5) / 1.5, 1.0)  # 0 at 0.5%, 1 at 2%
    return int(params["LEVERAGE_BASE"] + ratio * (params["LEVERAGE_MAX"] - params["LEVERAGE_BASE"]))


def simulate_strategy(pair_data, params):
    wallet = INITIAL_WALLET
    peak_wallet = INITIAL_WALLET
    max_drawdown = 0.0
    total_trades = 0
    wins = 0
    losses = 0
    total_duration = 0
    gross_profit = 0.0
    gross_loss = 0.0

    ml_min = params["ML_CONFIDENCE"] / 100
    min_score = params["ENTRY_SCORE_MIN"]
    vol_filter = params["VOL_FILTER"]
    max_per_pair = params["MAX_PER_PAIR"]
    long_only = params["LONG_ONLY"]
    partial_pct = params["PARTIAL_TP_PCT"] / 100.0  # 0.0 to 0.8

    for pair_key, df in pair_data.items():
        if len(df) < 50:
            continue

        df = df.copy().reset_index(drop=True)
        df["regime"] = recompute_regime(df, params)

        # Each trade: (entry_idx, entry_price, side, leverage, wallet_at_entry, partial_taken)
        pair_open = []

        for i in range(50, len(df)):
            row = df.iloc[i]

            # Check exits
            new_open = []
            for t in pair_open:
                entry_idx, entry_price, side, lev, entry_w, partial_taken = t
                candles_held = i - entry_idx

                if side == "long":
                    raw_pnl = (row["close"] / entry_price - 1)
                else:
                    raw_pnl = (1 - row["close"] / entry_price)

                pnl_pct = raw_pnl * lev
                regime = int(row["regime"])
                exit_reason = None

                # MIN_HOLD protection
                if candles_held < params["MIN_HOLD_CANDLES"]:
                    new_open.append(t)
                    continue

                # SL by regime
                if regime == 2:
                    sl = params["SL_VOLATILE"]
                elif regime == 1:
                    sl = params["SL_TREND"]
                else:
                    sl = params["SL_RANGE"]

                # Trailing
                if pnl_pct > params["TRAIL_TRIGGER"]:
                    trail_sl = -(pnl_pct - params["TRAIL_OFFSET"])
                    sl = max(sl, trail_sl)

                if pnl_pct <= sl:
                    exit_reason = "stoploss"

                # TP by regime
                if regime == 2:
                    tp = params["TP_VOLATILE"]
                elif regime == 1:
                    tp = params["TP_TREND"]
                else:
                    tp = params["TP_RANGE"]

                # PARTIAL TP: take partial profit at TP, let rest run with wider target
                if pnl_pct >= tp and not partial_taken and partial_pct > 0:
                    # Take partial profit
                    stake = entry_w * STAKE_PCT * partial_pct
                    fee_cost = stake * lev * TRADING_FEE * 2
                    partial_profit = stake * pnl_pct - fee_cost
                    wallet += partial_profit
                    if partial_profit > 0:
                        gross_profit += partial_profit
                    else:
                        gross_loss += abs(partial_profit)
                    # Keep remaining position open with wider TP
                    new_open.append((entry_idx, entry_price, side, lev, entry_w, True))
                    continue

                if pnl_pct >= tp:
                    if partial_taken:
                        # Already took partial, now full exit at 1.5x TP
                        if pnl_pct >= tp * 1.5:
                            exit_reason = "tp_extended"
                        elif pnl_pct <= params["TRAIL_TRIGGER"]:
                            exit_reason = "trail_after_partial"
                        else:
                            new_open.append(t)
                            continue
                    else:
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
                    remaining_pct = (1 - partial_pct) if partial_taken else 1.0
                    stake = entry_w * STAKE_PCT * remaining_pct
                    fee_cost = stake * lev * TRADING_FEE * 2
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

                ml_pred = row["ml_pred"]
                dyn_lev = get_dynamic_leverage(ml_pred, params)

                # Long entry
                if (row["long_score"] >= min_score and
                    ml_pred > ml_min and
                    row["vol_ratio"] > vol_filter):
                    pair_open.append((i, row["close"], "long", dyn_lev, wallet, False))

                # Short entry (skip if long_only)
                elif (not long_only and
                      row["short_score"] >= min_score and
                      ml_pred < -ml_min and
                      row["vol_ratio"] > vol_filter):
                    pair_open.append((i, row["close"], "short", dyn_lev, wallet, False))

    profit_pct = ((wallet - INITIAL_WALLET) / INITIAL_WALLET) * 100
    win_rate = (wins / max(total_trades, 1)) * 100
    avg_dur_min = total_duration / max(total_trades, 1)
    avg_dur_str = f"{int(avg_dur_min // 60)}:{int(avg_dur_min % 60):02d}"
    profit_factor = gross_profit / max(gross_loss, 0.01)

    return {
        "profit_pct": round(profit_pct, 2),
        "total_trades": total_trades,
        "wins": wins,
        "losses": losses,
        "win_rate": round(win_rate, 1),
        "avg_duration": avg_dur_str,
        "max_drawdown": round(max_drawdown * 100, 2),
        "profit_factor": round(profit_factor, 2),
        "final_wallet": round(wallet, 2),
    }


def main():
    num_combos = int(sys.argv[1]) if len(sys.argv) > 1 else 500

    print(f"=== Fast Evaluator V3: {num_combos} STRUCTURAL combos ===")
    print(f"Changes: LONG-ONLY + DYNAMIC LEVERAGE + PARTIAL TP + TIGHT SL")
    print(f"Loading cache...")
    pair_data = load_cache()
    print(f"Loaded {len(pair_data)} pairs\n")

    results = []
    best_profit = -999
    best_params = None
    best_version = "none"

    for i in range(num_combos):
        seed = (i + 1000) * 211 + 13
        if i < num_combos * 0.7:
            params = sample_params_smart(seed)
        else:
            params = sample_params(seed)

        result = simulate_strategy(pair_data, params)
        result["version"] = f"v3_{i+1}"
        result["params"] = params
        results.append(result)

        sign = "+" if result["profit_pct"] > 0 else ""
        mode = "LONG" if params["LONG_ONLY"] else "BOTH"
        lscale = "DYN" if params["LEVERAGE_SCALE"] else "FIX"
        partial = f"P{params['PARTIAL_TP_PCT']}%" if params["PARTIAL_TP_PCT"] > 0 else ""
        print(f"  [{i+1}/{num_combos}] v3_{i+1} = {sign}{result['profit_pct']:.2f}% | "
              f"{result['total_trades']} trades | WR: {result['win_rate']:.1f}% | "
              f"DD: {result['max_drawdown']:.1f}% | PF: {result['profit_factor']:.2f} | "
              f"{mode} L:{params['LEVERAGE_BASE']}-{params['LEVERAGE_MAX']}x{lscale} {partial}")

        if result["profit_pct"] > best_profit:
            best_profit = result["profit_pct"]
            best_params = params
            best_version = f"v3_{i+1}"

    results.sort(key=lambda x: x["profit_pct"], reverse=True)

    print(f"\n{'='*80}")
    print(f"TOP 20 RESULTS")
    print(f"{'='*80}")
    for r in results[:20]:
        sign = "+" if r["profit_pct"] > 0 else ""
        p = r["params"]
        mode = "LONG" if p["LONG_ONLY"] else "BOTH"
        lscale = "DYN" if p["LEVERAGE_SCALE"] else "FIX"
        print(f"  {r['version']:10s} = {sign}{r['profit_pct']:7.2f}% | "
              f"{r['total_trades']:4d} trades | WR: {r['win_rate']:5.1f}% | "
              f"DD: {r['max_drawdown']:5.1f}% | PF: {r['profit_factor']:5.2f} | "
              f"{mode} L:{p['LEVERAGE_BASE']}-{p['LEVERAGE_MAX']}x{lscale} "
              f"Score>={p['ENTRY_SCORE_MIN']} ML>{p['ML_CONFIDENCE']}")

    # Stats
    profitable = [r for r in results if r["profit_pct"] > 0]
    above_5 = [r for r in results if r["profit_pct"] > 5]
    above_10 = [r for r in results if r["profit_pct"] > 10]
    long_only_results = [r for r in results if r["params"]["LONG_ONLY"]]
    both_results = [r for r in results if not r["params"]["LONG_ONLY"]]

    print(f"\n--- STATISTICS ---")
    print(f"Profitable: {len(profitable)}/{len(results)} ({100*len(profitable)/len(results):.0f}%)")
    print(f"Above 5%: {len(above_5)}")
    print(f"Above 10% (TARGET): {len(above_10)}")
    if results:
        profits = [r["profit_pct"] for r in results]
        print(f"Median: {sorted(profits)[len(profits)//2]:.2f}% | Mean: {np.mean(profits):.2f}%")

    if long_only_results:
        lo_profits = [r["profit_pct"] for r in long_only_results]
        print(f"\nLONG-ONLY ({len(long_only_results)} combos): median={sorted(lo_profits)[len(lo_profits)//2]:.2f}% mean={np.mean(lo_profits):.2f}%")
    if both_results:
        b_profits = [r["profit_pct"] for r in both_results]
        print(f"LONG+SHORT ({len(both_results)} combos): median={sorted(b_profits)[len(b_profits)//2]:.2f}% mean={np.mean(b_profits):.2f}%")

    print(f"\nBest: {best_version} = {best_profit:.2f}%")
    print(f"Best params:\n{json.dumps(best_params, indent=2)}")

    # Save
    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(os.path.join(RESULTS_DIR, "fast_eval_v3_results.json"), "w") as f:
        json.dump(results, f, indent=2, default=str)

    md_file = os.path.join(RESULTS_DIR, "test_results.md")
    with open(md_file, "a", encoding="utf-8") as f:
        f.write(f"\n\n{'='*60}\n")
        f.write(f"FAST EVAL V3 (STRUCTURAL) - {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"({num_combos} combos | LONG-ONLY + DYN LEVERAGE + PARTIAL TP)\n")
        f.write(f"{'='*60}\n\n")
        for r in results[:20]:
            sign = "+" if r["profit_pct"] > 0 else ""
            p = r["params"]
            mode = "LONG" if p["LONG_ONLY"] else "BOTH"
            f.write(f"{r['version']:10s} = {sign}{r['profit_pct']:.2f}% | "
                    f"{r['total_trades']} trades | WR: {r['win_rate']:.1f}% | "
                    f"DD: {r['max_drawdown']:.1f}% | {mode} L:{p['LEVERAGE_BASE']}-{p['LEVERAGE_MAX']}x\n")
        f.write(f"\nBest params:\n{json.dumps(best_params, indent=2)}\n")
        f.write(f"\nStats: {len(profitable)}/{len(results)} profitable, "
                f"{len(above_5)} above 5%, {len(above_10)} above 10%\n")

    print(f"\nResults saved to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
