"""
Round 2 Optimizer - Based on C1 winner (+24.69%, PF=1.16, 3305 trades)

C1 key insight: STRICT entries (score=9, ML=0.3, short=7) with HIGH leverage (16-17x)
gave best PF (1.16) and best total return.

Round 2 strategy: Combine C1's strict entries with:
- Different leverage levels (push returns higher)
- Wider TPs (let winners run more with strict entries)
- Different SL/TP ratios
- Hold time variations
- Partial TP tuning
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

# C1 BASE (winner from round 1)
C1 = {
    "ENTRY_SCORE_MIN": 9,
    "ML_CONFIDENCE": 0.3,
    "VOL_FILTER": 0.8,
    "SHORT_SCORE_MIN": 7,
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

# Round 2: 20 variants based on C1
VARIANTS = {
    # --- Group E: C1 + higher leverage (B3 was 2nd best) ---
    "E1": {**C1, "LEVERAGE_BASE": 18, "LEVERAGE_MAX": 20},
    "E2": {**C1, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22},
    "E3": {**C1, "LEVERAGE_BASE": 18, "LEVERAGE_MAX": 25},

    # --- Group F: C1 + wider TPs (let winners run more) ---
    "F1": {**C1, "TP_TREND": 0.06, "TP_RANGE": 0.04, "TP_VOLATILE": 0.12},
    "F2": {**C1, "TP_TREND": 0.08, "TP_RANGE": 0.05, "TP_VOLATILE": 0.15},
    "F3": {**C1, "TP_TREND": 0.06, "TP_VOLATILE": 0.12, "MAX_HOLD_CANDLES": 72},

    # --- Group G: C1 + leverage + wider TPs (compound best traits) ---
    "G1": {**C1, "LEVERAGE_BASE": 18, "LEVERAGE_MAX": 20,
            "TP_TREND": 0.06, "TP_RANGE": 0.04, "TP_VOLATILE": 0.12},
    "G2": {**C1, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
            "TP_TREND": 0.06, "TP_RANGE": 0.04, "TP_VOLATILE": 0.12,
            "MAX_HOLD_CANDLES": 72},
    "G3": {**C1, "LEVERAGE_BASE": 18, "LEVERAGE_MAX": 22,
            "TP_TREND": 0.08, "TP_VOLATILE": 0.15,
            "MAX_HOLD_CANDLES": 96, "EXTENDED_TP_MULT": 3.0, "PARTIAL_TP_PCT": 0.3},

    # --- Group H: C1 + tighter SL (improve PF further) ---
    "H1": {**C1, "SL_TREND": -0.03, "SL_RANGE": -0.015, "SL_VOLATILE": -0.03},
    "H2": {**C1, "SL_TREND": -0.025, "SL_RANGE": -0.012, "SL_VOLATILE": -0.025},
    "H3": {**C1, "SL_TREND": -0.03, "SL_RANGE": -0.015, "SL_VOLATILE": -0.03,
            "LEVERAGE_BASE": 18, "LEVERAGE_MAX": 20},

    # --- Group I: C1 + extended TP tuning ---
    "I1": {**C1, "EXTENDED_TP_MULT": 2.5, "PARTIAL_TP_PCT": 0.4},
    "I2": {**C1, "EXTENDED_TP_MULT": 3.0, "PARTIAL_TP_PCT": 0.3},
    "I3": {**C1, "EXTENDED_TP_MULT": 3.5, "PARTIAL_TP_PCT": 0.3,
            "LEVERAGE_BASE": 18, "LEVERAGE_MAX": 20},

    # --- Group J: C1 + hold time / entry tweaks ---
    "J1": {**C1, "MAX_HOLD_CANDLES": 72, "MIN_HOLD_CANDLES": 5},
    "J2": {**C1, "MAX_HOLD_CANDLES": 96, "MIN_HOLD_CANDLES": 4},
    "J3": {**C1, "ML_CONFIDENCE": 0.4, "SHORT_SCORE_MIN": 8},
    "J4": {**C1, "ML_CONFIDENCE": 0.5, "ENTRY_SCORE_MIN": 9, "SHORT_SCORE_MIN": 8,
            "LEVERAGE_BASE": 18, "LEVERAGE_MAX": 20,
            "TP_TREND": 0.06, "TP_VOLATILE": 0.12},
}


def generate_variant(variant_id, params):
    """Generate strategy file from v6_1212 base with modified params."""
    with open(SOURCE_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    class_name = f"HFTBrain_v6_{variant_id}"
    content = content.replace("class HFTBrain_v6_1212(IStrategy):", f"class {class_name}(IStrategy):")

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

    results_file = os.path.join(RESULTS_DIR, "round2_optimization.json")
    if os.path.exists(results_file):
        with open(results_file, "r") as f:
            all_results = json.load(f)
    else:
        all_results = {}

    # Add C1 baseline
    if "C1_BASE" not in all_results:
        all_results["C1_BASE"] = {
            "total_profit_pct": 24.69, "profit_factor": 1.16, "win_rate": 39.8,
            "total_trades": 3305, "final_balance": 12469.0,
            "elapsed_min": 0, "note": "Round 1 winner"
        }

    print(f"\n{'#'*70}")
    print(f"  ROUND 2 OPTIMIZER - 20 VARIANTS based on C1")
    print(f"  C1 baseline: +24.69% (4.12%/mo) PF=1.16 | Target: +60%")
    print(f"  Config: {os.path.basename(CONFIG)}")
    print(f"  Timerange: {TIMERANGE}")
    print(f"{'#'*70}")

    for vid, params in VARIANTS.items():
        key = f"v6_{vid}"
        if key in all_results and "error" not in all_results[key]:
            print(f"\n  SKIP {key} (already tested: {all_results[key].get('total_profit_pct', '?')}%)")
            continue

        strategy_name, path = generate_variant(vid, params)
        changes = {k: v for k, v in params.items() if v != C1.get(k)}
        print(f"  Generated: {strategy_name} | Changes: {json.dumps(changes)}")

        result = run_backtest(strategy_name)
        result["params"] = params
        result["changes"] = changes
        all_results[key] = result

        with open(results_file, "w") as f:
            json.dump(all_results, f, indent=2, default=str)

    # Final ranking
    print(f"\n\n{'='*90}")
    print(f"  ROUND 2 FINAL RANKING (C1 variants)")
    print(f"{'='*90}")
    print(f"{'Variant':<15} {'Profit%':>8} {'Monthly':>8} {'PF':>6} {'WR%':>6} {'Trades':>7} {'Lev':>6} {'Changes'}")
    print("-" * 110)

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
        changes = r.get("changes", r.get("note", ""))
        lev = r.get("params", {}).get("LEVERAGE_BASE", "?")
        mark = "[OK]" if pct > 0 else "[--]"
        changes_str = str(changes)[:40] if isinstance(changes, dict) else str(changes)[:40]
        print(f"  {mark} {name:<12} {pct:>+7.2f}% {monthly:>+7.2f}% {pf:>5.2f} {wr:>5.1f}% {trades:>6} {lev:>4}x  {changes_str}")

    print(f"\n  Results saved to: {results_file}")


if __name__ == "__main__":
    main()
