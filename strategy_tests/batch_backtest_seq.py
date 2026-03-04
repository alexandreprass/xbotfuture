"""Run 6-month backtests SEQUENTIALLY (1 at a time) to avoid Windows multiprocessing issues."""
import subprocess, sys, os, time, json, re
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
CONFIG = os.path.join(BASE_DIR, "config_hft_6month.json")
TIMERANGE = "20250801-20260201"
PYTHON = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")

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


def parse_backtest_output(output, strategy_name):
    """Parse freqtrade backtest output for key metrics."""
    result = {}

    # Look for TOTAL line
    total_match = re.search(
        r'\|\s*TOTAL\s*\|\s*(\d+)\s*\|.*?\|\s*([-\d.]+)\s+USDT\s*\|\s*([-\d.]+)%',
        output
    )
    if total_match:
        result["total_trades"] = int(total_match.group(1))
        result["total_profit_usdt"] = float(total_match.group(2))
        result["total_profit_pct"] = float(total_match.group(3))
        result["total_profit"] = f"{float(total_match.group(3)):+.2f}%"

    # Drawdown (multiple possible formats)
    dd_match = re.search(r'(?:Max|Abs)\s*Drawdown\s*(?:\(Account\))?\s*[|:]\s*([-\d.]+)%', output, re.IGNORECASE)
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
    pf_match = re.search(r'Profit [Ff]actor\s*[|:]\s*([-\d.]+)', output)
    if pf_match:
        result["profit_factor"] = float(pf_match.group(1))

    # Sharpe
    sharpe_match = re.search(r'Sharpe\s*[|:]\s*([-\d.]+)', output)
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


def run_one_backtest(strategy_name, fast_eval_result, index, total):
    """Run a single freqtrade backtest."""
    start = time.time()
    print(f"\n{'='*60}", flush=True)
    print(f"[{index}/{total}] {strategy_name} (fast eval: {fast_eval_result})", flush=True)
    print(f"  Started: {datetime.now().strftime('%H:%M:%S')}", flush=True)
    sys.stdout.flush()

    cmd = [
        PYTHON, "-m", "freqtrade", "backtesting",
        "--strategy", strategy_name,
        "--config", CONFIG,
        "--timerange", TIMERANGE,
        "--export", "none",
        "--freqaimodel", "LightGBMRegressor",
    ]

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            cwd=BASE_DIR,
        )

        output_lines = []
        last_print = time.time()
        for line in proc.stdout:
            output_lines.append(line)
            # Print progress every 60 seconds
            if time.time() - last_print > 60:
                # Look for training or processing indicators
                if "Training" in line or "processing" in line.lower() or "pair" in line.lower():
                    print(f"  ... {line.strip()[:80]}", flush=True)
                last_print = time.time()

        proc.wait(timeout=7200)
        output = "".join(output_lines)
        elapsed = time.time() - start

        parsed = parse_backtest_output(output, strategy_name)
        parsed["elapsed_min"] = round(elapsed / 60, 1)
        parsed["fast_eval"] = fast_eval_result
        parsed["exit_code"] = proc.returncode

        if proc.returncode != 0:
            parsed["error"] = True
            print(f"  [ERROR] exit code {proc.returncode} after {parsed['elapsed_min']}min", flush=True)
            # Check for specific errors
            if "MemoryError" in output or "killed" in output.lower():
                print(f"  [OOM] Possible out of memory!", flush=True)
            # Save last 20 lines of output
            error_lines = output_lines[-20:] if len(output_lines) > 20 else output_lines
            for el in error_lines:
                print(f"    {el.rstrip()}", flush=True)
        else:
            parsed["error"] = False
            monthly = parsed.get("monthly_estimate", 0)
            marker = " ★★★" if monthly >= 10 else " ★" if monthly >= 5 else ""
            print(f"  [DONE] {parsed.get('total_profit', 'N/A')} total ({monthly:+.1f}%/month) "
                  f"| {parsed.get('total_trades', 0)} trades | WR: {parsed.get('win_rate', 0):.1f}% "
                  f"| DD: {parsed.get('max_drawdown', 0):.1f}% | {parsed['elapsed_min']}min{marker}", flush=True)

        return strategy_name, parsed

    except subprocess.TimeoutExpired:
        proc.kill()
        elapsed = time.time() - start
        print(f"  [TIMEOUT] after {elapsed/60:.0f}min", flush=True)
        return strategy_name, {"error": True, "elapsed_min": round(elapsed/60, 1), "timeout": True, "fast_eval": fast_eval_result}
    except Exception as e:
        print(f"  [EXCEPTION] {e}", flush=True)
        return strategy_name, {"error": True, "exception": str(e), "fast_eval": fast_eval_result}


