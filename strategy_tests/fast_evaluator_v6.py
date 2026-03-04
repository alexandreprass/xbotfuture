"""
Fast Evaluator V6 - AGGRESSIVE: Target 100%+ in 6 months.

KEY CHANGES vs V5:
1. HIGH LEVERAGE (10-25x) - the main multiplier
2. LONG + SHORT entries (cache has short_score)
3. Allow 2 concurrent trades per pair (more exposure)
4. Optional breakeven (can disable - it cuts winners)
5. More aggressive TP targets with extended hold
6. Compounding effect from higher trade frequency

Usage:
    python fast_evaluator_v6.py [num_combos]
"""

import os, sys, pickle, random, json, time
from datetime import datetime
import numpy as np
import pandas as pd
import talib.abstract as ta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(BASE_DIR, "user_data", "strategies", "prediction_cache")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

# V6 AGGRESSIVE PARAMETER SPACE
PARAM_SPACE = {
    # Entry
    "ENTRY_SCORE_MIN": {"min": 5, "max": 8, "type": "int"},
    "ML_CONFIDENCE": {"min": 0.2, "max": 1.0, "step": 0.1, "type": "float"},
    "VOL_FILTER": {"min": 0.3, "max": 1.2, "step": 0.1, "type": "float"},

    # TP per regime
    "TP_TREND": {"min": 0.015, "max": 0.060, "step": 0.005, "type": "float"},
    "TP_RANGE": {"min": 0.008, "max": 0.030, "step": 0.002, "type": "float"},
    "TP_VOLATILE": {"min": 0.020, "max": 0.100, "step": 0.005, "type": "float"},

    # SL per regime - keep wide
    "SL_TREND": {"min": -0.040, "max": -0.012, "step": 0.004, "type": "float"},
    "SL_RANGE": {"min": -0.030, "max": -0.008, "step": 0.002, "type": "float"},
    "SL_VOLATILE": {"min": -0.060, "max": -0.015, "step": 0.005, "type": "float"},

    # Regime detection
    "ADX_TREND": {"min": 18, "max": 30, "type": "int"},
    "BB_WIDTH_RANGE": {"min": 0.015, "max": 0.045, "step": 0.005, "type": "float"},
    "VOL_SPIKE": {"min": 1.6, "max": 3.0, "step": 0.2, "type": "float"},

    # LEVERAGE - V6 AGGRESSIVE
    "LEVERAGE_BASE": {"min": 8, "max": 18, "step": 2, "type": "int"},
    "LEVERAGE_MAX": {"min": 12, "max": 25, "step": 1, "type": "int"},

    # Hold times
    "MAX_HOLD_CANDLES": {"min": 36, "max": 192, "step": 12, "type": "int"},
    "MIN_HOLD_CANDLES": {"min": 2, "max": 8, "type": "int"},

    # BREAKEVEN (0=off, 1=conservative, 2=tight)
    "BREAKEVEN_MODE": {"min": 0, "max": 2, "type": "int"},

    # Partial TP
    "PARTIAL_TP_PCT": {"min": 30, "max": 80, "step": 10, "type": "int"},
    "EXTENDED_TP_MULT": {"min": 15, "max": 40, "step": 5, "type": "int"},  # /10

    # BTC filter (0=off, 1=EMA filter, 2=strict)
    "BTC_FILTER": {"min": 0, "max": 2, "type": "int"},

    # SHORTS (0=off, 1=on)
    "ALLOW_SHORTS": {"min": 0, "max": 1, "type": "int"},
    "SHORT_SCORE_MIN": {"min": 5, "max": 8, "type": "int"},

    # Max trades per pair (1 or 2)
    "MAX_PER_PAIR": {"min": 1, "max": 2, "type": "int"},
}

