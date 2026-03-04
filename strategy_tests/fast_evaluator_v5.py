"""
Fast Evaluator V5 - Uses 6-month prediction cache with V5 exit logic.

KEY CHANGES vs V4:
1. NO TRAILING STOP → BREAKEVEN only (matches V5 strategy)
2. WIDER SL (-2% to -5% vs -0.5% to -2.4%)
3. MODERATE LEVERAGE (2-10x vs 8-20x)
4. INTRA-CANDLE SL/TP checks (use high/low, not just close)
5. BTC macro filter option (skip long entries when BTC bearish)
6. Monthly calc = total_profit / 6 (6-month cache)
7. More realistic simulation matching freqtrade behavior

Usage:
    python fast_evaluator_v5.py [num_combos]
"""

import os, sys, pickle, random, json, time
from datetime import datetime
import numpy as np
import pandas as pd
import talib.abstract as ta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(BASE_DIR, "user_data", "strategies", "prediction_cache")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

# V5 PARAMETER SPACE - robust, realistic ranges
PARAM_SPACE = {
    # Entry
    "ENTRY_SCORE_MIN": {"min": 6, "max": 9, "type": "int"},
    "ML_CONFIDENCE": {"min": 0.3, "max": 1.2, "step": 0.1, "type": "float"},
    "VOL_FILTER": {"min": 0.5, "max": 1.2, "step": 0.1, "type": "float"},

    # TP per regime - wide enough to capture moves
    "TP_TREND": {"min": 0.020, "max": 0.060, "step": 0.005, "type": "float"},
    "TP_RANGE": {"min": 0.010, "max": 0.030, "step": 0.002, "type": "float"},
    "TP_VOLATILE": {"min": 0.030, "max": 0.100, "step": 0.005, "type": "float"},

    # SL per regime - V5 WIDER to survive noise
    "SL_TREND": {"min": -0.040, "max": -0.015, "step": 0.005, "type": "float"},
    "SL_RANGE": {"min": -0.030, "max": -0.010, "step": 0.005, "type": "float"},
    "SL_VOLATILE": {"min": -0.060, "max": -0.020, "step": 0.005, "type": "float"},

    # Regime detection
    "ADX_TREND": {"min": 20, "max": 30, "type": "int"},
    "BB_WIDTH_RANGE": {"min": 0.015, "max": 0.040, "step": 0.005, "type": "float"},
    "VOL_SPIKE": {"min": 1.8, "max": 3.0, "step": 0.2, "type": "float"},

    # LEVERAGE - V5 moderate
    "LEVERAGE_BASE": {"min": 2, "max": 7, "type": "int"},
    "LEVERAGE_MAX": {"min": 4, "max": 12, "type": "int"},

    # Hold times
    "MAX_HOLD_CANDLES": {"min": 48, "max": 192, "step": 12, "type": "int"},
    "MIN_HOLD_CANDLES": {"min": 3, "max": 10, "type": "int"},

    # BREAKEVEN (V5 NEW - replaces trailing)
    "BREAKEVEN_TRIGGER": {"min": 0.005, "max": 0.025, "step": 0.005, "type": "float"},
    "BREAKEVEN_OFFSET": {"min": 0.001, "max": 0.005, "step": 0.001, "type": "float"},

    # Partial TP
    "PARTIAL_TP_PCT": {"min": 30, "max": 80, "step": 10, "type": "int"},
    "EXTENDED_TP_MULT": {"min": 15, "max": 35, "step": 5, "type": "int"},  # /10

    # BTC filter (0=off, 1=EMA filter, 2=strict EMA+momentum)
    "BTC_FILTER": {"min": 0, "max": 2, "type": "int"},
}

INITIAL_WALLET = 10000.0
STAKE_PCT = 0.01
MAX_OPEN_TRADES = 20
TRADING_FEE = 0.0004  # 0.04% taker
NUM_MONTHS = 6.0  # For monthly calculation


