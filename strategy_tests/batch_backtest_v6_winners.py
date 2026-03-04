"""Run 6-month backtests for V6 winner strategies sequentially.
Uses hft_cacher_6m identifier to reuse pre-trained models.
Focus: v6_1212 (best risk/reward, MAX_PER_PAIR=1) and v6_333 (highest total)."""
import subprocess, os, time, sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

# Priority order: most realistic first
STRATEGIES = [
    "HFTBrain_v6_1212",  # 10%+ every month, MAX_PER_PAIR=1 (freqtrade compatible)
    "HFTBrain_v6_333",   # Highest total, MAX_PER_PAIR=2 (may differ in real bt)
    "HFTBrain_v6_1248",  # 9.6% min month, close to 10%
    "HFTBrain_v6_1358",  # 8.9% min month, best PF
    "HFTBrain_v6_676",   # 8.8% min month, high total
]

CONFIG = os.path.join(BASE_DIR, "config_hft_cacher.json")
TIMERANGE = "20250801-20260201"
VENV_PYTHON = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")

print(f"\n{'='*80}")
print(f"  V6 BATCH BACKTEST - {len(STRATEGIES)} strategies")
print(f"  Config: {os.path.basename(CONFIG)}")
print(f"  Timerange: {TIMERANGE}")
print(f"  LONG + SHORT enabled")
print(f"{'='*80}")

for i, strat in enumerate(STRATEGIES):
    print(f"\n{'='*80}")
    print(f"  [{i+1}/{len(STRATEGIES)}] Backtesting: {strat}")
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
            timeout=7200,  # 2 hours max per strategy
            cwd=BASE_DIR,
        )

        output = result.stdout + "\n" + result.stderr
        with open(logfile, "w", encoding="utf-8") as f:
            f.write(output)

        elapsed = time.time() - start

        if "TOTAL" in output:
            for line in output.split("\n"):
                if "TOTAL" in line and "|" in line:
                    print(f"  RESULT: {line.strip()}")
                    break
            print(f"  Time: {elapsed:.0f}s")
        else:
            print(f"  ERROR or NO TRADES - check log ({elapsed:.0f}s)")
            lines = output.strip().split("\n")
            for line in lines[-20:]:
                if line.strip():
                    print(f"    {line.strip()}")

    except subprocess.TimeoutExpired:
        print(f"  TIMEOUT after 7200s!")
    except Exception as e:
        print(f"  ERROR: {e}")

print(f"\n{'='*80}")
print(f"  ALL DONE - Results in {RESULTS_DIR}")
print(f"{'='*80}")
