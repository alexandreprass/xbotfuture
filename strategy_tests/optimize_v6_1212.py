"""
Optimizer for v6_1212 (only profitable strategy in real FreqAI backtest).
Creates 15 targeted variants and runs real backtests sequentially.

v6_1212 baseline: +13.66% in 6 months, PF=1.02, WR=38.1%, 13865 trades
Target: 10%/month = +60% in 6 months

Strategy: vary TP/SL ratios, leverage, hold times, entry filters
"""
import os, sys, re, json, subprocess, time, gc
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRATEGIES_DIR = os.path.join(BASE_DIR, "user_data", "strategies")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
SOURCE_FILE = os.path.join(STRATEGIES_DIR, "HFTBrain_v6_1212.py")
CONFIG = os.path.join(BASE_DIR, "config_hft_cacher.json")
FREQTRADE = os.path.join(BASE_DIR, ".venv", "Scripts", "freqtrade.exe")
TIMERANGE = "20250801-20260201"

# v6_1212 BASE params (the only profitable strategy):
BASE = {
    "ENTRY_SCORE_MIN": 8,
    "ML_CONFIDENCE": 0.2,
    "VOL_FILTER": 0.8,
    "SHORT_SCORE_MIN": 5,
    "TP_TREND": 0.045,
    "TP_RANGE": 0.03,
    "TP_VOLATILE": 0.09,
    "SL_TREND": -0.04,
    "SL_RANGE": -0.02,
    "SL_VOLATILE": -0.04,
    "ADX_TREND": 21,
    "BB_WIDTH_RANGE": 0.035,
    "VOL_SPIKE": 1.6,
    "LEVERAGE_BASE": 16,
    "LEVERAGE_MAX": 17,
    "MAX_HOLD_CANDLES": 36,
    "MIN_HOLD_CANDLES": 7,
    "BREAKEVEN_MODE": 2,
    "PARTIAL_TP_PCT": 0.5,
    "EXTENDED_TP_MULT": 2.0,
    "BTC_FILTER": 2,
}

# 15 targeted variants - each changes specific aspects
VARIANTS = {
    # Group A: Let winners run longer (wider TP + longer hold)
    "A1": {**BASE, "TP_TREND": 0.06, "TP_RANGE": 0.04, "TP_VOLATILE": 0.12, "MAX_HOLD_CANDLES": 72},
    "A2": {**BASE, "TP_TREND": 0.08, "TP_RANGE": 0.05, "TP_VOLATILE": 0.15, "MAX_HOLD_CANDLES": 96},
    "A3": {**BASE, "TP_TREND": 0.06, "MAX_HOLD_CANDLES": 72, "EXTENDED_TP_MULT": 3.0, "PARTIAL_TP_PCT": 0.3},

    # Group B: Leverage variations
    "B1": {**BASE, "LEVERAGE_BASE": 10, "LEVERAGE_MAX": 12},
    "B2": {**BASE, "LEVERAGE_BASE": 12, "LEVERAGE_MAX": 14},
    "B3": {**BASE, "LEVERAGE_BASE": 18, "LEVERAGE_MAX": 20},

    # Group C: Entry quality
    "C1": {**BASE, "ENTRY_SCORE_MIN": 9, "SHORT_SCORE_MIN": 7, "ML_CONFIDENCE": 0.3},
    "C2": {**BASE, "ENTRY_SCORE_MIN": 7, "ML_CONFIDENCE": 0.1, "VOL_FILTER": 0.5},

    # Group D: Combined / structural changes
    "D1": {**BASE, "LEVERAGE_BASE": 18, "LEVERAGE_MAX": 20, "TP_TREND": 0.06,
           "MAX_HOLD_CANDLES": 72, "EXTENDED_TP_MULT": 3.0, "PARTIAL_TP_PCT": 0.3},
    "D2": {**BASE, "LEVERAGE_BASE": 12, "LEVERAGE_MAX": 14, "TP_TREND": 0.035,
           "SL_TREND": -0.025, "SL_RANGE": -0.015, "SL_VOLATILE": -0.03, "MAX_HOLD_CANDLES": 48},
    "D3": {**BASE, "BTC_FILTER": 0},
    "D4": {**BASE, "BREAKEVEN_MODE": 0},
    "D5": {**BASE, "BREAKEVEN_MODE": 1},
    "D6": {**BASE, "MIN_HOLD_CANDLES": 4, "MAX_HOLD_CANDLES": 48},
    "D7": {**BASE, "SL_TREND": -0.06, "SL_RANGE": -0.04, "SL_VOLATILE": -0.08,
           "MAX_HOLD_CANDLES": 72, "TP_TREND": 0.06, "TP_VOLATILE": 0.12},
}