def sample_params(seed):
    random.seed(seed)
    params = {}
    for name, spec in PARAM_SPACE.items():
        if spec["type"] == "int":
            step = spec.get("step", 1)
            choices = list(range(spec["min"], spec["max"] + 1, step))
            params[name] = random.choice(choices)
        else:
            step = spec.get("step", 0.001)
            steps = int(round((spec["max"] - spec["min"]) / step))
            params[name] = round(spec["min"] + random.randint(0, max(steps, 1)) * step, 4)

    # Enforce ordering constraints
    params["TP_VOLATILE"] = max(params["TP_VOLATILE"], params["TP_TREND"])
    params["TP_TREND"] = max(params["TP_TREND"], params["TP_RANGE"])
    params["SL_VOLATILE"] = min(params["SL_VOLATILE"], params["SL_TREND"])
    params["SL_TREND"] = min(params["SL_TREND"], params["SL_RANGE"])
    params["LEVERAGE_MAX"] = max(params["LEVERAGE_MAX"], params["LEVERAGE_BASE"])

    # Convert scaled params
    params["PARTIAL_TP_PCT_REAL"] = params["PARTIAL_TP_PCT"] / 100.0
    params["EXTENDED_TP_MULT_REAL"] = params["EXTENDED_TP_MULT"] / 10.0

    return params


def load_cache():
    """Load all pair cache files, add derived columns, and pre-merge BTC filter.

    Returns dict of pair_key -> dict with pre-computed numpy arrays:
        close, high, low, open, ml_pred, long_score, vol_ratio, do_predict,
        adx14, _atr_pct, _atr_pct_ma50, _bb_width,
        btc_bullish_1, btc_bullish_2 (pre-computed BTC filter flags)
    """
    cache_files = [f for f in os.listdir(CACHE_DIR) if f.endswith(".pkl")]
    if not cache_files:
        print(f"ERROR: No cache files found in {CACHE_DIR}")
        print("Run HFTBrain_cacher backtest first to generate cache.")
        sys.exit(1)

    # First, load BTC data and compute filter indicators
    btc_df = None
    for cf in sorted(cache_files):
        if "BTC" in cf:
            btc_df = pd.read_pickle(os.path.join(CACHE_DIR, cf))
            break

    btc_filter_data = None
    if btc_df is not None:
        btc_ema21 = ta.EMA(btc_df, timeperiod=21)
        btc_ema50 = ta.EMA(btc_df, timeperiod=50)
        btc_mom = btc_df["close"].pct_change(12)
        btc_filter_data = pd.DataFrame({
            "date": btc_df["date"],
            "btc_close": btc_df["close"],
            "btc_ema21": btc_ema21,
            "btc_ema50": btc_ema50,
            "btc_mom": btc_mom,
        })
        print(f"BTC filter data loaded ({len(btc_filter_data)} rows)")

    # Load all pairs and pre-compute everything
    pair_data = {}
    for cf in sorted(cache_files):
        df = pd.read_pickle(os.path.join(CACHE_DIR, cf))

        # Add derived columns for regime detection
        atr14 = ta.ATR(df, timeperiod=14)
        df["_atr_pct"] = atr14 / (df["close"] + 1e-9)
        df["_atr_pct_ma50"] = df["_atr_pct"].rolling(50).mean()
        bb = ta.BBANDS(df, timeperiod=20, nbdevup=2.0, nbdevdn=2.0)
        df["_bb_width"] = (bb["upperband"] - bb["lowerband"]) / (df["close"] + 1e-9)

        # Pre-merge BTC filter data (ONE merge per pair, not per combo)
        if btc_filter_data is not None:
            merged = df.merge(btc_filter_data, on="date", how="left")
            df["btc_bullish_1"] = (merged["btc_close"] > merged["btc_ema21"]).values
            df["btc_bullish_2"] = (
                (merged["btc_close"] > merged["btc_ema50"]) &
                (merged["btc_mom"] > -0.005)
            ).values
        else:
            df["btc_bullish_1"] = True
            df["btc_bullish_2"] = True

        df = df.reset_index(drop=True)
        pair_data[cf.replace(".pkl", "")] = df

    return pair_data


