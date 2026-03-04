"""Generate HFTBrain_v6_XXX strategy files from V7 fast eval winners."""

import json, os, re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
STRATEGY_DIR = os.path.join(BASE_DIR, "user_data", "strategies")
BASE_STRATEGY = os.path.join(STRATEGY_DIR, "HFTBrain_v6.py")

# Load V7 winners
with open(os.path.join(RESULTS_DIR, "v7_winners_params.json"), "r", encoding="utf-8") as f:
    winners = json.load(f)

# Read base strategy
with open(BASE_STRATEGY, "r", encoding="utf-8") as f:
    base_code = f.read()

PARAM_MAP = {
    "ENTRY_SCORE_MIN": "int",
    "ML_CONFIDENCE": "float",
    "VOL_FILTER": "float",
    "SHORT_SCORE_MIN": "int",
    "TP_TREND": "float",
    "TP_RANGE": "float",
    "TP_VOLATILE": "float",
    "SL_TREND": "float",
    "SL_RANGE": "float",
    "SL_VOLATILE": "float",
    "ADX_TREND": "int",
    "BB_WIDTH_RANGE": "float",
    "VOL_SPIKE": "float",
    "LEVERAGE_BASE": "int",
    "LEVERAGE_MAX": "int",
    "MAX_HOLD_CANDLES": "int",
    "MIN_HOLD_CANDLES": "int",
    "BREAKEVEN_MODE": "int",
    "PARTIAL_TP_PCT": "float",
    "EXTENDED_TP_MULT": "float",
    "BTC_FILTER": "int",
}

# Generate freqtrade-compatible winners (MAX_PER_PAIR=1)
# v7_130 and v7_3 have MAX_PER_PAIR=1 (safe for freqtrade)
# Also try v7_288 for comparison
TARGETS = ["v7_130", "v7_3", "v7_288", "v7_243", "v7_510"]

for version_key in TARGETS:
    if version_key not in winners:
        print(f"  SKIP {version_key} - not in winners")
        continue

    params = winners[version_key]
    num = version_key.split("_")[1]
    class_name = f"HFTBrain_v7_{num}"
    out_file = os.path.join(STRATEGY_DIR, f"HFTBrain_v7_{num}.py")

    code = base_code
    code = code.replace("class HFTBrain_v6(", f"class {class_name}(")

    for param_name, param_type in PARAM_MAP.items():
        if param_name not in params:
            if param_name == "PARTIAL_TP_PCT" and "PARTIAL_TP_PCT_REAL" in params:
                value = params["PARTIAL_TP_PCT_REAL"]
            elif param_name == "EXTENDED_TP_MULT" and "EXTENDED_TP_MULT_REAL" in params:
                value = params["EXTENDED_TP_MULT_REAL"]
            else:
                continue
        else:
            value = params[param_name]
            if param_name == "PARTIAL_TP_PCT":
                value = params.get("PARTIAL_TP_PCT_REAL", value / 100)
            elif param_name == "EXTENDED_TP_MULT":
                value = params.get("EXTENDED_TP_MULT_REAL", value / 10)

        if param_type == "int":
            pattern = rf'({param_name}\s*=\s*IntParameter\([^)]*default=)-?\d+(\s*[,)])'
            replacement = rf'\g<1>{int(value)}\2'
        else:
            pattern = rf'({param_name}\s*=\s*DecimalParameter\([^)]*default=)-?[0-9.]+(\s*[,)])'
            replacement = rf'\g<1>{float(value)}\2'

        new_code = re.sub(pattern, replacement, code)
        if new_code != code:
            code = new_code

    with open(out_file, "w", encoding="utf-8") as f:
        f.write(code)

    print(f"  Generated {class_name} -> {os.path.basename(out_file)}")
    print(f"    Leverage: {params.get('LEVERAGE_BASE')}-{params.get('LEVERAGE_MAX')}x")
    print(f"    MAX_PER_PAIR: {params.get('MAX_PER_PAIR')}")
    print(f"    Monthly min: {params.get('_min_monthly')}%")

print(f"\nDone! Generated {len(TARGETS)} V7 strategy files")
