"""
Monthly Validator - Tests V6 winners for monthly consistency.
Uses V6's exact load_cache() and V6-compatible simulation.
"""

import os, sys, pickle, json, time
import numpy as np
import pandas as pd
import talib.abstract as ta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(BASE_DIR, "user_data", "strategies", "prediction_cache")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

INITIAL_WALLET = 10000.0
STAKE_PCT = 0.01
MAX_OPEN_TRADES = 20
TRADING_FEE = 0.0004


def load_cache():
    """Exact copy of V6 load_cache."""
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
    """V6 leverage calculation."""
    ml_abs = abs(ml_pred) * 100
    base = params["LEVERAGE_BASE"]
    mx = params["LEVERAGE_MAX"]
    if ml_abs < 0.3:
        return base
    ratio = min((ml_abs - 0.3) / 1.5, 1.0)
    return int(base + ratio * (mx - base))


def simulate_monthly(pair_data, params, month_starts):
    """Simulate strategy month by month. V6-compatible logic."""
    wallet = INITIAL_WALLET
    peak_wallet = wallet
    max_drawdown = 0
    total_trades = 0
    wins = 0
    losses = 0
    gross_profit = 0
    gross_loss = 0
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

    if be_mode == 0:
        be_trigger, be_offset = 999, 0
    elif be_mode == 1:
        be_trigger, be_offset = 0.015, 0.003
    else:
        be_trigger, be_offset = 0.005, 0.001

    sl_by_regime = [params["SL_RANGE"], params["SL_TREND"], params["SL_VOLATILE"]]
    tp_by_regime = [params["TP_RANGE"], params["TP_TREND"], params["TP_VOLATILE"]]

    month_wallet_start = {}
    month_wallet_end = {}

    first_df = list(pair_data.values())[0]
    dates = pd.to_datetime(first_df["date"]).values

    # Carry pair_states across months (fix for month boundary bug)
    pair_states = {}
    all_open_trades = 0

    for m_idx, (m_start, m_end) in enumerate(zip(month_starts, month_starts[1:] + [dates[-1]])):
        month_wallet_start[m_idx] = wallet

        for pair_key, df in pair_data.items():
            n = len(df)
            if n < 100:
                continue

            pair_dates = pd.to_datetime(df["date"]).values
            month_mask = (pair_dates >= m_start) & (pair_dates < m_end)
            if not month_mask.any():
                continue

            idx_start = np.where(month_mask)[0][0]
            idx_end = np.where(month_mask)[0][-1] + 1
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

            is_trending = adx_arr > params["ADX_TREND"]
            is_volatile = (vol_ratio_arr > params["VOL_SPIKE"]) | (atr_pct_arr > atr_pct_ma50_arr * 1.5)
            regime_arr = np.zeros(n, dtype=np.int32)
            regime_arr[(~is_trending) & (bb_width_arr < params["BB_WIDTH_RANGE"])] = 0
            regime_arr[is_trending] = 1
            regime_arr[is_volatile] = 2

            btc_bull = None
            btc_bear = None
            if btc_filter == 1:
                btc_bull = df["btc_bullish_1"].values
                btc_bear = df["btc_bearish_1"].values
            elif btc_filter == 2:
                btc_bull = df["btc_bullish_2"].values
                btc_bear = df["btc_bearish_2"].values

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

                # LONG entry
                if longs_open == 0 and all_open_trades < MAX_OPEN_TRADES:
                    btc_ok = btc_bull is None or btc_bull[i]
                    if btc_ok and long_score_arr[i] >= min_score and ml_pred_arr[i] > ml_min and vol_ratio_arr[i] > vol_filter:
                        lev = get_dynamic_leverage(ml_pred_arr[i], params)
                        pair_open.append((i, close, lev, wallet, False, 0.0, 1))
                        all_open_trades += 1

                # SHORT entry
                if allow_shorts and shorts_open == 0 and all_open_trades < MAX_OPEN_TRADES and len(pair_open) < max_per_pair + 1:
                    btc_ok = btc_bear is None or btc_bear[i]
                    if btc_ok and short_score_arr[i] >= short_score_min and ml_pred_arr[i] < -ml_min and vol_ratio_arr[i] > vol_filter:
                        lev = get_dynamic_leverage(ml_pred_arr[i], params)
                        pair_open.append((i, close, lev, wallet, False, 0.0, -1))
                        all_open_trades += 1

            pair_states[pair_key] = pair_open

        month_wallet_end[m_idx] = wallet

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
        "monthly_returns": [round(r, 2) for r in monthly_returns],
        "min_monthly": round(min(monthly_returns) if monthly_returns else -999, 2),
        "max_monthly": round(max(monthly_returns) if monthly_returns else 0, 2),
        "avg_monthly": round(np.mean(monthly_returns) if monthly_returns else 0, 2),
        "total_trades": total_trades,
        "win_rate": round((wins / max(total_trades, 1)) * 100, 1),
        "max_drawdown": round(max_drawdown * 100, 2),
        "profit_factor": round(gross_profit / max(gross_loss, 0.01), 2),
    }


