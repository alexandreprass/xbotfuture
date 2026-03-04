"""Run 6-month backtests for all 15%+ winners in parallel batches."""
import subprocess, sys, os, time, json, re
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor, as_completed

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
CONFIG = os.path.join(BASE_DIR, "config_hft_6month.json")
TIMERANGE = "20250801-20260201"
PYTHON = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")
MAX_PARALLEL = 2  # FreqAI is very heavy, 2 at a time to avoid OOM

# All 14 winners sorted by fast eval performance
STRATEGIES = [
    ("HFTBrain_v4_20", "+25.65%"),
    ("HFTBrain_v4_43", "+23.06%"),
    ("HFTBrain_v4_21", "+22.19%"),
    ("HFTBrain_v3_30", "+19.01%"),
    ("HFTBrain_v4_39", "+18.41%"),
    ("HFTBrain_v3_48", "+17.54%"),
    ("HFTBrain_v4_35", "+16.95%"),
    ("HFTBrain_v4_16", "+16.77%"),
    ("HFTBrain_v4_23", "+16.54%"),
    ("HFTBrain_v4_34", "+16.36%"),
    ("HFTBrain_v4_41", "+16.19%"),
    ("HFTBrain_v4_44", "+15.76%"),
    ("HFTBrain_v4_36", "+15.49%"),
    ("HFTBrain_v4_15", "+15.07%"),
]

def run_backtest(strategy_name, fast_eval_result):
    """Run a single freqtrade backtest and return parsed results."""
    start = time.time()
    print(f"\n{'='*60}", flush=True)
    print(f"[START] {strategy_name} (fast eval: {fast_eval_result})", flush=True)
    print(f"  Time: {datetime.now().strftime('%H:%M:%S')}", flush=True)

    cmd = [
        PYTHON, "-m", "freqtrade", "backtesting",
        "--strategy", strategy_name,
        "--config", CONFIG,
        "--timerange", TIMERANGE,
        "--export", "none",
        "--freqaimodel", "LightGBMRegressor",
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=BASE_DIR,
            timeout=7200,  # 2 hour timeout per backtest
        )

        elapsed = time.time() - start
        output = result.stdout + "\n" + result.stderr

        # Parse results from freqtrade output
        parsed = parse_backtest_output(output, strategy_name)
        parsed["elapsed_min"] = round(elapsed / 60, 1)
        parsed["fast_eval"] = fast_eval_result
        parsed["exit_code"] = result.returncode

        if result.returncode != 0:
            print(f"[ERROR] {strategy_name} failed (code {result.returncode}) after {parsed['elapsed_min']}min", flush=True)
            # Save error output
            err_file = os.path.join(RESULTS_DIR, f"backtest_{strategy_name}_error.log")
            with open(err_file, "w") as f:
                f.write(output)
            parsed["error"] = True
        else:
            print(f"[DONE] {strategy_name}: {parsed.get('total_profit', 'N/A')} in {parsed['elapsed_min']}min", flush=True)
            parsed["error"] = False

        return strategy_name, parsed

    except subprocess.TimeoutExpired:
        elapsed = time.time() - start
        print(f"[TIMEOUT] {strategy_name} after {elapsed/60:.0f}min", flush=True)
        return strategy_name, {"error": True, "elapsed_min": round(elapsed/60, 1), "timeout": True}
    except Exception as e:
        print(f"[EXCEPTION] {strategy_name}: {e}", flush=True)
        return strategy_name, {"error": True, "exception": str(e)}


def parse_backtest_output(output, strategy_name):
    """Parse freqtrade backtest output for key metrics."""
    result = {}

    # Look for the summary line with TOTAL
    # Example: |    TOTAL |   123 |  45.5 |   67 |   56 |  0 |   12.34 |  1234.56 USDT | 12.35% |  4:32:00 |    45 |    67 |     56 |
    total_match = re.search(
        r'\|\s*TOTAL\s*\|\s*(\d+)\s*\|.*?\|\s*([-\d.]+)\s+USDT\s*\|\s*([-\d.]+)%',
        output
    )
    if total_match:
        result["total_trades"] = int(total_match.group(1))
        result["total_profit_usdt"] = float(total_match.group(2))
        result["total_profit_pct"] = float(total_match.group(3))
        result["total_profit"] = f"{float(total_match.group(3)):+.2f}%"

    # Drawdown
    dd_match = re.search(r'Max\s+Drawdown\s*[|:]\s*([-\d.]+)%', output, re.IGNORECASE)
    if dd_match:
        result["max_drawdown"] = float(dd_match.group(1))

    # Win rate
    wr_match = re.search(r'Wins/Draws/Losses\s*:\s*(\d+)\s*/\s*(\d+)\s*/\s*(\d+)', output)
    if wr_match:
        wins = int(wr_match.group(1))
        draws = int(wr_match.group(2))
        losses = int(wr_match.group(3))
        total = wins + draws + losses
        result["wins"] = wins
        result["losses"] = losses
        result["win_rate"] = round(100 * wins / max(total, 1), 1)

    # Profit factor
    pf_match = re.search(r'Profit Factor\s*[|:]\s*([-\d.]+)', output, re.IGNORECASE)
    if pf_match:
        result["profit_factor"] = float(pf_match.group(1))

    # Sharpe ratio
    sharpe_match = re.search(r'Sharpe\s*[|:]\s*([-\d.]+)', output, re.IGNORECASE)
    if sharpe_match:
        result["sharpe"] = float(sharpe_match.group(1))

    # Monthly estimate (total_profit / 6 months)
    if "total_profit_pct" in result:
        result["monthly_estimate"] = round(result["total_profit_pct"] / 6, 2)

    # Save full output
    log_file = os.path.join(RESULTS_DIR, f"backtest_{strategy_name}.log")
    with open(log_file, "w", encoding="utf-8") as f:
        f.write(output)

    return result