def generate_variant(variant_id, params):
    """Generate strategy file from v6_1212 base with modified params."""
    with open(SOURCE_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    class_name = f"HFTBrain_v6_{variant_id}"
    content = content.replace("class HFTBrain_v6_1212(IStrategy):", f"class {class_name}(IStrategy):")

    # Map params to their regex patterns
    param_patterns = {
        "ENTRY_SCORE_MIN": (r"(ENTRY_SCORE_MIN\s*=\s*IntParameter\([^)]*default=)\d+", r"\g<1>{}"),
        "ML_CONFIDENCE": (r"(ML_CONFIDENCE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+", r"\g<1>{}"),
        "VOL_FILTER": (r"(VOL_FILTER\s*=\s*DecimalParameter\([^)]*default=)[\d.]+", r"\g<1>{}"),
        "SHORT_SCORE_MIN": (r"(SHORT_SCORE_MIN\s*=\s*IntParameter\([^)]*default=)\d+", r"\g<1>{}"),
        "TP_TREND": (r"(TP_TREND\s*=\s*DecimalParameter\([^)]*default=)[\d.]+", r"\g<1>{}"),
        "TP_RANGE": (r"(TP_RANGE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+", r"\g<1>{}"),
        "TP_VOLATILE": (r"(TP_VOLATILE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+", r"\g<1>{}"),
        "SL_TREND": (r"(SL_TREND\s*=\s*DecimalParameter\([^)]*default=)[\d.\-]+", r"\g<1>{}"),
        "SL_RANGE": (r"(SL_RANGE\s*=\s*DecimalParameter\([^)]*default=)[\d.\-]+", r"\g<1>{}"),
        "SL_VOLATILE": (r"(SL_VOLATILE\s*=\s*DecimalParameter\([^)]*default=)[\d.\-]+", r"\g<1>{}"),
        "ADX_TREND": (r"(ADX_TREND\s*=\s*IntParameter\([^)]*default=)\d+", r"\g<1>{}"),
        "BB_WIDTH_RANGE": (r"(BB_WIDTH_RANGE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+", r"\g<1>{}"),
        "VOL_SPIKE": (r"(VOL_SPIKE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+", r"\g<1>{}"),
        "LEVERAGE_BASE": (r"(LEVERAGE_BASE\s*=\s*IntParameter\([^)]*default=)\d+", r"\g<1>{}"),
        "LEVERAGE_MAX": (r"(LEVERAGE_MAX\s*=\s*IntParameter\([^)]*default=)\d+", r"\g<1>{}"),
        "MAX_HOLD_CANDLES": (r"(MAX_HOLD_CANDLES\s*=\s*IntParameter\([^)]*default=)\d+", r"\g<1>{}"),
        "MIN_HOLD_CANDLES": (r"(MIN_HOLD_CANDLES\s*=\s*IntParameter\([^)]*default=)\d+", r"\g<1>{}"),
        "BREAKEVEN_MODE": (r"(BREAKEVEN_MODE\s*=\s*IntParameter\([^)]*default=)\d+", r"\g<1>{}"),
        "PARTIAL_TP_PCT": (r"(PARTIAL_TP_PCT\s*=\s*DecimalParameter\([^)]*default=)[\d.]+", r"\g<1>{}"),
        "EXTENDED_TP_MULT": (r"(EXTENDED_TP_MULT\s*=\s*DecimalParameter\([^)]*default=)[\d.]+", r"\g<1>{}"),
        "BTC_FILTER": (r"(BTC_FILTER\s*=\s*IntParameter\([^)]*default=)\d+", r"\g<1>{}"),
    }

    for param_name, (pattern, repl_template) in param_patterns.items():
        if param_name in params:
            val = params[param_name]
            content = re.sub(pattern, repl_template.format(val), content)

    out_path = os.path.join(STRATEGIES_DIR, f"{class_name}.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)
    return class_name, out_path


def run_backtest(strategy_name):
    """Run a single FreqAI backtest and parse results."""
    log_file = os.path.join(RESULTS_DIR, f"backtest_{strategy_name}.log")

    cmd = [
        FREQTRADE, "backtesting",
        "--config", CONFIG,
        "--strategy", strategy_name,
        "--timerange", TIMERANGE,
        "--timeframe", "5m",
        "--freqaimodel", "LightGBMRegressor",
        "--export", "none",
        "--cache", "day",
    ]

    print(f"\n{'='*70}")
    print(f"  RUNNING: {strategy_name}")
    print(f"  Config: {os.path.basename(CONFIG)} | Range: {TIMERANGE}")
    print(f"  Started: {datetime.now().strftime('%H:%M:%S')}")
    print(f"{'='*70}")

    start = time.time()
    try:
        with open(log_file, "w") as lf:
            result = subprocess.run(
                cmd, stdout=lf, stderr=subprocess.STDOUT,
                timeout=5400, cwd=BASE_DIR  # 90 min timeout
            )
        elapsed = (time.time() - start) / 60

        # Parse result from log
        with open(log_file, "r") as f:
            log_content = f.read()

        parsed = parse_log(log_content, strategy_name)
        parsed["elapsed_min"] = round(elapsed, 1)
        parsed["exit_code"] = result.returncode

        if "error" in parsed:
            print(f"  ERROR: {parsed['error']}")
        else:
            pct = parsed.get("total_profit_pct", 0)
            pf = parsed.get("profit_factor", 0)
            wr = parsed.get("win_rate", 0)
            trades = parsed.get("total_trades", 0)
            monthly = pct / 6
            mark = "[OK]" if pct > 0 else "[--]"
            print(f"  {mark} Result: {pct:+.2f}% total ({monthly:+.2f}%/mo) | PF={pf:.2f} | WR={wr:.1f}% | {trades} trades | {elapsed:.0f}min")

        return parsed

    except subprocess.TimeoutExpired:
        elapsed = (time.time() - start) / 60
        print(f"  TIMEOUT after {elapsed:.0f}min")
        return {"error": "timeout", "elapsed_min": round(elapsed, 1)}
    except Exception as e:
        print(f"  EXCEPTION: {e}")
        return {"error": str(e)}
    finally:
        gc.collect()


def parse_log(log_content, strategy_name):
    """Parse freqtrade backtest log for key metrics."""
    result = {}

    if "MemoryError" in log_content or "Fatal exception" in log_content:
        return {"error": "memory_error"}

    # Find TOTAL line
    total_match = re.search(
        r'\|\s+TOTAL\s+\|\s+(\d+)\s+\|\s+([\d.\-]+)\s+\|\s+([\d.\-]+)\s+\|\s+([\d.\-]+)\s+\|',
        log_content
    )
    if total_match:
        result["total_trades"] = int(total_match.group(1))
        result["avg_profit_pct"] = float(total_match.group(2))
        result["total_profit_usdt"] = float(total_match.group(3))
        result["total_profit_pct"] = float(total_match.group(4))

    # Win rate from TOTAL line
    wr_match = re.search(r'TOTAL\s+\|[^|]+\|[^|]+\|[^|]+\|[^|]+\|[^|]+\|\s+(\d+)\s+(\d+)\s+(\d+)\s+([\d.]+)', log_content)
    if wr_match:
        result["wins"] = int(wr_match.group(1))
        result["draws"] = int(wr_match.group(2))
        result["losses"] = int(wr_match.group(3))
        result["win_rate"] = float(wr_match.group(4))

    # Final balance
    fb_match = re.search(r'Final balance\s+\|\s+([\d.]+)', log_content)
    if fb_match:
        result["final_balance"] = float(fb_match.group(1))

    # Profit factor
    pf_match = re.search(r'Profit factor\s+\|\s+([\d.]+)', log_content)
    if pf_match:
        result["profit_factor"] = float(pf_match.group(1))

    # Sharpe
    sh_match = re.search(r'Sharpe\s+\|\s+([\d.\-]+)', log_content)
    if sh_match:
        result["sharpe"] = float(sh_match.group(1))

    # Max drawdown
    dd_match = re.search(r'Max.*[Dd]rawdown.*\|\s+([\d.]+)%', log_content)
    if dd_match:
        result["max_drawdown_pct"] = float(dd_match.group(1))

    # Long/Short breakdown
    ls_match = re.search(r'Long / Short trades\s+\|\s+(\d+)\s+/\s+(\d+)', log_content)
    if ls_match:
        result["long_trades"] = int(ls_match.group(1))
        result["short_trades"] = int(ls_match.group(2))

    ls_pct = re.search(r'Long / Short profit %\s+\|\s+([\d.\-]+)%\s+/\s+([\d.\-]+)%', log_content)
    if ls_pct:
        result["long_profit_pct"] = float(ls_pct.group(1))
        result["short_profit_pct"] = float(ls_pct.group(2))

    if not result:
        return {"error": "no_results_parsed"}

    return result


def main():
    os.makedirs(RESULTS_DIR, exist_ok=True)

    # Check which variants already have results
    results_file = os.path.join(RESULTS_DIR, "v6_1212_optimization.json")
    if os.path.exists(results_file):
        with open(results_file, "r") as f:
            all_results = json.load(f)
    else:
        all_results = {}

    # Also include v6_1212 baseline
    if "v6_1212_BASE" not in all_results:
        all_results["v6_1212_BASE"] = {
            "total_profit_pct": 13.66,
            "profit_factor": 1.02,
            "win_rate": 38.1,
            "total_trades": 13865,
            "final_balance": 11366.03,
            "elapsed_min": 0,
            "params": BASE,
            "note": "baseline (already tested)"
        }

    print(f"\n{'#'*70}")
    print(f"  v6_1212 OPTIMIZER - 15 VARIANTS")
    print(f"  Baseline: +13.66% (2.28%/mo) | Target: +60% (10%/mo)")
    print(f"  Config: {os.path.basename(CONFIG)}")
    print(f"  Timerange: {TIMERANGE}")
    print(f"{'#'*70}")

    # Generate and test each variant
    for vid, params in VARIANTS.items():
        key = f"v6_{vid}"
        if key in all_results and "error" not in all_results[key]:
            print(f"\n  SKIP {key} (already tested: {all_results[key].get('total_profit_pct', '?')}%)")
            continue

        # Generate strategy file
        strategy_name, path = generate_variant(vid, params)
        print(f"  Generated: {strategy_name} -> {os.path.basename(path)}")

        # What changed from base?
        changes = {k: v for k, v in params.items() if v != BASE.get(k)}
        print(f"  Changes: {json.dumps(changes)}")

        # Run backtest
        result = run_backtest(strategy_name)
        result["params"] = params
        result["changes"] = changes
        all_results[key] = result

        # Save after each run
        with open(results_file, "w") as f:
            json.dump(all_results, f, indent=2, default=str)

    # Final ranking
    print(f"\n\n{'='*80}")
    print(f"  FINAL RANKING - v6_1212 OPTIMIZATION")
    print(f"{'='*80}")
    print(f"{'Variant':<20} {'Profit%':>8} {'Monthly':>8} {'PF':>6} {'WR%':>6} {'Trades':>7} {'Time':>6}")
    print("-" * 80)

    ranked = sorted(
        [(k, v) for k, v in all_results.items() if "total_profit_pct" in v],
        key=lambda x: x[1]["total_profit_pct"],
        reverse=True
    )

    for name, r in ranked:
        pct = r["total_profit_pct"]
        monthly = pct / 6
        pf = r.get("profit_factor", 0)
        wr = r.get("win_rate", 0)
        trades = r.get("total_trades", 0)
        t = r.get("elapsed_min", 0)
        mark = "[OK]" if pct > 0 else "[--]"
        print(f"  {mark} {name:<17} {pct:>+7.2f}% {monthly:>+7.2f}% {pf:>5.2f} {wr:>5.1f}% {trades:>6} {t:>5.1f}m")

    print(f"\n  Winners saved to: {results_file}")


if __name__ == "__main__":
    main()