def recompute_regime(df, params):
    """Recompute regime with custom thresholds."""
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
    """Scale leverage based on ML confidence."""
    ml_abs = abs(ml_pred) * 100
    base = params["LEVERAGE_BASE"]
    mx = params["LEVERAGE_MAX"]
    if ml_abs < 0.5:
        return base
    ratio = min((ml_abs - 0.5) / 1.5, 1.0)
    return int(base + ratio * (mx - base))


def simulate_strategy(pair_data, params):
    """Simulate V5 strategy across all pairs.

    Key differences from V4:
    - No trailing stop, breakeven only
    - Intra-candle SL/TP using high/low
    - BTC macro filter (pre-computed in load_cache)
    - Wider stoploss
    - Uses numpy arrays for speed
    """
    wallet = INITIAL_WALLET
    peak_wallet = INITIAL_WALLET
    max_drawdown = 0.0
    total_trades = 0
    wins = 0
    losses = 0
    total_duration = 0
    gross_profit = 0.0
    gross_loss = 0.0
    exit_reasons = {}

    ml_min = params["ML_CONFIDENCE"] / 100
    min_score = params["ENTRY_SCORE_MIN"]
    vol_filter = params["VOL_FILTER"]
    partial_pct = params["PARTIAL_TP_PCT_REAL"]
    ext_mult = params["EXTENDED_TP_MULT_REAL"]
    breakeven_trigger = params["BREAKEVEN_TRIGGER"]
    breakeven_offset = params["BREAKEVEN_OFFSET"]
    btc_filter = params["BTC_FILTER"]

    # Regime params
    adx_trend_thresh = params["ADX_TREND"]
    bb_width_thresh = params["BB_WIDTH_RANGE"]
    vol_spike_thresh = params["VOL_SPIKE"]

    # SL/TP per regime
    sl_by_regime = [params["SL_RANGE"], params["SL_TREND"], params["SL_VOLATILE"]]
    tp_by_regime = [params["TP_RANGE"], params["TP_TREND"], params["TP_VOLATILE"]]

    # Track global open trades count
    all_open_trades = 0

    for pair_key, df in pair_data.items():
        n = len(df)
        if n < 100:
            continue

        # Extract numpy arrays ONCE per pair (no copy needed - read-only)
        close_arr = df["close"].values
        high_arr = df["high"].values
        low_arr = df["low"].values
        ml_pred_arr = df["ml_pred"].values
        long_score_arr = df["long_score"].values
        vol_ratio_arr = df["vol_ratio"].values
        do_predict_arr = df["do_predict"].values
        adx_arr = df["adx14"].values
        atr_pct_arr = df["_atr_pct"].values
        atr_pct_ma50_arr = df["_atr_pct_ma50"].values
        bb_width_arr = df["_bb_width"].values

        # Pre-compute regime array (vectorized, no df.copy needed)
        is_trending = adx_arr > adx_trend_thresh
        is_volatile = (vol_ratio_arr > vol_spike_thresh) | (atr_pct_arr > atr_pct_ma50_arr * 1.5)
        is_ranging = (~is_trending) & (bb_width_arr < bb_width_thresh)
        regime_arr = np.zeros(n, dtype=np.int32)
        regime_arr[is_ranging] = 0
        regime_arr[is_trending] = 1
        regime_arr[is_volatile] = 2

        # Pre-computed BTC filter (from load_cache)
        btc_bullish = None
        if btc_filter == 1:
            btc_bullish = df["btc_bullish_1"].values
        elif btc_filter == 2:
            btc_bullish = df["btc_bullish_2"].values

        pair_open = []  # list of (entry_idx, entry_price, lev, entry_wallet, partial_done, highest_profit)

        for i in range(100, n):
            high = high_arr[i]
            low = low_arr[i]
            close = close_arr[i]

            new_open = []
            for t in pair_open:
                entry_idx, entry_price, lev, entry_w, partial_done, max_profit_seen = t
                candles_held = i - entry_idx

                # Intra-candle price extremes for LONG trades
                raw_pnl_close = (close / entry_price - 1)
                raw_pnl_high = (high / entry_price - 1)
                raw_pnl_low = (low / entry_price - 1)

                pnl_close = raw_pnl_close * lev
                pnl_high = raw_pnl_high * lev
                pnl_low = raw_pnl_low * lev

                # Track max profit for breakeven
                current_max = max(max_profit_seen, pnl_high)

                regime = regime_arr[i]
                exit_reason = None
                exit_pnl = pnl_close  # default: exit at close

                if candles_held < params["MIN_HOLD_CANDLES"]:
                    new_open.append((entry_idx, entry_price, lev, entry_w, partial_done, current_max))
                    continue

                # === STOPLOSS (V5: wider, regime-based) ===
                base_sl = sl_by_regime[regime]

                # V5 BREAKEVEN: once profit exceeded trigger, SL = -offset
                effective_sl = base_sl
                if current_max > breakeven_trigger:
                    effective_sl = max(base_sl, -breakeven_offset)

                # Check SL using candle LOW (intra-candle check)
                if pnl_low <= effective_sl:
                    exit_reason = "stoploss"
                    exit_pnl = effective_sl  # worst case: stopped at exact SL level

                # === TAKE PROFIT ===
                tp = tp_by_regime[regime]

                # Partial TP: check using candle HIGH
                if exit_reason is None and pnl_high >= tp and not partial_done and partial_pct > 0:
                    # Partial close at TP
                    stake = entry_w * STAKE_PCT * partial_pct
                    fee = stake * lev * TRADING_FEE * 2
                    profit = stake * tp - fee  # exit at TP level, not high
                    wallet += profit
                    if profit > 0:
                        gross_profit += profit
                    else:
                        gross_loss += abs(profit)
                    new_open.append((entry_idx, entry_price, lev, entry_w, True, current_max))
                    continue

                # Extended TP after partial
                if exit_reason is None and partial_done and pnl_high >= tp * ext_mult:
                    exit_reason = "tp_extended"
                    exit_pnl = tp * ext_mult

                # Full TP if no partial exit happened
                if exit_reason is None and not partial_done and pnl_high >= tp:
                    exit_reason = "takeprofit"
                    exit_pnl = tp

                # Timeout
                if exit_reason is None and candles_held > params["MAX_HOLD_CANDLES"]:
                    exit_reason = "timeout"
                    exit_pnl = pnl_close

                # ML reversal exit
                if exit_reason is None and candles_held > params["MIN_HOLD_CANDLES"] * 2:
                    if ml_pred_arr[i] < -0.01 and pnl_close < -0.003:
                        exit_reason = "ml_reversal"
                        exit_pnl = pnl_close

                if exit_reason:
                    remaining = (1 - partial_pct) if partial_done else 1.0
                    stake = entry_w * STAKE_PCT * remaining
                    fee = stake * lev * TRADING_FEE * 2
                    profit = stake * exit_pnl - fee
                    wallet += profit
                    total_trades += 1
                    total_duration += candles_held * 5
                    exit_reasons[exit_reason] = exit_reasons.get(exit_reason, 0) + 1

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

                    all_open_trades -= 1
                else:
                    new_open.append((entry_idx, entry_price, lev, entry_w, partial_done, current_max))

            pair_open = new_open

            # === LONG-ONLY ENTRY ===
            if len(pair_open) < 1 and all_open_trades < MAX_OPEN_TRADES and wallet > 100:
                if do_predict_arr[i] != 1:
                    continue

                # BTC filter check (pre-computed)
                if btc_bullish is not None and not btc_bullish[i]:
                    continue

                if (long_score_arr[i] >= min_score and
                    ml_pred_arr[i] > ml_min and
                    vol_ratio_arr[i] > vol_filter):
                    lev = get_dynamic_leverage(ml_pred_arr[i], params)
                    pair_open.append((i, close, lev, wallet, False, 0.0))
                    all_open_trades += 1

    profit_pct = ((wallet - INITIAL_WALLET) / INITIAL_WALLET) * 100
    monthly = profit_pct / NUM_MONTHS
    win_rate = (wins / max(total_trades, 1)) * 100
    avg_dur = total_duration / max(total_trades, 1)
    pf = gross_profit / max(gross_loss, 0.01)

    return {
        "profit_pct": round(profit_pct, 2),
        "monthly_pct": round(monthly, 2),
        "total_trades": total_trades,
        "wins": wins,
        "losses": losses,
        "win_rate": round(win_rate, 1),
        "avg_duration_min": round(avg_dur, 0),
        "max_drawdown": round(max_drawdown * 100, 2),
        "profit_factor": round(pf, 2),
        "final_wallet": round(wallet, 2),
        "exit_reasons": exit_reasons,
    }


