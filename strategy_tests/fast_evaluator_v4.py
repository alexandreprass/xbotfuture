"""
Fast Evaluator V4 - Ultra-aggressive targeting 20%/month.

Based on V3 findings:
- LONG-ONLY is essential (100% of profitable combos were long-only)
- Dynamic leverage 7-14x with ML scaling works
- Partial TP (50-70%) lets winners run
- Best performer: +12.48% with LEV 7-14x DYN P60%

V4 pushes further:
1. LEVERAGE 10-20x (was 3-15)
2. ALWAYS long-only (no BOTH option)
3. ALWAYS dynamic leverage
4. Wider TP targets to let winners run even more
5. Focus on high-frequency entries (score 7-8, lower ML threshold)
6. More pairs per trade slot

Usage:
    python fast_evaluator_v4.py [num_combos]
"""

import os, sys, pickle, random, json
from datetime import datetime
import numpy as np
import pandas as pd
import talib.abstract as ta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(BASE_DIR, "user_data", "strategies", "prediction_cache")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

# V4: ULTRA-AGGRESSIVE - all params pushed for maximum returns
PARAM_SPACE = {
    "ENTRY_SCORE_MIN": {"min": 7, "max": 9, "type": "int"},
    "ML_CONFIDENCE": {"min": 0.3, "max": 0.9, "step": 0.1, "type": "float"},
    "VOL_FILTER": {"min": 0.6, "max": 1.0, "step": 0.1, "type": "float"},

    # TP - VERY WIDE to capture big moves
    "TP_TREND": {"min": 0.020, "max": 0.060, "step": 0.005, "type": "float"},
    "TP_RANGE": {"min": 0.012, "max": 0.030, "step": 0.002, "type": "float"},
    "TP_VOLATILE": {"min": 0.035, "max": 0.100, "step": 0.005, "type": "float"},

    # SL - TIGHT to cut losers fast
    "SL_TREND": {"min": -0.018, "max": -0.008, "step": 0.002, "type": "float"},
    "SL_RANGE": {"min": -0.014, "max": -0.005, "step": 0.001, "type": "float"},
    "SL_VOLATILE": {"min": -0.024, "max": -0.012, "step": 0.002, "type": "float"},

    # Regime
    "ADX_TREND": {"min": 22, "max": 30, "type": "int"},
    "BB_WIDTH_RANGE": {"min": 0.015, "max": 0.035, "step": 0.005, "type": "float"},
    "VOL_SPIKE": {"min": 2.0, "max": 3.0, "step": 0.2, "type": "float"},

    # LEVERAGE - ULTRA HIGH
    "LEVERAGE_BASE": {"min": 8, "max": 15, "type": "int"},
    "LEVERAGE_MAX": {"min": 12, "max": 20, "type": "int"},

    # Hold
    "MAX_HOLD_CANDLES": {"min": 48, "max": 120, "type": "int"},
    "MIN_HOLD_CANDLES": {"min": 3, "max": 7, "type": "int"},

    # Trailing - tighter to lock profits faster
    "TRAIL_TRIGGER": {"min": 0.003, "max": 0.012, "step": 0.001, "type": "float"},
    "TRAIL_OFFSET": {"min": 0.001, "max": 0.005, "step": 0.001, "type": "float"},

    # Multi-trade per pair
    "MAX_PER_PAIR": {"min": 1, "max": 3, "type": "int"},

    # Partial TP
    "PARTIAL_TP_PCT": {"min": 40, "max": 70, "type": "int"},

    # Extended TP multiplier (after partial, exit at TP * this)
    "EXTENDED_TP_MULT": {"min": 15, "max": 30, "type": "int"},  # /10 = 1.5 to 3.0
}

INITIAL_WALLET = 10000.0
STAKE_PCT = 0.01
MAX_OPEN_TRADES = 20
TRADING_FEE = 0.0004


