"""Generate HFTBrain_v3 strategy variants for all 15%+ fast eval winners."""
import os, json, re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRATEGY_DIR = os.path.join(BASE_DIR, "user_data", "strategies")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

# Load winning params
with open(os.path.join(RESULTS_DIR, "all_winners_params.json")) as f:
    winners = json.load(f)

# Read base HFTBrain_v3
with open(os.path.join(STRATEGY_DIR, "HFTBrain_v3.py"), encoding="utf-8") as f:
    base_code = f.read()

# Map fast eval params to HFTBrain_v3 parameter defaults
PARAM_MAP = {
    "ENTRY_SCORE_MIN": ("IntParameter", 7, 9),
    "ML_CONFIDENCE": ("DecimalParameter", 0.4, 1.2, 1),
    "VOL_FILTER": ("DecimalParameter", 0.7, 1.2, 1),
    "TP_TREND": ("DecimalParameter", 0.015, 0.060, 3),
    "TP_RANGE": ("DecimalParameter", 0.010, 0.030, 3),
    "TP_VOLATILE": ("DecimalParameter", 0.025, 0.100, 3),
    "SL_TREND": ("DecimalParameter", -0.020, -0.008, 3),
    "SL_RANGE": ("DecimalParameter", -0.015, -0.005, 3),
    "SL_VOLATILE": ("DecimalParameter", -0.028, -0.012, 3),
    "ADX_TREND": ("IntParameter", 22, 30),
    "BB_WIDTH_RANGE": ("DecimalParameter", 0.015, 0.035, 3),
    "VOL_SPIKE": ("DecimalParameter", 2.0, 3.0, 1),
    "LEVERAGE_BASE": ("IntParameter", 3, 15),
    "LEVERAGE_MAX": ("IntParameter", 7, 20),
    "MAX_HOLD_CANDLES": ("IntParameter", 48, 144),
    "MIN_HOLD_CANDLES": ("IntParameter", 3, 8),
    "TRAIL_TRIGGER": ("DecimalParameter", 0.003, 0.015, 3),
    "TRAIL_OFFSET": ("DecimalParameter", 0.001, 0.006, 3),
    "PARTIAL_TP_PCT": ("DecimalParameter", 0.3, 0.8, 1),
    "EXTENDED_TP_MULT": ("DecimalParameter", 1.2, 3.5, 1),
}

count = 0
for name, params in sorted(winners.items()):
    code = base_code

    # Replace class name
    class_name = f"HFTBrain_{name}"
    code = code.replace("class HFTBrain_v3(", f"class {class_name}(")

    # Replace each parameter default
    for param_name, spec in PARAM_MAP.items():
        if param_name not in params:
            continue

        val = params[param_name]

        # Special handling for PARTIAL_TP_PCT (fast eval uses 0-80 int, strategy uses 0.3-0.8 decimal)
        if param_name == "PARTIAL_TP_PCT":
            val = val / 100.0 if val > 1 else val
            val = max(0.3, min(0.8, val))

        # Build regex to find the parameter declaration and replace default
        if spec[0] == "IntParameter":
            pattern = rf'({param_name}\s*=\s*IntParameter\([^)]*default=)\d+'
            replacement = rf'\g<1>{int(val)}'
        else:
            pattern = rf'({param_name}\s*=\s*DecimalParameter\([^)]*default=)[0-9.]+'
            replacement = rf'\g<1>{val}'

        code = re.sub(pattern, replacement, code)

    # Write strategy file
    filepath = os.path.join(STRATEGY_DIR, f"{class_name}.py")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(code)
    count += 1
    print(f"Created {filepath}")

print(f"\nGenerated {count} strategy files for 6-month backtesting")
