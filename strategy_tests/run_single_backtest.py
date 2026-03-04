"""Run a single freqtrade backtest and save output to log file."""
import subprocess, os, time, sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

STRATEGY = sys.argv[1] if len(sys.argv) > 1 else "HFTBrain_v6_1212"
CONFIG = os.path.join(BASE_DIR, "config_hft_cacher.json")
TIMERANGE = "20250801-20260201"
VENV_PYTHON = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")

print(f"\n{'='*80}")
print(f"  BACKTEST: {STRATEGY}")
print(f"  Config: {os.path.basename(CONFIG)}")
print(f"  Timerange: {TIMERANGE}")
print(f"  Detail: 1m | Model: LightGBMRegressor")
print(f"{'='*80}")

logfile = os.path.join(RESULTS_DIR, f"backtest_{STRATEGY}.log")
start = time.time()

USE_1M_DETAIL = "--no-1m" not in sys.argv

cmd = [
    VENV_PYTHON, "-m", "freqtrade", "backtesting",
    "--config", CONFIG,
    "--strategy", STRATEGY,
    "--timerange", TIMERANGE,
    "--freqaimodel", "LightGBMRegressor",
    "--export", "none",
]
if USE_1M_DETAIL:
    cmd.extend(["--timeframe-detail", "1m"])

print(f"  CMD: {' '.join(cmd[-8:])}")
print(f"  Log: {logfile}")
print(f"  Started: {time.strftime('%H:%M:%S')}")
sys.stdout.flush()

try:
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=7200,
        cwd=BASE_DIR,
    )

    output = result.stdout + "\n" + result.stderr
    with open(logfile, "w", encoding="utf-8") as f:
        f.write(output)

    elapsed = time.time() - start

    if "TOTAL" in output:
        print(f"\n  === RESULTS ===")
        for line in output.split("\n"):
            if "|" in line and ("TOTAL" in line or "Trades" in line or "Profit" in line or "Drawdown" in line or "Win" in line):
                print(f"  {line.strip()}")
        print(f"\n  Time: {elapsed:.0f}s ({elapsed/60:.1f}min)")
    else:
        print(f"\n  ERROR or NO TRADES ({elapsed:.0f}s)")
        lines = output.strip().split("\n")
        for line in lines[-30:]:
            if line.strip():
                print(f"    {line.strip()}")

except subprocess.TimeoutExpired:
    print(f"  TIMEOUT after 7200s!")
except Exception as e:
    print(f"  ERROR: {e}")

print(f"\n  Log saved to: {logfile}")
print(f"{'='*80}")