def main():
    # Check for resume from previous run
    results_file = os.path.join(RESULTS_DIR, "backtest_6month_results.json")
    all_results = {}
    if os.path.exists(results_file):
        with open(results_file) as f:
            all_results = json.load(f)
        completed = [k for k, v in all_results.items() if not v.get("error")]
        if completed:
            print(f"Resuming: {len(completed)} already completed: {', '.join(completed)}", flush=True)

    remaining = [(name, fast) for name, fast in STRATEGIES if name not in all_results or all_results[name].get("error")]

    print(f"{'='*60}", flush=True)
    print(f"=== SEQUENTIAL BACKTEST: {len(remaining)} strategies remaining ===", flush=True)
    print(f"Config: {CONFIG}", flush=True)
    print(f"Timerange: {TIMERANGE} (6 months)", flush=True)
    print(f"Start: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", flush=True)
    print(f"{'='*60}", flush=True)

    start_time = time.time()

    for i, (name, fast_eval) in enumerate(remaining, 1):
        strategy_name, result = run_one_backtest(name, fast_eval, i, len(remaining))
        all_results[strategy_name] = result

        # Save after each backtest (for resume capability)
        with open(results_file, "w") as f:
            json.dump(all_results, f, indent=2, default=str)

        # Print running tally
        done = sum(1 for v in all_results.values() if not v.get("error"))
        total = len(STRATEGIES)
        elapsed = (time.time() - start_time) / 60
        avg = elapsed / i if i > 0 else 0
        remaining_time = avg * (len(remaining) - i)
        print(f"\n  === Progress: {done}/{total} complete | "
              f"Elapsed: {elapsed:.0f}min | ETA: {remaining_time:.0f}min ===", flush=True)

    # Final summary
    elapsed_total = (time.time() - start_time) / 60

    print(f"\n{'='*60}", flush=True)
    print(f"=== FINAL RESULTS (total time: {elapsed_total:.0f}min) ===", flush=True)
    print(f"{'='*60}", flush=True)
    print(f"{'Strategy':<22} {'Fast':>8} {'6month':>8} {'Monthly':>8} {'Trades':>7} {'WR':>6} {'DD':>6} {'PF':>6} {'Time':>6}", flush=True)
    print("-" * 85, flush=True)

    sorted_results = sorted(
        all_results.items(),
        key=lambda x: x[1].get("monthly_estimate", -999),
        reverse=True
    )

    for name, r in sorted_results:
        if r.get("error"):
            print(f"{name:<22} {r.get('fast_eval','?'):>8} {'ERROR':>8}", flush=True)
        else:
            monthly = r.get("monthly_estimate", 0)
            total = r.get("total_profit", "N/A")
            trades = r.get("total_trades", 0)
            wr = r.get("win_rate", 0)
            dd = r.get("max_drawdown", 0)
            pf = r.get("profit_factor", 0)
            mins = r.get("elapsed_min", 0)
            marker = " ★★★" if monthly >= 10 else " ★" if monthly >= 5 else ""
            print(f"{name:<22} {r.get('fast_eval','?'):>8} {total:>8} {monthly:>+7.1f}% {trades:>7} {wr:>5.1f}% {dd:>5.1f}% {pf:>5.2f} {mins:>5.0f}m{marker}", flush=True)

    # Count winners
    winners = [n for n, r in all_results.items() if not r.get("error") and r.get("monthly_estimate", 0) >= 10]
    viable = [n for n, r in all_results.items() if not r.get("error") and r.get("monthly_estimate", 0) >= 5]
    errors = [n for n, r in all_results.items() if r.get("error")]

    print(f"\nSummary: {len(winners)} hit 10%/month, {len(viable)} hit 5%/month, {len(errors)} errors", flush=True)

    if winners:
        print(f"\n★★★ TOP STRATEGIES (10%+/month in 6-month backtest):", flush=True)
        for name in winners:
            r = all_results[name]
            print(f"  {name}: {r.get('monthly_estimate',0):+.1f}%/month ({r.get('total_profit','N/A')} total, "
                  f"{r.get('total_trades',0)} trades, WR:{r.get('win_rate',0):.1f}%, DD:{r.get('max_drawdown',0):.1f}%)", flush=True)


if __name__ == "__main__":
    main()