INITIAL_WALLET = 10000.0
STAKE_PCT = 0.01
MAX_OPEN_TRADES = 20
TRADING_FEE = 0.0004  # 0.04% taker
NUM_MONTHS = 6.0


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

    # Enforce ordering
    params["TP_VOLATILE"] = max(params["TP_VOLATILE"], params["TP_TREND"])
    params["TP_TREND"] = max(params["TP_TREND"], params["TP_RANGE"])
    params["SL_VOLATILE"] = min(params["SL_VOLATILE"], params["SL_TREND"])
    params["SL_TREND"] = min(params["SL_TREND"], params["SL_RANGE"])
    params["LEVERAGE_MAX"] = max(params["LEVERAGE_MAX"], params["LEVERAGE_BASE"])

    # Derived
    params["PARTIAL_TP_PCT_REAL"] = params["PARTIAL_TP_PCT"] / 100.0
    params["EXTENDED_TP_MULT_REAL"] = params["EXTENDED_TP_MULT"] / 10.0

    return params


def load_cache():
    """Load cache with pre-merged BTC filter."""
    cache_files = [f for f in os.listdir(CACHE_DIR) if f.endswith(".pkl")]
    if not cache_files:
        print(f"ERROR: No cache files in {CACHE_DIR}")
        sys.exit(1)

    # Load BTC first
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

    pair_data = {}
    for cf in sorted(cache_files):
        df = pd.read_pickle(os.path.join(CACHE_DIR, cf))

        atr14 = ta.ATR(df, timeperiod=14)
        df["_atr_pct"] = atr14 / (df["close"] + 1e-9)
        df["_atr_pct_ma50"] = df["_atr_pct"].rolling(50).mean()
        bb = ta.BBANDS(df, timeperiod=20, nbdevup=2.0, nbdevdn=2.0)
        df["_bb_width"] = (bb["upperband"] - bb["lowerband"]) / (df["close"] + 1e-9)

        if btc_filter_data is not None:
            merged = df.merge(btc_filter_data, on="date", how="left")
            df["btc_bullish_1"] = (merged["btc_close"] > merged["btc_ema21"]).values
            df["btc_bullish_2"] = (
                (merged["btc_close"] > merged["btc_ema50"]) &
                (merged["btc_mom"] > -0.005)
            ).values
            # For shorts: BTC bearish
            df["btc_bearish_1"] = (~df["btc_bullish_1"])
            df["btc_bearish_2"] = (~df["btc_bullish_2"])
        else:
            df["btc_bullish_1"] = True
            df["btc_bullish_2"] = True
            df["btc_bearish_1"] = True
            df["btc_bearish_2"] = True

        df = df.reset_index(drop=True)
        pair_data[cf.replace(".pkl", "")] = df

    return pair_data


def get_dynamic_leverage(ml_pred, params):
    ml_abs = abs(ml_pred) * 100
    base = params["LEVERAGE_BASE"]
    mx = params["LEVERAGE_MAX"]
    if ml_abs < 0.3:
        return base
    ratio = min((ml_abs - 0.3) / 1.5, 1.0)
    return int(base + ratio * (mx - base))