def main():
    print(f"{'='*60}", flush=True)
    print(f"=== BATCH BACKTEST: {len(STRATEGIES)} strategies ===", flush=True)
    print(f"Config: {CONFIG}", flush=True)
    print(f"Timerange: {TIMERANGE} (6 months)", flush=True)
    print(f"Parallel: {MAX_PARALLEL} at a time", flush=True)
    print(f"Start: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", flush=True)
    print(f"{'='*60}", flush=True)

    all_results = {}
    start_time = time.time()

    # Process in batches
    for batch_start in range(0, len(STRATEGIES), MAX_PARALLEL):
        batch = STRATEGIES[batch_start:batch_start + MAX_PARALLEL]
        batch_num = batch_start // MAX_PARALLEL + 1
        total_batches = (len(STRATEGIES) + MAX_PARALLEL - 1) // MAX_PARALLEL

        print(f"\n{'#'*60}", flush=True)
        print(f"### BATCH {batch_num}/{total_batches}: {', '.join(s[0] for s in batch)}", flush=True)
        print(f"{'#'*60}", flush=True)

        with ProcessPoolExecutor(max_workers=MAX_PARALLEL) as executor:
            futures = {
                executor.submit(run_backtest, name, fast_eval): name
                for name, fast_eval in batch
            }

            for future in as_completed(futures):
                name, result = future.result()
                all_results[name] = result

                # Print running tally
                done = len(all_results)
                print(f"\n  Progress: {done}/{len(STRATEGIES)} complete", flush=True)

    # Final summary
    elapsed_total = (time.time() - start_time) / 60

    print(f"\n{'='*60}", flush=True)
    print(f"=== FINAL RESULTS (total time: {elapsed_total:.0f}min) ===", flush=True)
    print(f"{'='*60}", flush=True)
    print(f"{'Strategy':<22} {'Fast':>8} {'6month':>8} {'Monthly':>8} {'Trades':>7} {'WR':>6} {'DD':>6} {'Time':>6}", flush=True)
    print("-" * 80, flush=True)

    # Sort by monthly estimate
    sorted_results = sorted(
        all_results.items(),
        key=lambda x: x[1].get("monthly_estimate", -999),
        reverse=True
    )

    for name, r in sorted_results:
        if r.get("error"):
            print(f"{name:<22} {r.get('fast_eval','?'):>8} {'ERROR':>8} {'':>8} {'':>7} {'':>6} {'':>6} {r.get('elapsed_min',0):>5.0f}m", flush=True)
        else:
            monthly = r.get("monthly_estimate", 0)
            total = r.get("total_profit", "N/A")
            trades = r.get("total_trades", 0)
            wr = r.get("win_rate", 0)
            dd = r.get("max_drawdown", 0)
            mins = r.get("elapsed_min", 0)
            marker = " ★" if monthly >= 10 else " ✓" if monthly >= 5 else ""
            print(f"{name:<22} {r.get('fast_eval','?'):>8} {total:>8} {monthly:>+7.1f}% {trades:>7} {wr:>5.1f}% {dd:>5.1f}% {mins:>5.0f}m{marker}", flush=True)

    # Save all results
    results_file = os.path.join(RESULTS_DIR, "backtest_6month_results.json")
    with open(results_file, "w") as f:
        json.dump(all_results, f, indent=2, default=str)
    print(f"\nResults saved to {results_file}", flush=True)

    # Count winners
    winners = [n for n, r in all_results.items() if r.get("monthly_estimate", 0) >= 10]
    viable = [n for n, r in all_results.items() if r.get("monthly_estimate", 0) >= 5]
    errors = [n for n, r in all_results.items() if r.get("error")]

    print(f"\nSummary: {len(winners)} hit 10%/month, {len(viable)} hit 5%/month, {len(errors)} errors", flush=True)

    if winners:
        print(f"\n★ TOP STRATEGIES (10%+/month in 6-month backtest):", flush=True)
        for name in winners:
            r = all_results[name]
            print(f"  {name}: {r.get('monthly_estimate',0):+.1f}%/month ({r.get('total_profit','N/A')} total)", flush=True)


if __name__ == "__main__":
    main()