def main():
    num_combos = int(sys.argv[1]) if len(sys.argv) > 1 else 300

    print(f"{'='*80}")
    print(f"  FAST EVALUATOR V5 - {num_combos} combos | 6-MONTH DATA")
    print(f"  LONG-ONLY | BREAKEVEN (no trailing) | MODERATE LEV | INTRA-CANDLE SL/TP")
    print(f"{'='*80}")
    print(f"Loading 6-month prediction cache...")

    pair_data = load_cache()

    # Show cache stats
    total_rows = sum(len(df) for df in pair_data.values())
    total_predict = sum((df["do_predict"] == 1).sum() for df in pair_data.values())
    first_df = list(pair_data.values())[0]
    date_range = f"{first_df['date'].min()} to {first_df['date'].max()}"
    print(f"Loaded {len(pair_data)} pairs | {total_rows:,} total rows | {total_predict:,} with predictions")
    print(f"Date range: {date_range}")

    print(f"\nStarting evaluation...")
    start_time = time.time()

    results = []
    best_monthly = -999
    best_params = None
    best_version = "none"

    for i in range(num_combos):
        seed = (i + 5000) * 337 + 73
        params = sample_params(seed)

        result = simulate_strategy(pair_data, params)
        result["version"] = f"v5_{i+1}"
        result["params"] = params
        results.append(result)

        monthly = result["monthly_pct"]
        marker = " ***" if monthly >= 15 else " **" if monthly >= 10 else " *" if monthly >= 5 else ""

        if (i + 1) % 10 == 0 or monthly >= 10:
            print(f"  [{i+1:3d}/{num_combos}] v5_{i+1:3d} = {monthly:+6.1f}%/mo ({result['profit_pct']:+.1f}% total) | "
                  f"{result['total_trades']:4d} trades | WR: {result['win_rate']:5.1f}% | "
                  f"DD: {result['max_drawdown']:5.1f}% | PF: {result['profit_factor']:5.2f} | "
                  f"L:{params['LEVERAGE_BASE']}-{params['LEVERAGE_MAX']}x "
                  f"BE:{params['BREAKEVEN_TRIGGER']*100:.1f}% "
                  f"BTC:{params['BTC_FILTER']}{marker}")

        if monthly > best_monthly:
            best_monthly = monthly
            best_params = params
            best_version = f"v5_{i+1}"

    elapsed = time.time() - start_time
    results.sort(key=lambda x: x["monthly_pct"], reverse=True)

    print(f"\n{'='*80}")
    print(f"  TOP 30 RESULTS ({elapsed:.0f}s | Target: 10%+/month over 6 months)")
    print(f"{'='*80}")
    print(f"{'Version':>10} {'Monthly':>8} {'Total':>8} {'Trades':>7} {'WR%':>6} {'DD%':>6} {'PF':>6} "
          f"{'Lev':>7} {'BE%':>5} {'BTC':>4} {'TP_ext':>7}")
    print("-" * 90)

    for r in results[:30]:
        p = r["params"]
        tp_ext = r["exit_reasons"].get("tp_extended", 0)
        print(f"  {r['version']:>8} {r['monthly_pct']:>+7.1f}% {r['profit_pct']:>+7.1f}% "
              f"{r['total_trades']:>6} {r['win_rate']:>5.1f}% {r['max_drawdown']:>5.1f}% "
              f"{r['profit_factor']:>5.2f} {p['LEVERAGE_BASE']}-{p['LEVERAGE_MAX']}x "
              f"{p['BREAKEVEN_TRIGGER']*100:>4.1f} {p['BTC_FILTER']:>3} {tp_ext:>6}")

    # Statistics
    profitable = [r for r in results if r["monthly_pct"] > 0]
    above_5 = [r for r in results if r["monthly_pct"] >= 5]
    above_10 = [r for r in results if r["monthly_pct"] >= 10]
    above_15 = [r for r in results if r["monthly_pct"] >= 15]

    print(f"\n--- STATISTICS ---")
    print(f"Profitable (>0%/mo):  {len(profitable):>4}/{len(results)} ({100*len(profitable)/len(results):.0f}%)")
    print(f"Above  5%/mo:         {len(above_5):>4}/{len(results)}")
    print(f"Above 10%/mo (GOOD):  {len(above_10):>4}/{len(results)}")
    print(f"Above 15%/mo (GREAT): {len(above_15):>4}/{len(results)}")

    if results:
        monthlies = [r["monthly_pct"] for r in results]
        print(f"Median: {sorted(monthlies)[len(monthlies)//2]:.2f}%/mo | Mean: {np.mean(monthlies):.2f}%/mo")

    print(f"\nBest: {best_version} = {best_monthly:+.2f}%/month ({best_monthly*6:+.1f}% total)")

    # Save results
    os.makedirs(RESULTS_DIR, exist_ok=True)

    # Full results
    with open(os.path.join(RESULTS_DIR, "fast_eval_v5_results.json"), "w") as f:
        json.dump(results, f, indent=2, default=str)

    # Save params of winners (15%+/month)
    winners = {r["version"]: r["params"] for r in results if r["monthly_pct"] >= 15}
    if not winners:
        winners = {r["version"]: r["params"] for r in results if r["monthly_pct"] >= 10}
    if not winners:
        # Take top 10
        winners = {r["version"]: r["params"] for r in results[:10]}

    with open(os.path.join(RESULTS_DIR, "v5_winners_params.json"), "w") as f:
        json.dump(winners, f, indent=2, default=str)

    print(f"\n{len(winners)} winner params saved to v5_winners_params.json")
    print(f"Full results saved to fast_eval_v5_results.json")

    # Show best params
    print(f"\nBest params ({best_version}):")
    for k, v in sorted(best_params.items()):
        if k.endswith("_REAL"):
            continue
        print(f"  {k:25s} = {v}")

    # Analyze what makes good strategies
    if above_10:
        print(f"\n--- ANALYSIS: What makes >10%/mo strategies? ---")
        good_params = [r["params"] for r in above_10]
        for param_name in ["LEVERAGE_BASE", "LEVERAGE_MAX", "BREAKEVEN_TRIGGER",
                           "BREAKEVEN_OFFSET", "ENTRY_SCORE_MIN", "BTC_FILTER",
                           "SL_TREND", "SL_RANGE", "TP_TREND", "TP_RANGE",
                           "PARTIAL_TP_PCT", "EXTENDED_TP_MULT"]:
            vals = [p[param_name] for p in good_params]
            print(f"  {param_name:25s}: avg={np.mean(vals):.3f}  min={min(vals):.3f}  max={max(vals):.3f}")


if __name__ == "__main__":
    main()