def simulate_strategy(pair_data, params):
    """V6 aggressive simulation: longs + shorts, high leverage, multi-trade per pair."""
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
    long_trades = 0
    short_trades = 0
    long_profit = 0.0
    short_profit = 0.0

    ml_min = params["ML_CONFIDENCE"] / 100
    min_score = params["ENTRY_SCORE_MIN"]
    vol_filter = params["VOL_FILTER"]
    partial_pct = params["PARTIAL_TP_PCT_REAL"]
    ext_mult = params["EXTENDED_TP_MULT_REAL"]
    btc_filter = params["BTC_FILTER"]
    allow_shorts = params["ALLOW_SHORTS"] == 1
    short_score_min = params["SHORT_SCORE_MIN"]
    max_per_pair = params["MAX_PER_PAIR"]
    be_mode = params["BREAKEVEN_MODE"]

    # Breakeven settings by mode
    if be_mode == 0:
        be_trigger = 999  # never triggers
        be_offset = 0
    elif be_mode == 1:
        be_trigger = 0.015  # conservative: 1.5% profit before breakeven
        be_offset = 0.003
    else:
        be_trigger = 0.005  # tight: 0.5% profit
        be_offset = 0.001

    adx_trend_thresh = params["ADX_TREND"]
    bb_width_thresh = params["BB_WIDTH_RANGE"]
    vol_spike_thresh = params["VOL_SPIKE"]

    sl_by_regime = [params["SL_RANGE"], params["SL_TREND"], params["SL_VOLATILE"]]
    tp_by_regime = [params["TP_RANGE"], params["TP_TREND"], params["TP_VOLATILE"]]

    all_open_trades = 0

    for pair_key, df in pair_data.items():
        n = len(df)
        if n < 100:
            continue

        close_arr = df["close"].values
        high_arr = df["high"].values
        low_arr = df["low"].values
        ml_pred_arr = df["ml_pred"].values
        long_score_arr = df["long_score"].values
        short_score_arr = df["short_score"].values if "short_score" in df.columns else np.zeros(n)
        vol_ratio_arr = df["vol_ratio"].values
        do_predict_arr = df["do_predict"].values
        adx_arr = df["adx14"].values
        atr_pct_arr = df["_atr_pct"].values
        atr_pct_ma50_arr = df["_atr_pct_ma50"].values
        bb_width_arr = df["_bb_width"].values

        # Regime
        is_trending = adx_arr > adx_trend_thresh
        is_volatile = (vol_ratio_arr > vol_spike_thresh) | (atr_pct_arr > atr_pct_ma50_arr * 1.5)
        is_ranging = (~is_trending) & (bb_width_arr < bb_width_thresh)
        regime_arr = np.zeros(n, dtype=np.int32)
        regime_arr[is_ranging] = 0
        regime_arr[is_trending] = 1
        regime_arr[is_volatile] = 2

        # BTC filter
        btc_bull = None
        btc_bear = None
        if btc_filter == 1:
            btc_bull = df["btc_bullish_1"].values
            btc_bear = df["btc_bearish_1"].values
        elif btc_filter == 2:
            btc_bull = df["btc_bullish_2"].values
            btc_bear = df["btc_bearish_2"].values

        # Trades: (entry_idx, entry_price, lev, entry_wallet, partial_done, max_profit, side)
        # side: 1=long, -1=short
        pair_open = []

        for i in range(100, n):
            high = high_arr[i]
            low = low_arr[i]
            close = close_arr[i]

            new_open = []
            for t in pair_open:
                entry_idx, entry_price, lev, entry_w, partial_done, max_profit_seen, side = t
                candles_held = i - entry_idx

                # PnL calculation
                if side == 1:  # LONG
                    raw_pnl_close = (close / entry_price - 1)
                    raw_pnl_high = (high / entry_price - 1)
                    raw_pnl_low = (low / entry_price - 1)
                    pnl_best = raw_pnl_high * lev
                    pnl_worst = raw_pnl_low * lev
                else:  # SHORT
                    raw_pnl_close = (entry_price / close - 1)
                    raw_pnl_high = (entry_price / high - 1)  # worst for short
                    raw_pnl_low = (entry_price / low - 1)    # best for short
                    pnl_best = raw_pnl_low * lev
                    pnl_worst = raw_pnl_high * lev

                pnl_close = raw_pnl_close * lev
                current_max = max(max_profit_seen, pnl_best)

                regime = regime_arr[i]
                exit_reason = None
                exit_pnl = pnl_close

                if candles_held < params["MIN_HOLD_CANDLES"]:
                    new_open.append((entry_idx, entry_price, lev, entry_w, partial_done, current_max, side))
                    continue

                # STOPLOSS
                base_sl = sl_by_regime[regime]

                # Breakeven
                effective_sl = base_sl
                if current_max > be_trigger:
                    effective_sl = max(base_sl, -be_offset)

                if pnl_worst <= effective_sl:
                    exit_reason = "stoploss"
                    exit_pnl = effective_sl

                # TAKE PROFIT
                tp = tp_by_regime[regime]

                # Partial TP
                if exit_reason is None and pnl_best >= tp and not partial_done and partial_pct > 0:
                    stake = entry_w * STAKE_PCT * partial_pct
                    fee = stake * lev * TRADING_FEE * 2
                    profit = stake * tp - fee
                    wallet += profit
                    if profit > 0:
                        gross_profit += profit
                    else:
                        gross_loss += abs(profit)
                    if side == 1:
                        long_profit += profit
                    else:
                        short_profit += profit
                    new_open.append((entry_idx, entry_price, lev, entry_w, True, current_max, side))
                    continue

                # Extended TP
                if exit_reason is None and partial_done and pnl_best >= tp * ext_mult:
                    exit_reason = "tp_extended"
                    exit_pnl = tp * ext_mult

                # Full TP
                if exit_reason is None and not partial_done and pnl_best >= tp:
                    exit_reason = "takeprofit"
                    exit_pnl = tp

                # Timeout
                if exit_reason is None and candles_held > params["MAX_HOLD_CANDLES"]:
                    exit_reason = "timeout"
                    exit_pnl = pnl_close

                # ML reversal
                if exit_reason is None and candles_held > params["MIN_HOLD_CANDLES"] * 2:
                    if side == 1 and ml_pred_arr[i] < -0.01 and pnl_close < -0.003:
                        exit_reason = "ml_reversal"
                        exit_pnl = pnl_close
                    elif side == -1 and ml_pred_arr[i] > 0.01 and pnl_close < -0.003:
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

                    if side == 1:
                        long_trades += 1
                        long_profit += profit
                    else:
                        short_trades += 1
                        short_profit += profit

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
                    new_open.append((entry_idx, entry_price, lev, entry_w, partial_done, current_max, side))

            pair_open = new_open

            # === ENTRIES ===
            num_pair_open = len(pair_open)
            if num_pair_open >= max_per_pair or all_open_trades >= MAX_OPEN_TRADES or wallet < 100:
                continue
            if do_predict_arr[i] != 1:
                continue

            # Count longs and shorts open for this pair
            longs_open = sum(1 for t in pair_open if t[6] == 1)
            shorts_open = sum(1 for t in pair_open if t[6] == -1)

            # LONG ENTRY
            if longs_open < max_per_pair and all_open_trades < MAX_OPEN_TRADES:
                btc_ok = btc_bull is None or btc_bull[i]
                if (btc_ok and
                    long_score_arr[i] >= min_score and
                    ml_pred_arr[i] > ml_min and
                    vol_ratio_arr[i] > vol_filter):
                    lev = get_dynamic_leverage(ml_pred_arr[i], params)
                    pair_open.append((i, close, lev, wallet, False, 0.0, 1))
                    all_open_trades += 1

            # SHORT ENTRY
            if (allow_shorts and shorts_open < 1 and
                all_open_trades < MAX_OPEN_TRADES and
                num_pair_open + (1 if longs_open < max_per_pair else 0) < max_per_pair + 1):
                btc_ok = btc_bear is None or btc_bear[i]
                if (btc_ok and
                    short_score_arr[i] >= short_score_min and
                    ml_pred_arr[i] < -ml_min and
                    vol_ratio_arr[i] > vol_filter):
                    lev = get_dynamic_leverage(ml_pred_arr[i], params)
                    pair_open.append((i, close, lev, wallet, False, 0.0, -1))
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
        "long_trades": long_trades,
        "short_trades": short_trades,
        "long_profit": round(long_profit, 2),
        "short_profit": round(short_profit, 2),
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
    num_combos = int(sys.argv[1]) if len(sys.argv) > 1 else 500

    print(f"{'='*90}")
    print(f"  FAST EVALUATOR V6 AGGRESSIVE - {num_combos} combos | 6-MONTH DATA")
    print(f"  LONG+SHORT | HIGH LEV 10-25x | MULTI-TRADE/PAIR | TARGET: 100%+ (6mo)")
    print(f"{'='*90}")
    print(f"Loading 6-month prediction cache...")

    pair_data = load_cache()

    total_rows = sum(len(df) for df in pair_data.values())
    total_predict = sum((df["do_predict"] == 1).sum() for df in pair_data.values())
    first_df = list(pair_data.values())[0]
    date_range = f"{first_df['date'].min()} to {first_df['date'].max()}"
    print(f"Loaded {len(pair_data)} pairs | {total_rows:,} rows | {total_predict:,} predictions")
    print(f"Date range: {date_range}")

    print(f"\nStarting evaluation...")
    start_time = time.time()

    results = []
    best_monthly = -999
    best_params = None
    best_version = "none"

    for i in range(num_combos):
        seed = (i + 8000) * 449 + 97  # Different seed space from V5
        params = sample_params(seed)

        result = simulate_strategy(pair_data, params)
        result["version"] = f"v6_{i+1}"
        result["params"] = params
        results.append(result)

        monthly = result["monthly_pct"]
        marker = " ****" if monthly >= 20 else " ***" if monthly >= 15 else " **" if monthly >= 10 else " *" if monthly >= 5 else ""

        if (i + 1) % 10 == 0 or monthly >= 10:
            shorts_info = f"S:{result['short_trades']}" if result['short_trades'] > 0 else "L-only"
            print(f"  [{i+1:3d}/{num_combos}] v6_{i+1:3d} = {monthly:+7.1f}%/mo ({result['profit_pct']:+7.1f}% tot) | "
                  f"{result['total_trades']:5d}t | WR:{result['win_rate']:5.1f}% | "
                  f"DD:{result['max_drawdown']:5.1f}% | PF:{result['profit_factor']:5.2f} | "
                  f"L:{params['LEVERAGE_BASE']}-{params['LEVERAGE_MAX']}x "
                  f"BE:{params['BREAKEVEN_MODE']} {shorts_info}{marker}")

        if monthly > best_monthly:
            best_monthly = monthly
            best_params = params
            best_version = f"v6_{i+1}"

    elapsed = time.time() - start_time
    results.sort(key=lambda x: x["monthly_pct"], reverse=True)

    print(f"\n{'='*90}")
    print(f"  TOP 30 RESULTS ({elapsed:.0f}s | Target: 16.7%+/month = 100%+ in 6 months)")
    print(f"{'='*90}")
    print(f"{'Ver':>8} {'Mo%':>8} {'Tot%':>8} {'Trades':>6} {'L/S':>10} {'WR%':>6} {'DD%':>6} {'PF':>6} "
          f"{'Lev':>8} {'BE':>3} {'BTC':>4} {'TP_x':>5}")
    print("-" * 100)

    for r in results[:30]:
        p = r["params"]
        tp_ext = r["exit_reasons"].get("tp_extended", 0)
        ls = f"{r['long_trades']}/{r['short_trades']}"
        print(f"  {r['version']:>6} {r['monthly_pct']:>+7.1f}% {r['profit_pct']:>+7.1f}% "
              f"{r['total_trades']:>5} {ls:>10} {r['win_rate']:>5.1f}% {r['max_drawdown']:>5.1f}% "
              f"{r['profit_factor']:>5.2f} {p['LEVERAGE_BASE']:>2}-{p['LEVERAGE_MAX']}x "
              f"{p['BREAKEVEN_MODE']:>2} {p['BTC_FILTER']:>3} {tp_ext:>5}")

    # Statistics
    profitable = [r for r in results if r["monthly_pct"] > 0]
    above_5 = [r for r in results if r["monthly_pct"] >= 5]
    above_10 = [r for r in results if r["monthly_pct"] >= 10]
    above_15 = [r for r in results if r["monthly_pct"] >= 15]
    above_17 = [r for r in results if r["monthly_pct"] >= 16.7]

    print(f"\n--- STATISTICS ---")
    print(f"Profitable (>0%/mo):     {len(profitable):>4}/{len(results)} ({100*len(profitable)/len(results):.0f}%)")
    print(f"Above  5%/mo:            {len(above_5):>4}/{len(results)}")
    print(f"Above 10%/mo:            {len(above_10):>4}/{len(results)}")
    print(f"Above 15%/mo:            {len(above_15):>4}/{len(results)}")
    print(f"Above 16.7%/mo (100%+):  {len(above_17):>4}/{len(results)}")

    if results:
        monthlies = [r["monthly_pct"] for r in results]
        print(f"Median: {sorted(monthlies)[len(monthlies)//2]:.2f}%/mo | Mean: {np.mean(monthlies):.2f}%/mo")

    # Analyze shorts contribution
    with_shorts = [r for r in results if r["short_trades"] > 0]
    wo_shorts = [r for r in results if r["short_trades"] == 0]
    if with_shorts and wo_shorts:
        avg_ws = np.mean([r["monthly_pct"] for r in with_shorts])
        avg_wos = np.mean([r["monthly_pct"] for r in wo_shorts])
        print(f"\nShorts analysis:")
        print(f"  With shorts ({len(with_shorts)}):    avg={avg_ws:+.2f}%/mo")
        print(f"  Without shorts ({len(wo_shorts)}): avg={avg_wos:+.2f}%/mo")
        avg_sp = np.mean([r["short_profit"] for r in with_shorts])
        print(f"  Avg short profit: ${avg_sp:+.0f}")

    # Analyze breakeven modes
    for be in [0, 1, 2]:
        be_results = [r for r in results if r["params"]["BREAKEVEN_MODE"] == be]
        if be_results:
            be_labels = ["OFF", "Conservative", "Tight"]
            avg = np.mean([r["monthly_pct"] for r in be_results])
            best_be = max(r["monthly_pct"] for r in be_results)
            print(f"  BE={be} ({be_labels[be]}): avg={avg:+.2f}%/mo, best={best_be:+.2f}%/mo ({len(be_results)} results)")

    print(f"\nBest: {best_version} = {best_monthly:+.2f}%/month ({best_monthly*6:+.1f}% total)")

    # Save
    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(os.path.join(RESULTS_DIR, "fast_eval_v6_results.json"), "w") as f:
        json.dump(results, f, indent=2, default=str)

    # Winners
    winners = {r["version"]: r["params"] for r in results if r["monthly_pct"] >= 16.7}
    if not winners:
        winners = {r["version"]: r["params"] for r in results if r["monthly_pct"] >= 10}
    if not winners:
        winners = {r["version"]: r["params"] for r in results[:10]}

    with open(os.path.join(RESULTS_DIR, "v6_winners_params.json"), "w") as f:
        json.dump(winners, f, indent=2, default=str)

    print(f"{len(winners)} winner params saved to v6_winners_params.json")

    # Best params
    print(f"\nBest params ({best_version}):")
    for k, v in sorted(best_params.items()):
        if k.endswith("_REAL"):
            continue
        print(f"  {k:25s} = {v}")

    # Analyze what makes >5% strategies
    good = [r for r in results if r["monthly_pct"] >= 5]
    if good:
        print(f"\n--- ANALYSIS: What makes >{5}%/mo strategies? ({len(good)} found) ---")
        gp = [r["params"] for r in good]
        for pn in ["LEVERAGE_BASE", "LEVERAGE_MAX", "BREAKEVEN_MODE",
                    "ENTRY_SCORE_MIN", "BTC_FILTER", "ALLOW_SHORTS",
                    "SL_TREND", "SL_RANGE", "TP_TREND", "TP_RANGE",
                    "PARTIAL_TP_PCT", "EXTENDED_TP_MULT", "MAX_PER_PAIR",
                    "ML_CONFIDENCE", "MAX_HOLD_CANDLES"]:
            vals = [p[pn] for p in gp]
            print(f"  {pn:25s}: avg={np.mean(vals):.3f}  min={min(vals):.3f}  max={max(vals):.3f}")


if __name__ == "__main__":
    main()
