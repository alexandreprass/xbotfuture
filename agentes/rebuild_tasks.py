"""
Rebuild tasks.json and results.json by extracting parameters from
AdaptiveHunter_v1.py through AdaptiveHunter_v30.py strategy files.
"""

import json
import re
import os
from datetime import datetime, timezone

STRATEGIES_DIR = r"C:\freqtrade-bot\user_data\strategies"
OUTPUT_DIR = r"C:\freqtrade-bot\agentes"

PARAMS_TO_EXTRACT = [
    "ENTRY_THRESHOLD",
    "ML_SCORE",
    "FREQAI_THRESHOLD",
    "ATR_TP_TREND",
    "ATR_TP_RANGE",
    "ATR_TP_VOLATILE",
    "TRAIL_ATR_MULT",
    "QUICK_TP",
    "ADX_TREND_TH",
    "VOL_SPIKE_TH",
    "ATR_SPIKE_TH",
    "stoploss",
    "MAX_HOLD",
    "LEVERAGE",
]

# Regex: match "PARAM_NAME = value" as class-level attribute
# Handles int, float (including negative), and scientific notation
PATTERN = re.compile(
    r"^\s+({params})\s*=\s*(-?[\d.]+(?:e[+-]?\d+)?)\s*$".format(
        params="|".join(re.escape(p) for p in PARAMS_TO_EXTRACT)
    ),
    re.MULTILINE,
)


def parse_value(raw: str):
    """Convert string to int or float as appropriate."""
    if "." in raw or "e" in raw.lower():
        return float(raw)
    return int(raw)


def extract_params(filepath: str) -> dict:
    """Extract all target parameters from a strategy file."""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    params = {}
    for match in PATTERN.finditer(content):
        name = match.group(1)
        value = parse_value(match.group(2))
        params[name] = value

    return params


def main():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tasks = []
    errors = []

    for version in range(1, 31):
        filename = f"AdaptiveHunter_v{version}.py"
        filepath = os.path.join(STRATEGIES_DIR, filename)

        if not os.path.exists(filepath):
            errors.append(f"  [MISSING] {filename}")
            continue

        params = extract_params(filepath)

        # Check for missing parameters
        missing = [p for p in PARAMS_TO_EXTRACT if p not in params]
        if missing:
            errors.append(f"  [WARN] v{version}: missing params: {missing}")

        task = {
            "version": version,
            "strategy": f"AdaptiveHunter_v{version}",
            "status": "pending",
            "params": params,
            "created_at": now,
        }
        tasks.append(task)

    # Build tasks.json
    tasks_json = {
        "meta": {
            "last_version": 30,
            "timerange": "20250825-20260225",
            "freqai_identifier": "modelo_12m_v3",
            "nota": "AdaptiveHunter - 10 pares, modelo_12m_v3 cache reutilizado",
            "status": "pronto_para_backtest",
        },
        "tasks": tasks,
    }

    tasks_path = os.path.join(OUTPUT_DIR, "tasks.json")
    with open(tasks_path, "w", encoding="utf-8") as f:
        json.dump(tasks_json, f, indent=2, ensure_ascii=False)

    # Build results.json
    results_json = {
        "meta": {
            "total_tested": 0,
            "best_version": None,
            "best_profit": None,
        },
        "results": [],
    }

    results_path = os.path.join(OUTPUT_DIR, "results.json")
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(results_json, f, indent=2, ensure_ascii=False)

    # Summary
    print(f"Tasks generated: {len(tasks)}/30")
    print(f"tasks.json  -> {tasks_path}")
    print(f"results.json -> {results_path}")

    if errors:
        print("\nWarnings:")
        for e in errors:
            print(e)

    # Print parameter summary table
    print(f"\n{'Ver':>3} | {'ENTRY':>5} | {'ML':>2} | {'FREQAI':>6} | {'TP_TRD':>6} | {'TP_RNG':>6} | {'TP_VOL':>6} | {'TRAIL':>5} | {'QTP':>5} | {'ADX':>3} | {'VOL':>4} | {'ATR_S':>5} | {'SL':>6} | {'HOLD':>4} | {'LEV':>3}")
    print("-" * 105)
    for t in tasks:
        p = t["params"]
        print(
            f"{t['version']:>3} | "
            f"{p.get('ENTRY_THRESHOLD','?'):>5} | "
            f"{p.get('ML_SCORE','?'):>2} | "
            f"{p.get('FREQAI_THRESHOLD','?'):>6} | "
            f"{p.get('ATR_TP_TREND','?'):>6} | "
            f"{p.get('ATR_TP_RANGE','?'):>6} | "
            f"{p.get('ATR_TP_VOLATILE','?'):>6} | "
            f"{p.get('TRAIL_ATR_MULT','?'):>5} | "
            f"{p.get('QUICK_TP','?'):>5} | "
            f"{p.get('ADX_TREND_TH','?'):>3} | "
            f"{p.get('VOL_SPIKE_TH','?'):>4} | "
            f"{p.get('ATR_SPIKE_TH','?'):>5} | "
            f"{p.get('stoploss','?'):>6} | "
            f"{p.get('MAX_HOLD','?'):>4} | "
            f"{p.get('LEVERAGE','?'):>3}"
        )

    print("\nDone.")


if __name__ == "__main__":
    main()