def main():
    winners_file = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RESULTS_DIR, "v6_winners_params.json")

    print(f"{'='*110}")
    print(f"  MONTHLY CONSISTENCY VALIDATOR | {os.path.basename(winners_file)}")
    print(f"  Target: 10%+ EVERY single month (Aug 2025 - Jan 2026)")
    print(f"{'='*110}")

    with open(winners_file, "r") as f:
        winners = json.load(f)

    print(f"Loading cache...")
    pair_data = load_cache()
    total_rows = sum(len(df) for df in pair_data.values())
    print(f"Loaded {len(pair_data)} pairs | {total_rows:,} rows")

    # Determine month boundaries
    first_df = list(pair_data.values())[0]
    dates = pd.to_datetime(first_df["date"])
    months = dates.dt.to_period("M").unique()
    full_months = sorted(months)[1:-1]
    month_starts_np = [np.datetime64(pd.Timestamp(m.start_time)) for m in full_months]

    month_names = [str(m) for m in full_months]
    print(f"Months: {month_names}")
    header = "  ".join([f"{m[-5:]:>7}" for m in month_names])
    print(f"\n--- Validating {len(winners)} strategies ---")
    print(f"{'Version':>10}  {'Tot%':>8}  {'MinMo':>7}  {'Trades':>6}  {'PF':>6}  {header}  Status")
    print("-" * 120)

    results = []
    for version, params in winners.items():
        r = simulate_monthly(pair_data, params, month_starts_np)
        r["version"] = version
        r["params"] = params
        results.append(r)

        monthly_str = "  ".join([f"{m:>+6.1f}%" for m in r["monthly_returns"]])
        if r["min_monthly"] >= 10:
            tag = "ALL 10%+"
        elif r["min_monthly"] >= 5:
            tag = "ALL 5%+"
        elif r["min_monthly"] >= 0:
            tag = "all positive"
        else:
            tag = f"LOSS {r['min_monthly']:+.1f}%"

        print(f"  {version:>8}  {r['profit_pct']:>+7.1f}%  {r['min_monthly']:>+6.1f}%  "
              f"{r['total_trades']:>5}  {r['profit_factor']:>5.2f}  {monthly_str}  {tag}")

    results.sort(key=lambda x: x["min_monthly"], reverse=True)

    meet_10 = [r for r in results if r["min_monthly"] >= 10]
    meet_5 = [r for r in results if r["min_monthly"] >= 5]
    meet_0 = [r for r in results if r["min_monthly"] >= 0]

    print(f"\n{'='*110}")
    print(f"  RESULTS SUMMARY")
    print(f"{'='*110}")
    print(f"  Min 10%/mo EVERY month: {len(meet_10)} / {len(results)}")
    print(f"  Min  5%/mo EVERY month: {len(meet_5)} / {len(results)}")
    print(f"  All months positive:     {len(meet_0)} / {len(results)}")

    if meet_10:
        print(f"\n  === STRATEGIES WITH 10%+/MO EVERY MONTH ===")
        for r in sorted(meet_10, key=lambda x: x["profit_pct"], reverse=True):
            monthly_str = " | ".join([f"{m:+.1f}%" for m in r["monthly_returns"]])
            print(f"    {r['version']:>8}: tot={r['profit_pct']:+.1f}% min={r['min_monthly']:+.1f}% PF={r['profit_factor']:.2f} [{monthly_str}]")

    if meet_5 and not meet_10:
        print(f"\n  === BEST WITH 5%+/MO EVERY MONTH ===")
        for r in sorted(meet_5, key=lambda x: x["min_monthly"], reverse=True)[:10]:
            monthly_str = " | ".join([f"{m:+.1f}%" for m in r["monthly_returns"]])
            print(f"    {r['version']:>8}: tot={r['profit_pct']:+.1f}% min={r['min_monthly']:+.1f}% PF={r['profit_factor']:.2f} [{monthly_str}]")

    out_file = os.path.join(RESULTS_DIR, "monthly_validation.json")
    with open(out_file, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nSaved to {out_file}")


if __name__ == "__main__":
    main()
