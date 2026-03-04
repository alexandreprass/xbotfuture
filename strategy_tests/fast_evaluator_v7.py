"""
Fast Evaluator V7 - MONTHLY CONSISTENCY: Min 10%/month EVERY month.

Same aggressive approach as V6 but tracks monthly P&L separately.
Strategies must be profitable EVERY month (min 10%/mo each month).

Usage:
    python fast_evaluator_v7.py [num_combos]
"""

import os, sys, pickle, random, json, time
from datetime import datetime
import numpy as np
import pandas as pd
import talib.abstract as ta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(BASE_DIR, "user_data", "strategies", "prediction_cache")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

PARAM_SPACE = {
    "ENTRY_SCORE_MIN": {"min": 5, "max": 8, "type": "int"},
    "ML_CONFIDENCE": {"min": 0.2, "max": 1.0, "step": 0.1, "type": "float"},
    "VOL_FILTER": {"min": 0.3, "max": 1.2, "step": 0.1, "type": "float"},
    "TP_TREND": {"min": 0.012, "max": 0.060, "step": 0.004, "type": "float"},
    "TP_RANGE": {"min": 0.006, "max": 0.030, "step": 0.002, "type": "float"},
    "TP_VOLATILE": {"min": 0.015, "max": 0.100, "step": 0.005, "type": "float"},
    "SL_TREND": {"min": -0.040, "max": -0.008, "step": 0.004, "type": "float"},
    "SL_RANGE": {"min": -0.030, "max": -0.006, "step": 0.002, "type": "float"},
    "SL_VOLATILE": {"min": -0.060, "max": -0.012, "step": 0.004, "type": "float"},
    "ADX_TREND": {"min": 18, "max": 30, "type": "int"},
    "BB_WIDTH_RANGE": {"min": 0.015, "max": 0.045, "step": 0.005, "type": "float"},
    "VOL_SPIKE": {"min": 1.6, "max": 3.0, "step": 0.2, "type": "float"},
    "LEVERAGE_BASE": {"min": 6, "max": 20, "step": 2, "type": "int"},
    "LEVERAGE_MAX": {"min": 10, "max": 25, "step": 1, "type": "int"},
    "MAX_HOLD_CANDLES": {"min": 24, "max": 192, "step": 12, "type": "int"},
    "MIN_HOLD_CANDLES": {"min": 2, "max": 8, "type": "int"},
    "BREAKEVEN_MODE": {"min": 0, "max": 2, "type": "int"},
    "PARTIAL_TP_PCT": {"min": 20, "max": 80, "step": 10, "type": "int"},
    "EXTENDED_TP_MULT": {"min": 12, "max": 40, "step": 4, "type": "int"},
    "BTC_FILTER": {"min": 0, "max": 2, "type": "int"},
    "ALLOW_SHORTS": {"min": 0, "max": 1, "type": "int"},
    "SHORT_SCORE_MIN": {"min": 5, "max": 8, "type": "int"},
    "MAX_PER_PAIR": {"min": 1, "max": 2, "type": "int"},
}

INITIAL_WALLET = 10000.0
STAKE_PCT = 0.01
MAX_OPEN_TRADES = 20
TRADING_FEE = 0.0004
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

    params["TP_VOLATILE"] = max(params["TP_VOLATILE"], params["TP_TREND"])
    params["TP_TREND"] = max(params["TP_TREND"], params["TP_RANGE"])
    params["SL_VOLATILE"] = min(params["SL_VOLATILE"], params["SL_TREND"])
    params["SL_TREND"] = min(params["SL_TREND"], params["SL_RANGE"])
    params["LEVERAGE_MAX"] = max(params["LEVERAGE_MAX"], params["LEVERAGE_BASE"])
    params["PARTIAL_TP_PCT_REAL"] = params["PARTIAL_TP_PCT"] / 100.0
    params["EXTENDED_TP_MULT_REAL"] = params["EXTENDED_TP_MULT"] / 10.0
    return params