def sample_params(seed):
    random.seed(seed)
    params = {}
    for name, spec in PARAM_SPACE.items():
        if spec["type"] == "int":
            params[name] = random.randint(spec["min"], spec["max"])
        else:
            step = spec.get("step", 0.001)
            steps = int(round((spec["max"] - spec["min"]) / step))
            params[name] = round(spec["min"] + random.randint(0, max(steps, 1)) * step, 4)
    params["TP_VOLATILE"] = max(params["TP_VOLATILE"], params["TP_TREND"])
    params["TP_TREND"] = max(params["TP_TREND"], params["TP_RANGE"])
    params["SL_VOLATILE"] = min(params["SL_VOLATILE"], params["SL_TREND"])
    params["SL_TREND"] = min(params["SL_TREND"], params["SL_RANGE"])
    params["LEVERAGE_MAX"] = max(params["LEVERAGE_MAX"], params["LEVERAGE_BASE"])
    params["PARTIAL_TP_PCT"] = (params["PARTIAL_TP_PCT"] // 10) * 10
    params["EXTENDED_TP_MULT"] = params["EXTENDED_TP_MULT"] / 10.0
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
    ml_abs = abs(ml_pred) * 100
    base = params["LEVERAGE_BASE"]
    mx = params["LEVERAGE_MAX"]
    if ml_abs < 0.3:
        return base
    ratio = min((ml_abs - 0.3) / 1.7, 1.0)
    return int(base + ratio * (mx - base))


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
    partial_pct = params["PARTIAL_TP_PCT"] / 100.0
    ext_mult = params["EXTENDED_TP_MULT"]

    for pair_key, df in pair_data.items():
        if len(df) < 50:
            continue

        df = df.copy().reset_index(drop=True)
        df["regime"] = recompute_regime(df, params)

        pair_open = []  # (entry_idx, entry_price, lev, entry_wallet, partial_done)

        for i in range(50, len(df)):
            row = df.iloc[i]

            new_open = []
            for t in pair_open:
                entry_idx, entry_price, lev, entry_w, partial_done = t
                candles_held = i - entry_idx
                raw_pnl = (row["close"] / entry_price - 1)
                pnl_pct = raw_pnl * lev
                regime = int(row["regime"])
                exit_reason = None

                if candles_held < params["MIN_HOLD_CANDLES"]:
                    new_open.append(t)
                    continue

                # SL
                if regime == 2: sl = params["SL_VOLATILE"]
                elif regime == 1: sl = params["SL_TREND"]
                else: sl = params["SL_RANGE"]

                # Trailing
                if pnl_pct > params["TRAIL_TRIGGER"]:
                    trail_sl = -(pnl_pct - params["TRAIL_OFFSET"])
                    sl = max(sl, trail_sl)

                if pnl_pct <= sl:
                    exit_reason = "stoploss"

                # TP
                if regime == 2: tp = params["TP_VOLATILE"]
                elif regime == 1: tp = params["TP_TREND"]
                else: tp = params["TP_RANGE"]

                # Partial TP logic
                if pnl_pct >= tp and not partial_done and partial_pct > 0:
                    stake = entry_w * STAKE_PCT * partial_pct
                    fee = stake * lev * TRADING_FEE * 2
                    profit = stake * pnl_pct - fee
                    wallet += profit
                    if profit > 0: gross_profit += profit
                    else: gross_loss += abs(profit)
                    new_open.append((entry_idx, entry_price, lev, entry_w, True))
                    continue

                # Extended TP after partial
                if partial_done and pnl_pct >= tp * ext_mult:
                    exit_reason = "tp_extended"
                elif not partial_done and pnl_pct >= tp:
                    exit_reason = "takeprofit"

                # Timeout
                if candles_held > params["MAX_HOLD_CANDLES"] and pnl_pct < 0.002:
                    exit_reason = "timeout"

                # ML reversal
                if candles_held > params["MIN_HOLD_CANDLES"] * 2:
                    if row["ml_pred"] < -0.008 and pnl_pct < -0.005:
                        exit_reason = "ml_reversal"

                if exit_reason:
                    remaining = (1 - partial_pct) if partial_done else 1.0
                    stake = entry_w * STAKE_PCT * remaining
                    fee = stake * lev * TRADING_FEE * 2
                    profit = stake * pnl_pct - fee
                    wallet += profit
                    total_trades += 1
                    total_duration += candles_held * 5
                    if profit > 0:
                        wins += 1
                        gross_profit += profit
                    else:
                        losses += 1
                        gross_loss += abs(profit)
                    if wallet > peak_wallet:
                        peak_wallet = wallet
                    dd = (peak_wallet - wallet) / peak_wallet
                    if dd > max_drawdown:
                        max_drawdown = dd
                else:
                    new_open.append(t)

            pair_open = new_open

            # LONG-ONLY entries
            if len(pair_open) < max_per_pair and wallet > 100:
                if row.get("do_predict", 0) != 1:
                    continue
                if (row["long_score"] >= min_score and
                    row["ml_pred"] > ml_min and
                    row["vol_ratio"] > vol_filter):
                    lev = get_dynamic_leverage(row["ml_pred"], params)
                    pair_open.append((i, row["close"], lev, wallet, False))

    profit_pct = ((wallet - INITIAL_WALLET) / INITIAL_WALLET) * 100
    win_rate = (wins / max(total_trades, 1)) * 100
    avg_dur = total_duration / max(total_trades, 1)
    pf = gross_profit / max(gross_loss, 0.01)

    return {
        "profit_pct": round(profit_pct, 2),
        "total_trades": total_trades,
        "wins": wins, "losses": losses,
        "win_rate": round(win_rate, 1),
        "avg_duration": f"{int(avg_dur//60)}:{int(avg_dur%60):02d}",
        "max_drawdown": round(max_drawdown * 100, 2),
        "profit_factor": round(pf, 2),
        "final_wallet": round(wallet, 2),
    }


def main():
    num_combos = int(sys.argv[1]) if len(sys.argv) > 1 else 200

    print(f"=== Fast Evaluator V4: {num_combos} ULTRA-AGGRESSIVE combos ===")
    print(f"Target: 20%/month | LONG-ONLY | LEVERAGE 8-20x | PARTIAL TP")
    print(f"Loading cache...")
    pair_data = load_cache()
    print(f"Loaded {len(pair_data)} pairs\n")

    results = []
    best_profit = -999
    best_params = None
    best_version = "none"

    for i in range(num_combos):
        seed = (i + 2000) * 251 + 31
        params = sample_params(seed)

        result = simulate_strategy(pair_data, params)
        result["version"] = f"v4_{i+1}"
        result["params"] = params
        results.append(result)

        sign = "+" if result["profit_pct"] > 0 else ""
        print(f"  [{i+1}/{num_combos}] v4_{i+1} = {sign}{result['profit_pct']:.2f}% | "
              f"{result['total_trades']} trades | WR: {result['win_rate']:.1f}% | "
              f"DD: {result['max_drawdown']:.1f}% | PF: {result['profit_factor']:.2f} | "
              f"L:{params['LEVERAGE_BASE']}-{params['LEVERAGE_MAX']}x P{int(params['PARTIAL_TP_PCT']*100)}%")

        if result["profit_pct"] > best_profit:
            best_profit = result["profit_pct"]
            best_params = params
            best_version = f"v4_{i+1}"

    results.sort(key=lambda x: x["profit_pct"], reverse=True)

    print(f"\n{'='*80}")
    print(f"TOP 20 RESULTS (Target: 20%/month)")
    print(f"{'='*80}")
    for r in results[:20]:
        sign = "+" if r["profit_pct"] > 0 else ""
        p = r["params"]
        print(f"  {r['version']:10s} = {sign}{r['profit_pct']:7.2f}% | "
              f"{r['total_trades']:4d} trades | WR: {r['win_rate']:5.1f}% | "
              f"DD: {r['max_drawdown']:5.1f}% | PF: {r['profit_factor']:5.2f} | "
              f"L:{p['LEVERAGE_BASE']}-{p['LEVERAGE_MAX']}x Score>={p['ENTRY_SCORE_MIN']}")

    profitable = [r for r in results if r["profit_pct"] > 0]
    above_10 = [r for r in results if r["profit_pct"] > 10]
    above_20 = [r for r in results if r["profit_pct"] > 20]

    print(f"\n--- STATISTICS ---")
    print(f"Profitable: {len(profitable)}/{len(results)} ({100*len(profitable)/len(results):.0f}%)")
    print(f"Above 10%: {len(above_10)}")
    print(f"Above 20% (TARGET): {len(above_20)}")
    if results:
        profits = [r["profit_pct"] for r in results]
        print(f"Median: {sorted(profits)[len(profits)//2]:.2f}% | Mean: {np.mean(profits):.2f}%")

    print(f"\nBest: {best_version} = {best_profit:.2f}%")
    print(f"Best params:\n{json.dumps(best_params, indent=2)}")

    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(os.path.join(RESULTS_DIR, "fast_eval_v4_results.json"), "w") as f:
        json.dump(results, f, indent=2, default=str)

    md_file = os.path.join(RESULTS_DIR, "test_results.md")
    with open(md_file, "a", encoding="utf-8") as f:
        f.write(f"\n\n{'='*60}\n")
        f.write(f"FAST EVAL V4 (ULTRA-AGGRESSIVE) - {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"({num_combos} combos | LONG-ONLY | LEV 8-20x | TARGET 20%)\n")
        f.write(f"{'='*60}\n\n")
        for r in results[:20]:
            sign = "+" if r["profit_pct"] > 0 else ""
            p = r["params"]
            f.write(f"{r['version']:10s} = {sign}{r['profit_pct']:.2f}% | "
                    f"{r['total_trades']} trades | WR: {r['win_rate']:.1f}% | "
                    f"DD: {r['max_drawdown']:.1f}% | PF: {r['profit_factor']:.2f} | "
                    f"L:{p['LEVERAGE_BASE']}-{p['LEVERAGE_MAX']}x\n")
        f.write(f"\nBest: {json.dumps(best_params, indent=2)}\n")
        f.write(f"\nStats: {len(profitable)}/{len(results)} profitable, "
                f"{len(above_10)} >10%, {len(above_20)} >20%\n")

    print(f"\nSaved to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
