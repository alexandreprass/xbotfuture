"""
Round 3 Optimizer - Combining best discoveries from Round 1 & 2

KEY FINDINGS:
- H2 best overall: +29.59%, PF=1.20, Sharpe=18.39 (tight SL -2.5%/-1.2%/-2.5%)
- E2 best leverage: +28.57%, PF=1.15, WR=41.4% (leverage 20/22x)
- ALL variants lose money on LONG trades (-4.75% to -10.55%)
- SHORT trades carry all profit (+28% to +38% across variants)
- Tight SL > High leverage > Wider TP for improving results

ROUND 3 STRATEGY:
- Combine H2's tight SL + E2's leverage
- Test even tighter SLs
- Test SHORT-ONLY (disable losing longs)
- Test SL + leverage + TP combinations
- Test SHORT_SCORE_MIN variations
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

# H2 BASE (Round 2 winner: +29.59%, PF=1.20, Sharpe=18.39)
H2 = {
    "ENTRY_SCORE_MIN": 9,
    "ML_CONFIDENCE": 0.3,
    "VOL_FILTER": 0.8,
    "SHORT_SCORE_MIN": 7,
    "TP_TREND": 0.045,
    "TP_RANGE": 0.03,
    "TP_VOLATILE": 0.09,
    "SL_TREND": -0.025,
    "SL_RANGE": -0.012,
    "SL_VOLATILE": -0.025,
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

# Round 3: 20 variants
VARIANTS = {
    # --- Group K: H2 + leverage (the compound play) ---
    "K1": {**H2, "LEVERAGE_BASE": 18, "LEVERAGE_MAX": 20},
    "K2": {**H2, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22},
    "K3": {**H2, "LEVERAGE_BASE": 22, "LEVERAGE_MAX": 25},

    # --- Group L: H2 + even tighter SL (push PF higher) ---
    "L1": {**H2, "SL_TREND": -0.02, "SL_RANGE": -0.01, "SL_VOLATILE": -0.02},
    "L2": {**H2, "SL_TREND": -0.018, "SL_RANGE": -0.008, "SL_VOLATILE": -0.018},
    "L3": {**H2, "SL_TREND": -0.02, "SL_RANGE": -0.01, "SL_VOLATILE": -0.02,
            "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22},

    # --- Group M: SHORT-ONLY (disable losing longs via ENTRY_SCORE_MIN=99) ---
    # We'll modify the strategy to skip longs by setting a special flag
    "M1": {**H2, "LONG_ENABLED": False},
    "M2": {**H2, "LONG_ENABLED": False, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22},
    "M3": {**H2, "LONG_ENABLED": False, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
            "SL_TREND": -0.02, "SL_RANGE": -0.01, "SL_VOLATILE": -0.02},

    # --- Group N: H2 + leverage + wider TP (triple compound) ---
    "N1": {**H2, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
            "TP_TREND": 0.06, "TP_RANGE": 0.04, "TP_VOLATILE": 0.12},
    "N2": {**H2, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
            "TP_TREND": 0.055, "TP_RANGE": 0.035, "TP_VOLATILE": 0.10},
    "N3": {**H2, "LEVERAGE_BASE": 18, "LEVERAGE_MAX": 20,
            "TP_TREND": 0.06, "TP_RANGE": 0.04, "TP_VOLATILE": 0.12},

    # --- Group O: Best combos + SHORT_SCORE tweaks ---
    "O1": {**H2, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22, "SHORT_SCORE_MIN": 8},
    "O2": {**H2, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22, "SHORT_SCORE_MIN": 6},
    "O3": {**H2, "SHORT_SCORE_MIN": 6,
            "SL_TREND": -0.02, "SL_RANGE": -0.01, "SL_VOLATILE": -0.02},

    # --- Group P: H2 + breakeven/partial TP tuning ---
    "P1": {**H2, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
            "BREAKEVEN_MODE": 1},
    "P2": {**H2, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
            "PARTIAL_TP_PCT": 0.7, "EXTENDED_TP_MULT": 1.5},
    "P3": {**H2, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
            "BREAKEVEN_MODE": 1, "PARTIAL_TP_PCT": 0.4, "EXTENDED_TP_MULT": 2.5},

    # --- Group Q: SHORT-ONLY + leverage + wider TP (the ultimate combo) ---
    "Q1": {**H2, "LONG_ENABLED": False, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
            "TP_TREND": 0.06, "TP_VOLATILE": 0.12},
    "Q2": {**H2, "LONG_ENABLED": False, "LEVERAGE_BASE": 22, "LEVERAGE_MAX": 25,
            "SL_TREND": -0.02, "SL_RANGE": -0.01, "SL_VOLATILE": -0.02},
}


def generate_variant(variant_id, params):
    """Generate strategy file from v6_1212 base with modified params."""
    with open(SOURCE_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    class_name = f"HFTBrain_v6_{variant_id}"
    content = content.replace("class HFTBrain_v6_1212(IStrategy):", f"class {class_name}(IStrategy):")

    # Handle SHORT-ONLY mode: disable long entries
    if params.get("LONG_ENABLED") is False:
        # Add False condition to long_mask so it never triggers
        content = content.replace(
            '(dataframe["long_score"] >= min_score) &',
            '(False) &  # LONG DISABLED\n            (dataframe["long_score"] >= min_score) &'
        )

    param_patterns = {
        "ENTRY_SCORE_MIN": r"(ENTRY_SCORE_MIN\s*=\s*IntParameter\([^)]*default=)\d+",
        "ML_CONFIDENCE": r"(ML_CONFIDENCE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "VOL_FILTER": r"(VOL_FILTER\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "SHORT_SCORE_MIN": r"(SHORT_SCORE_MIN\s*=\s*IntParameter\([^)]*default=)\d+",
        "TP_TREND": r"(TP_TREND\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "TP_RANGE": r"(TP_RANGE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "TP_VOLATILE": r"(TP_VOLATILE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "SL_TREND": r"(SL_TREND\s*=\s*DecimalParameter\([^)]*default=)[\d.\-]+",
        "SL_RANGE": r"(SL_RANGE\s*=\s*DecimalParameter\([^)]*default=)[\d.\-]+",
        "SL_VOLATILE": r"(SL_VOLATILE\s*=\s*DecimalParameter\([^)]*default=)[\d.\-]+",
        "ADX_TREND": r"(ADX_TREND\s*=\s*IntParameter\([^)]*default=)\d+",
        "BB_WIDTH_RANGE": r"(BB_WIDTH_RANGE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "VOL_SPIKE": r"(VOL_SPIKE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "LEVERAGE_BASE": r"(LEVERAGE_BASE\s*=\s*IntParameter\([^)]*default=)\d+",
        "LEVERAGE_MAX": r"(LEVERAGE_MAX\s*=\s*IntParameter\([^)]*default=)\d+",
        "MAX_HOLD_CANDLES": r"(MAX_HOLD_CANDLES\s*=\s*IntParameter\([^)]*default=)\d+",
        "MIN_HOLD_CANDLES": r"(MIN_HOLD_CANDLES\s*=\s*IntParameter\([^)]*default=)\d+",
        "BREAKEVEN_MODE": r"(BREAKEVEN_MODE\s*=\s*IntParameter\([^)]*default=)\d+",
        "PARTIAL_TP_PCT": r"(PARTIAL_TP_PCT\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "EXTENDED_TP_MULT": r"(EXTENDED_TP_MULT\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "BTC_FILTER": r"(BTC_FILTER\s*=\s*IntParameter\([^)]*default=)\d+",
    }

    for param_name, pattern in param_patterns.items():
        if param_name in params:
            val = params[param_name]
            content = re.sub(pattern, rf"\g<1>{val}", content)

    out_path = os.path.join(STRATEGIES_DIR, f"{class_name}.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)
    return class_name, out_path


def run_backtest(strategy_name):
    """Run a single FreqAI backtest."""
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
    print(f"  Started: {datetime.now().strftime('%H:%M:%S')}")
    print(f"{'='*70}")

    start = time.time()
    try:
        with open(log_file, "w") as lf:
            result = subprocess.run(
                cmd, stdout=lf, stderr=subprocess.STDOUT,
                timeout=5400, cwd=BASE_DIR
            )
        elapsed = (time.time() - start) / 60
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
            lp = parsed.get("long_profit_pct", 0)
            sp = parsed.get("short_profit_pct", 0)
            mark = "[OK]" if pct > 0 else "[--]"
            print(f"  {mark} Result: {pct:+.2f}% ({monthly:+.2f}%/mo) | PF={pf:.2f} | WR={wr:.1f}% | {trades} trades")
            print(f"       Long: {lp:+.2f}% | Short: {sp:+.2f}% | {elapsed:.0f}min")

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
    """Parse freqtrade backtest log."""
    result = {}
    if "MemoryError" in log_content or "Fatal exception" in log_content:
        return {"error": "memory_error"}

    total_match = re.search(
        r'\|\s+TOTAL\s+\|\s+(\d+)\s+\|\s+([\d.\-]+)\s+\|\s+([\d.\-]+)\s+\|\s+([\d.\-]+)\s+\|',
        log_content
    )
    if total_match:
        result["total_trades"] = int(total_match.group(1))
        result["avg_profit_pct"] = float(total_match.group(2))
        result["total_profit_usdt"] = float(total_match.group(3))
        result["total_profit_pct"] = float(total_match.group(4))

    wr_match = re.search(r'TOTAL\s+\|[^|]+\|[^|]+\|[^|]+\|[^|]+\|[^|]+\|\s+(\d+)\s+(\d+)\s+(\d+)\s+([\d.]+)', log_content)
    if wr_match:
        result["wins"] = int(wr_match.group(1))
        result["draws"] = int(wr_match.group(2))
        result["losses"] = int(wr_match.group(3))
        result["win_rate"] = float(wr_match.group(4))

    fb_match = re.search(r'Final balance\s+\|\s+([\d.]+)', log_content)
    if fb_match:
        result["final_balance"] = float(fb_match.group(1))

    pf_match = re.search(r'Profit factor\s+\|\s+([\d.]+)', log_content)
    if pf_match:
        result["profit_factor"] = float(pf_match.group(1))

    sh_match = re.search(r'Sharpe\s+\|\s+([\d.\-]+)', log_content)
    if sh_match:
        result["sharpe"] = float(sh_match.group(1))

    dd_match = re.search(r'Max.*?drawdown.*?\|\s+([\d.]+)', log_content)
    if dd_match:
        result["max_drawdown"] = float(dd_match.group(1))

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

    results_file = os.path.join(RESULTS_DIR, "round3_optimization.json")
    if os.path.exists(results_file):
        with open(results_file, "r") as f:
            all_results = json.load(f)
    else:
        all_results = {}

    # Add baselines
    if "H2_BASE" not in all_results:
        all_results["H2_BASE"] = {
            "total_profit_pct": 29.59, "profit_factor": 1.20, "win_rate": 39.7,
            "total_trades": 3306, "final_balance": 12958.97, "sharpe": 18.39,
            "long_profit_pct": -4.75, "short_profit_pct": 34.34,
            "elapsed_min": 0, "note": "Round 2 winner"
        }
    if "E2_REF" not in all_results:
        all_results["E2_REF"] = {
            "total_profit_pct": 28.57, "profit_factor": 1.15, "win_rate": 41.4,
            "total_trades": 3331, "final_balance": 12857.39, "sharpe": 14.43,
            "long_profit_pct": -10.31, "short_profit_pct": 38.89,
            "elapsed_min": 0, "note": "Round 2 leverage king"
        }

    print(f"\n{'#'*70}")
    print(f"  ROUND 3 OPTIMIZER - 20 VARIANTS based on H2 + E2")
    print(f"  H2 baseline: +29.59% (4.93%/mo) PF=1.20 Sharpe=18.39")
    print(f"  Target: Beat +29.59% or improve PF/Sharpe")
    print(f"  KEY: Long trades lose money -> testing SHORT-ONLY")
    print(f"  Config: {os.path.basename(CONFIG)}")
    print(f"  Timerange: {TIMERANGE}")
    print(f"{'#'*70}")

    for vid, params in VARIANTS.items():
        key = f"v6_{vid}"
        if key in all_results and "error" not in all_results[key]:
            print(f"\n  SKIP {key} (already tested: {all_results[key].get('total_profit_pct', '?')}%)")
            continue

        strategy_name, path = generate_variant(vid, params)
        changes = {k: v for k, v in params.items() if v != H2.get(k)}
        print(f"  Generated: {strategy_name} | Changes: {json.dumps(changes, default=str)}")

        result = run_backtest(strategy_name)
        result["params"] = {k: v for k, v in params.items() if k != "LONG_ENABLED"}
        result["changes"] = changes
        if params.get("LONG_ENABLED") is False:
            result["short_only"] = True
        all_results[key] = result

        with open(results_file, "w") as f:
            json.dump(all_results, f, indent=2, default=str)

    # Final ranking
    print(f"\n\n{'='*100}")
    print(f"  ROUND 3 FINAL RANKING")
    print(f"{'='*100}")
    print(f"{'Variant':<15} {'Profit%':>8} {'Monthly':>8} {'PF':>6} {'WR%':>6} {'Sharpe':>7} {'Trades':>7} {'L%':>7} {'S%':>7} {'Key Change'}")
    print("-" * 120)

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
        sharpe = r.get("sharpe", 0)
        trades = r.get("total_trades", 0)
        lp = r.get("long_profit_pct", 0)
        sp = r.get("short_profit_pct", 0)
        so = " [SHORT-ONLY]" if r.get("short_only") else ""
        changes = r.get("changes", r.get("note", ""))
        mark = "[OK]" if pct > 0 else "[--]"
        changes_str = str(changes)[:35] if isinstance(changes, dict) else str(changes)[:35]
        print(f"  {mark} {name:<12} {pct:>+7.2f}% {monthly:>+7.2f}% {pf:>5.2f} {wr:>5.1f}% {sharpe:>6.1f} {trades:>6} {lp:>+6.1f}% {sp:>+6.1f}%  {changes_str}{so}")

    print(f"\n  Results saved to: {results_file}")


if __name__ == "__main__":
    main()
