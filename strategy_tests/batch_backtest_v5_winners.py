"""Run 6-month backtests for V5 winner strategies sequentially.
Uses hft_cacher_6m identifier to reuse pre-trained models."""
import subprocess, os, time, sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

STRATEGIES = [
    "HFTBrain_v5_48",
    "HFTBrain_v5_692",
    "HFTBrain_v5_17",
    "HFTBrain_v5_323",
    "HFTBrain_v5_547",
]

CONFIG = os.path.join(BASE_DIR, "config_hft_cacher.json")
TIMERANGE = "20250801-20260201"
VENV_PYTHON = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")

for i, strat in enumerate(STRATEGIES):
    print(f"\n{'='*80}")
    print(f"  [{i+1}/{len(STRATEGIES)}] Backtesting: {strat}")
    print(f"  Config: {CONFIG}")
    print(f"  Timerange: {TIMERANGE}")
    print(f"{'='*80}")

    logfile = os.path.join(RESULTS_DIR, f"backtest_{strat}.log")
    start = time.time()

    cmd = [
        VENV_PYTHON, "-m", "freqtrade", "backtesting",
        "--config", CONFIG,
        "--strategy", strat,
        "--timerange", TIMERANGE,
        "--timeframe-detail", "1m",
        "--freqaimodel", "LightGBMRegressor",
        "--export", "none",
    ]

    print(f"  CMD: {' '.join(cmd[-8:])}")
    print(f"  Log: {logfile}")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=3600,  # 1 hour max per strategy
            cwd=BASE_DIR,
        )

        output = result.stdout + "\n" + result.stderr
        with open(logfile, "w", encoding="utf-8") as f:
            f.write(output)

        elapsed = time.time() - start

        # Extract key metrics from output
        if "TOTAL" in output:
            for line in output.split("\n"):
                if "TOTAL" in line and "|" in line:
                    print(f"  RESULT: {line.strip()}")
                    break
            print(f"  Time: {elapsed:.0f}s")
        else:
            print(f"  ERROR or NO TRADES - check log")
            # Print last 20 lines of output for debugging
            lines = output.strip().split("\n")
            for line in lines[-20:]:
                if line.strip():
                    print(f"    {line.strip()}")

    except subprocess.TimeoutExpired:
        print(f"  TIMEOUT after 3600s!")
    except Exception as e:
        print(f"  ERROR: {e}")

print(f"\n{'='*80}")
print(f"  ALL DONE - Results in {RESULTS_DIR}")
print(f"{'='*80}")