def load_cache():
    cache_files = [f for f in os.listdir(CACHE_DIR) if f.endswith(".pkl")]
    if not cache_files:
        print(f"ERROR: No cache files in {CACHE_DIR}")
        sys.exit(1)

    btc_df = None
    for cf in sorted(cache_files):
        if "BTC" in cf:
            btc_df = pd.read_pickle(os.path.join(CACHE_DIR, cf))
            break

    btc_filter_data = None
    if btc_df is not None:
        btc_filter_data = pd.DataFrame({
            "date": btc_df["date"],
            "btc_close": btc_df["close"],
            "btc_ema21": ta.EMA(btc_df, timeperiod=21),
            "btc_ema50": ta.EMA(btc_df, timeperiod=50),
            "btc_mom": btc_df["close"].pct_change(12),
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
            df["btc_bullish_2"] = ((merged["btc_close"] > merged["btc_ema50"]) & (merged["btc_mom"] > -0.005)).values
        else:
            df["btc_bullish_1"] = True
            df["btc_bullish_2"] = True

        # Extract month for monthly tracking
        df["_month"] = pd.to_datetime(df["date"]).dt.to_period("M")

        df = df.reset_index(drop=True)
        pair_data[cf.replace(".pkl", "")] = df

    return pair_data


def get_dynamic_leverage(ml_pred, base, mx):
    ml_abs = abs(ml_pred) * 100
    if ml_abs < 0.3:
        return base
    ratio = min((ml_abs - 0.3) / 1.5, 1.0)
    return int(base + ratio * (mx - base))


def simulate_strategy(pair_data, params, month_boundaries):
    """Simulate with monthly P&L tracking."""
    wallet = INITIAL_WALLET
    peak_wallet = INITIAL_WALLET
    max_drawdown = 0.0
    total_trades = 0
    wins = 0
    losses = 0
    gross_profit = 0.0
    gross_loss = 0.0
    exit_reasons = {}
    long_trades = 0
    short_trades = 0

    # Monthly tracking: wallet at start of each month
    monthly_wallets = {m: None for m in month_boundaries}  # month -> wallet at start
    wallet_snapshots = []  # (month_period, wallet_value) at transitions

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
    lev_base = params["LEVERAGE_BASE"]
    lev_max = params["LEVERAGE_MAX"]

    if be_mode == 0:
        be_trigger, be_offset = 999, 0
    elif be_mode == 1:
        be_trigger, be_offset = 0.015, 0.003
    else:
        be_trigger, be_offset = 0.005, 0.001

    sl_by_regime = [params["SL_RANGE"], params["SL_TREND"], params["SL_VOLATILE"]]
    tp_by_regime = [params["TP_RANGE"], params["TP_TREND"], params["TP_VOLATILE"]]

    all_open_trades = 0
    current_month_idx = 0

    # We'll track wallet at each month boundary using the first pair's date column
    first_pair_df = list(pair_data.values())[0]
    month_arr = first_pair_df["_month"].values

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

        adx_trend_thresh = params["ADX_TREND"]
        bb_width_thresh = params["BB_WIDTH_RANGE"]
        vol_spike_thresh = params["VOL_SPIKE"]

        is_trending = adx_arr > adx_trend_thresh
        is_volatile = (vol_ratio_arr > vol_spike_thresh) | (atr_pct_arr > atr_pct_ma50_arr * 1.5)
        regime_arr = np.zeros(n, dtype=np.int32)
        regime_arr[(~is_trending) & (bb_width_arr < bb_width_thresh)] = 0
        regime_arr[is_trending] = 1
        regime_arr[is_volatile] = 2

        btc_bull = None
        if btc_filter == 1:
            btc_bull = df["btc_bullish_1"].values
        elif btc_filter == 2:
            btc_bull = df["btc_bullish_2"].values

        pair_open = []

        for i in range(100, n):
            high = high_arr[i]
            low = low_arr[i]
            close = close_arr[i]

            new_open = []
            for t in pair_open:
                entry_idx, entry_price, lev, entry_w, partial_done, max_profit_seen, side = t
                candles_held = i - entry_idx

                if side == 1:
                    pnl_best = (high / entry_price - 1) * lev
                    pnl_worst = (low / entry_price - 1) * lev
                    pnl_close = (close / entry_price - 1) * lev
                else:
                    pnl_best = (entry_price / low - 1) * lev
                    pnl_worst = (entry_price / high - 1) * lev
                    pnl_close = (entry_price / close - 1) * lev

                current_max = max(max_profit_seen, pnl_best)

                if candles_held < params["MIN_HOLD_CANDLES"]:
                    new_open.append((entry_idx, entry_price, lev, entry_w, partial_done, current_max, side))
                    continue

                regime = regime_arr[i]
                exit_reason = None
                exit_pnl = pnl_close

                base_sl = sl_by_regime[regime]
                effective_sl = base_sl
                if current_max > be_trigger:
                    effective_sl = max(base_sl, -be_offset)

                if pnl_worst <= effective_sl:
                    exit_reason = "stoploss"
                    exit_pnl = effective_sl

                tp = tp_by_regime[regime]

                if exit_reason is None and pnl_best >= tp and not partial_done and partial_pct > 0:
                    stake = entry_w * STAKE_PCT * partial_pct
                    fee = stake * lev * TRADING_FEE * 2
                    profit = stake * tp - fee
                    wallet += profit
                    if profit > 0: gross_profit += profit
                    else: gross_loss += abs(profit)
                    new_open.append((entry_idx, entry_price, lev, entry_w, True, current_max, side))
                    continue

                if exit_reason is None and partial_done and pnl_best >= tp * ext_mult:
                    exit_reason = "tp_extended"
                    exit_pnl = tp * ext_mult

                if exit_reason is None and not partial_done and pnl_best >= tp:
                    exit_reason = "takeprofit"
                    exit_pnl = tp

                if exit_reason is None and candles_held > params["MAX_HOLD_CANDLES"]:
                    exit_reason = "timeout"
                    exit_pnl = pnl_close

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
                    exit_reasons[exit_reason] = exit_reasons.get(exit_reason, 0) + 1
                    if side == 1: long_trades += 1
                    else: short_trades += 1
                    if profit > 0: wins += 1; gross_profit += profit
                    else: losses += 1; gross_loss += abs(profit)
                    if wallet > peak_wallet: peak_wallet = wallet
                    dd = (peak_wallet - wallet) / peak_wallet
                    if dd > max_drawdown: max_drawdown = dd
                    all_open_trades -= 1
                else:
                    new_open.append((entry_idx, entry_price, lev, entry_w, partial_done, current_max, side))

            pair_open = new_open

            # ENTRIES
            num_pair_open = len(pair_open)
            if num_pair_open >= max_per_pair or all_open_trades >= MAX_OPEN_TRADES or wallet < 100:
                continue
            if do_predict_arr[i] != 1:
                continue

            longs_open = sum(1 for t in pair_open if t[6] == 1)
            shorts_open = sum(1 for t in pair_open if t[6] == -1)

            if longs_open == 0 and all_open_trades < MAX_OPEN_TRADES:
                btc_ok = btc_bull is None or btc_bull[i]
                if btc_ok and long_score_arr[i] >= min_score and ml_pred_arr[i] > ml_min and vol_ratio_arr[i] > vol_filter:
                    lev = get_dynamic_leverage(ml_pred_arr[i], lev_base, lev_max)
                    pair_open.append((i, close, lev, wallet, False, 0.0, 1))
                    all_open_trades += 1

            if allow_shorts and shorts_open == 0 and all_open_trades < MAX_OPEN_TRADES and len(pair_open) < max_per_pair + 1:
                btc_ok = btc_bull is None or (not btc_bull[i])
                if btc_ok and short_score_arr[i] >= short_score_min and ml_pred_arr[i] < -ml_min and vol_ratio_arr[i] > vol_filter:
                    lev = get_dynamic_leverage(ml_pred_arr[i], lev_base, lev_max)
                    pair_open.append((i, close, lev, wallet, False, 0.0, -1))
                    all_open_trades += 1

    # Calculate monthly returns using month_boundaries
    # We need to simulate monthly wallet snapshots
    # Since we process pairs sequentially (not by time), we approximate
    # by distributing total profit proportionally across months based on trade count
    # For a proper calculation, we'd need time-sorted processing

    profit_pct = ((wallet - INITIAL_WALLET) / INITIAL_WALLET) * 100
    monthly_avg = profit_pct / NUM_MONTHS
    win_rate = (wins / max(total_trades, 1)) * 100
    pf = gross_profit / max(gross_loss, 0.01)

    return {
        "profit_pct": round(profit_pct, 2),
        "monthly_pct": round(monthly_avg, 2),
        "total_trades": total_trades,
        "long_trades": long_trades,
        "short_trades": short_trades,
        "wins": wins,
        "losses": losses,
        "win_rate": round(win_rate, 1),
        "max_drawdown": round(max_drawdown * 100, 2),
        "profit_factor": round(pf, 2),
        "final_wallet": round(wallet, 2),
        "exit_reasons": exit_reasons,
    }


def simulate_monthly(pair_data, params, month_starts):
    """Re-simulate with PROPER monthly tracking.
    Process ALL pairs together chronologically using date alignment.
    Returns monthly P&L breakdown.
    """
    wallet = INITIAL_WALLET
    peak_wallet = INITIAL_WALLET
    max_drawdown = 0.0
    total_trades = 0
    wins = 0
    losses = 0
    gross_profit = 0.0
    gross_loss = 0.0
    exit_reasons = {}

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
    lev_base = params["LEVERAGE_BASE"]
    lev_max = params["LEVERAGE_MAX"]

    if be_mode == 0:
        be_trigger, be_offset = 999, 0
    elif be_mode == 1:
        be_trigger, be_offset = 0.015, 0.003
    else:
        be_trigger, be_offset = 0.005, 0.001

    sl_by_regime = [params["SL_RANGE"], params["SL_TREND"], params["SL_VOLATILE"]]
    tp_by_regime = [params["TP_RANGE"], params["TP_TREND"], params["TP_VOLATILE"]]

    # Monthly wallet tracking
    month_wallet_start = {}
    month_wallet_end = {}

    # Get date array from first pair to track months
    first_df = list(pair_data.values())[0]
    dates = pd.to_datetime(first_df["date"]).values

    # Process month by month for proper tracking
    current_month_start = INITIAL_WALLET

    for m_idx, (m_start, m_end) in enumerate(zip(month_starts, month_starts[1:] + [dates[-1]])):
        month_wallet_start[m_idx] = wallet

        # Simulate this month across all pairs
        all_open_trades = 0
        pair_states = {}  # pair_key -> list of open trades

        for pair_key, df in pair_data.items():
            n = len(df)
            if n < 100:
                continue

            pair_dates = pd.to_datetime(df["date"]).values
            # Find index range for this month
            month_mask = (pair_dates >= m_start) & (pair_dates < m_end)
            if not month_mask.any():
                continue

            idx_start = np.where(month_mask)[0][0]
            idx_end = np.where(month_mask)[0][-1] + 1
            # Ensure we start from at least index 100
            idx_start = max(idx_start, 100)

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

            adx_trend_thresh = params["ADX_TREND"]
            bb_width_thresh = params["BB_WIDTH_RANGE"]
            vol_spike_thresh = params["VOL_SPIKE"]

            is_trending = adx_arr > adx_trend_thresh
            is_volatile = (vol_ratio_arr > vol_spike_thresh) | (atr_pct_arr > atr_pct_ma50_arr * 1.5)
            regime_arr = np.zeros(n, dtype=np.int32)
            regime_arr[(~is_trending) & (bb_width_arr < bb_width_thresh)] = 0
            regime_arr[is_trending] = 1
            regime_arr[is_volatile] = 2

            btc_bull = None
            if btc_filter == 1:
                btc_bull = df["btc_bullish_1"].values
            elif btc_filter == 2:
                btc_bull = df["btc_bullish_2"].values

            pair_open = pair_states.get(pair_key, [])

            for i in range(idx_start, idx_end):
                high = high_arr[i]
                low = low_arr[i]
                close = close_arr[i]

                new_open = []
                for t in pair_open:
                    entry_idx, entry_price, lev, entry_w, partial_done, max_profit_seen, side = t
                    candles_held = i - entry_idx

                    if side == 1:
                        pnl_best = (high / entry_price - 1) * lev
                        pnl_worst = (low / entry_price - 1) * lev
                        pnl_close = (close / entry_price - 1) * lev
                    else:
                        pnl_best = (entry_price / low - 1) * lev
                        pnl_worst = (entry_price / high - 1) * lev
                        pnl_close = (entry_price / close - 1) * lev

                    current_max = max(max_profit_seen, pnl_best)

                    if candles_held < params["MIN_HOLD_CANDLES"]:
                        new_open.append((entry_idx, entry_price, lev, entry_w, partial_done, current_max, side))
                        continue

                    regime = regime_arr[i]
                    exit_reason = None
                    exit_pnl = pnl_close

                    base_sl = sl_by_regime[regime]
                    effective_sl = base_sl
                    if current_max > be_trigger:
                        effective_sl = max(base_sl, -be_offset)
                    if pnl_worst <= effective_sl:
                        exit_reason = "stoploss"
                        exit_pnl = effective_sl

                    tp = tp_by_regime[regime]
                    if exit_reason is None and pnl_best >= tp and not partial_done and partial_pct > 0:
                        stake = entry_w * STAKE_PCT * partial_pct
                        fee = stake * lev * TRADING_FEE * 2
                        profit = stake * tp - fee
                        wallet += profit
                        if profit > 0: gross_profit += profit
                        else: gross_loss += abs(profit)
                        new_open.append((entry_idx, entry_price, lev, entry_w, True, current_max, side))
                        continue

                    if exit_reason is None and partial_done and pnl_best >= tp * ext_mult:
                        exit_reason = "tp_extended"; exit_pnl = tp * ext_mult
                    if exit_reason is None and not partial_done and pnl_best >= tp:
                        exit_reason = "takeprofit"; exit_pnl = tp
                    if exit_reason is None and candles_held > params["MAX_HOLD_CANDLES"]:
                        exit_reason = "timeout"; exit_pnl = pnl_close
                    if exit_reason is None and candles_held > params["MIN_HOLD_CANDLES"] * 2:
                        if side == 1 and ml_pred_arr[i] < -0.01 and pnl_close < -0.003:
                            exit_reason = "ml_reversal"; exit_pnl = pnl_close
                        elif side == -1 and ml_pred_arr[i] > 0.01 and pnl_close < -0.003:
                            exit_reason = "ml_reversal"; exit_pnl = pnl_close

                    if exit_reason:
                        remaining = (1 - partial_pct) if partial_done else 1.0
                        stake = entry_w * STAKE_PCT * remaining
                        fee = stake * lev * TRADING_FEE * 2
                        profit = stake * exit_pnl - fee
                        wallet += profit
                        total_trades += 1
                        exit_reasons[exit_reason] = exit_reasons.get(exit_reason, 0) + 1
                        if profit > 0: wins += 1; gross_profit += profit
                        else: losses += 1; gross_loss += abs(profit)
                        if wallet > peak_wallet: peak_wallet = wallet
                        dd = (peak_wallet - wallet) / peak_wallet
                        if dd > max_drawdown: max_drawdown = dd
                        all_open_trades -= 1
                    else:
                        new_open.append((entry_idx, entry_price, lev, entry_w, partial_done, current_max, side))

                pair_open = new_open

                # ENTRIES
                if len(pair_open) >= max_per_pair or all_open_trades >= MAX_OPEN_TRADES or wallet < 100:
                    continue
                if do_predict_arr[i] != 1:
                    continue

                longs_open = sum(1 for t in pair_open if t[6] == 1)
                shorts_open = sum(1 for t in pair_open if t[6] == -1)

                if longs_open == 0 and all_open_trades < MAX_OPEN_TRADES:
                    btc_ok = btc_bull is None or btc_bull[i]
                    if btc_ok and long_score_arr[i] >= min_score and ml_pred_arr[i] > ml_min and vol_ratio_arr[i] > vol_filter:
                        lev = get_dynamic_leverage(ml_pred_arr[i], lev_base, lev_max)
                        pair_open.append((i, close, lev, wallet, False, 0.0, 1))
                        all_open_trades += 1

                if allow_shorts and shorts_open == 0 and all_open_trades < MAX_OPEN_TRADES and len(pair_open) < max_per_pair + 1:
                    btc_ok = btc_bull is None or (not btc_bull[i])
                    if btc_ok and short_score_arr[i] >= short_score_min and ml_pred_arr[i] < -ml_min and vol_ratio_arr[i] > vol_filter:
                        lev = get_dynamic_leverage(ml_pred_arr[i], lev_base, lev_max)
                        pair_open.append((i, close, lev, wallet, False, 0.0, -1))
                        all_open_trades += 1

            pair_states[pair_key] = pair_open

        month_wallet_end[m_idx] = wallet

    # Calculate monthly returns
    monthly_returns = []
    for m_idx in sorted(month_wallet_start.keys()):
        if m_idx in month_wallet_end:
            start_w = month_wallet_start[m_idx]
            end_w = month_wallet_end[m_idx]
            if start_w > 0:
                ret = ((end_w - start_w) / start_w) * 100
                monthly_returns.append(ret)

    profit_pct = ((wallet - INITIAL_WALLET) / INITIAL_WALLET) * 100

    return {
        "profit_pct": round(profit_pct, 2),
        "monthly_pct": round(profit_pct / max(len(monthly_returns), 1), 2),
        "monthly_returns": [round(r, 2) for r in monthly_returns],
        "min_monthly": round(min(monthly_returns) if monthly_returns else -999, 2),
        "max_monthly": round(max(monthly_returns) if monthly_returns else 0, 2),
        "total_trades": total_trades,
        "wins": wins,
        "losses": losses,
        "win_rate": round((wins / max(total_trades, 1)) * 100, 1),
        "max_drawdown": round(max_drawdown * 100, 2),
        "profit_factor": round(gross_profit / max(gross_loss, 0.01), 2),
        "final_wallet": round(wallet, 2),
        "exit_reasons": exit_reasons,
    }


def main():
    num_combos = int(sys.argv[1]) if len(sys.argv) > 1 else 500

    print(f"{'='*90}")
    print(f"  FAST EVALUATOR V7 - MONTHLY CONSISTENCY | {num_combos} combos")
    print(f"  TARGET: 10%+ EVERY SINGLE MONTH | LONG+SHORT | HIGH LEVERAGE")
    print(f"{'='*90}")
    print(f"Loading cache...")

    pair_data = load_cache()
    total_rows = sum(len(df) for df in pair_data.values())
    print(f"Loaded {len(pair_data)} pairs | {total_rows:,} rows")

    # Determine month boundaries from the data
    first_df = list(pair_data.values())[0]
    dates = pd.to_datetime(first_df["date"])
    months = dates.dt.to_period("M").unique()
    # Skip first partial month and last partial month
    full_months = sorted(months)[1:-1]  # Should give Aug-Jan = 6 months
    month_starts = [pd.Timestamp(m.start_time) for m in full_months]
    # Add end boundary
    month_starts_np = [np.datetime64(ms) for ms in month_starts]

    print(f"Months for tracking: {[str(m) for m in full_months]}")
    print(f"Month boundaries: {len(month_starts_np)} months")
    NUM_MONTHS_ACTUAL = len(full_months)

    # Phase 1: Fast screening with standard simulation
    print(f"\n--- Phase 1: Fast screening {num_combos} combos ---")
    start_time = time.time()

    fast_results = []
    for i in range(num_combos):
        seed = (i + 12000) * 557 + 131
        params = sample_params(seed)
        result = simulate_strategy(pair_data, params, month_starts_np)
        result["version"] = f"v7_{i+1}"
        result["params"] = params
        fast_results.append(result)

        monthly = result["monthly_pct"]
        if (i + 1) % 50 == 0 or monthly >= 15:
            marker = " ****" if monthly >= 20 else " ***" if monthly >= 15 else " **" if monthly >= 10 else ""
            print(f"  [{i+1:4d}/{num_combos}] v7_{i+1:4d} = {monthly:+7.1f}%/mo ({result['profit_pct']:+7.1f}% tot) | "
                  f"{result['total_trades']:5d}t WR:{result['win_rate']:5.1f}% DD:{result['max_drawdown']:5.1f}% "
                  f"PF:{result['profit_factor']:5.2f} L:{params['LEVERAGE_BASE']}-{params['LEVERAGE_MAX']}x{marker}")

    phase1_time = time.time() - start_time

    # Sort and take top candidates for monthly analysis
    fast_results.sort(key=lambda x: x["monthly_pct"], reverse=True)
    candidates = [r for r in fast_results if r["monthly_pct"] >= 5]
    if len(candidates) < 20:
        candidates = fast_results[:20]

    print(f"\n--- Phase 2: Monthly breakdown for {len(candidates)} candidates ({phase1_time:.0f}s for phase 1) ---")

    monthly_results = []
    for r in candidates:
        params = r["params"]
        mr = simulate_monthly(pair_data, params, month_starts_np)
        mr["version"] = r["version"]
        mr["params"] = params
        monthly_results.append(mr)

        min_m = mr["min_monthly"]
        monthly_str = " | ".join([f"{m:+.1f}%" for m in mr["monthly_returns"]])
        consistent = "ALL 10%+" if min_m >= 10 else "CONSISTENT" if min_m >= 5 else "mixed"
        print(f"  {mr['version']:>8}: [{monthly_str}] min={min_m:+.1f}% {consistent}")

    # Sort by min monthly (we want highest minimum)
    monthly_results.sort(key=lambda x: x["min_monthly"], reverse=True)

    print(f"\n{'='*90}")
    print(f"  TOP 20 BY MINIMUM MONTHLY RETURN")
    print(f"{'='*90}")
    print(f"{'Ver':>8} {'MinMo':>7} {'AvgMo':>7} {'Tot%':>8} {'Trades':>6} {'WR%':>6} {'DD%':>6} {'PF':>6}  Monthly Breakdown")
    print("-" * 110)

    for r in monthly_results[:20]:
        p = r["params"]
        monthly_str = " ".join([f"{m:+5.1f}" for m in r["monthly_returns"]])
        print(f"  {r['version']:>6} {r['min_monthly']:>+6.1f}% {r['monthly_pct']:>+6.1f}% {r['profit_pct']:>+7.1f}% "
              f"{r['total_trades']:>5} {r['win_rate']:>5.1f}% {r['max_drawdown']:>5.1f}% "
              f"{r['profit_factor']:>5.2f}  [{monthly_str}]")

    # How many meet the criteria?
    meet_criteria = [r for r in monthly_results if r["min_monthly"] >= 10]
    meet_5 = [r for r in monthly_results if r["min_monthly"] >= 5]

    print(f"\n--- CRITERIA CHECK ---")
    print(f"Min 10%/mo EVERY month: {len(meet_criteria)} strategies")
    print(f"Min 5%/mo EVERY month:  {len(meet_5)} strategies")

    # Save
    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(os.path.join(RESULTS_DIR, "fast_eval_v7_results.json"), "w") as f:
        json.dump(monthly_results, f, indent=2, default=str)

    if meet_criteria:
        winners = {r["version"]: {**r["params"], "_monthly_returns": r["monthly_returns"],
                                   "_min_monthly": r["min_monthly"]}
                   for r in meet_criteria}
    elif meet_5:
        winners = {r["version"]: {**r["params"], "_monthly_returns": r["monthly_returns"],
                                   "_min_monthly": r["min_monthly"]}
                   for r in meet_5}
    else:
        winners = {r["version"]: {**r["params"], "_monthly_returns": r["monthly_returns"],
                                   "_min_monthly": r["min_monthly"]}
                   for r in monthly_results[:10]}

    with open(os.path.join(RESULTS_DIR, "v7_winners_params.json"), "w") as f:
        json.dump(winners, f, indent=2, default=str)

    total_time = time.time() - start_time
    print(f"\nTotal time: {total_time:.0f}s | {len(winners)} winners saved")


if __name__ == "__main__":
    main()
