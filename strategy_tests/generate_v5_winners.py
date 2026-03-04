"""Generate HFTBrain_v5 strategy variants from fast eval winners."""
import json, os, re

WINNERS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "v5_winners_params.json")
BASE_STRATEGY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "user_data", "strategies", "HFTBrain_v5.py")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "user_data", "strategies")

# Map fast eval param names to strategy Parameter defaults
PARAM_MAP = {
    "ENTRY_SCORE_MIN": ("IntParameter", int),
    "ML_CONFIDENCE": ("DecimalParameter", float),
    "VOL_FILTER": ("DecimalParameter", float),
    "TP_TREND": ("DecimalParameter", float),
    "TP_RANGE": ("DecimalParameter", float),
    "TP_VOLATILE": ("DecimalParameter", float),
    "SL_TREND": ("DecimalParameter", float),
    "SL_RANGE": ("DecimalParameter", float),
    "SL_VOLATILE": ("DecimalParameter", float),
    "ADX_TREND": ("IntParameter", int),
    "BB_WIDTH_RANGE": ("DecimalParameter", float),
    "VOL_SPIKE": ("DecimalParameter", float),
    "LEVERAGE_BASE": ("IntParameter", int),
    "LEVERAGE_MAX": ("IntParameter", int),
    "MAX_HOLD_CANDLES": ("IntParameter", int),
    "MIN_HOLD_CANDLES": ("IntParameter", int),
    "BREAKEVEN_TRIGGER": ("DecimalParameter", float),
    "BREAKEVEN_OFFSET": ("DecimalParameter", float),
    "PARTIAL_TP_PCT": ("DecimalParameter", float),  # Strategy uses 0.3-0.8, fast eval uses 30-80
    "EXTENDED_TP_MULT": ("DecimalParameter", float),  # Strategy uses 1.5-3.5, fast eval uses 15-35
}


def generate_strategy(version_name, params, base_code):
    """Generate a strategy file with fixed parameters from fast eval."""
    code = base_code

    # Rename class
    class_name = f"HFTBrain_{version_name}"
    code = code.replace("class HFTBrain_v5(IStrategy):", f"class {class_name}(IStrategy):")

    # Replace each parameter default
    for param_name, (param_type, cast_fn) in PARAM_MAP.items():
        val = params.get(param_name)
        if val is None:
            continue

        # Convert fast eval scale to strategy scale
        if param_name == "PARTIAL_TP_PCT":
            val = val / 100.0  # 60 -> 0.6
        elif param_name == "EXTENDED_TP_MULT":
            val = val / 10.0   # 25 -> 2.5

        # Find and replace the default value in the Parameter declaration
        # Pattern: PARAM_NAME = XXXParameter(..., default=YYY, ...)
        pattern = rf'({param_name}\s*=\s*{param_type}\([^)]*default=)[^,\)]+([,\)])'
        if param_type == "IntParameter":
            replacement = rf'\g<1>{int(val)}\2'
        else:
            replacement = rf'\g<1>{float(val)}\2'
        code = re.sub(pattern, replacement, code)

    # Also update LEVERAGE_MAX range to allow higher values (fast eval goes to 12)
    code = code.replace(
        'LEVERAGE_MAX = IntParameter(4, 10,',
        'LEVERAGE_MAX = IntParameter(4, 12,'
    )
    # And LEVERAGE_BASE range
    code = code.replace(
        'LEVERAGE_BASE = IntParameter(2, 5,',
        'LEVERAGE_BASE = IntParameter(2, 7,'
    )
    # BREAKEVEN_TRIGGER max
    code = code.replace(
        'BREAKEVEN_TRIGGER = DecimalParameter(0.005, 0.020,',
        'BREAKEVEN_TRIGGER = DecimalParameter(0.005, 0.025,'
    )

    return code, class_name


def main():
    with open(WINNERS_FILE, encoding="utf-8") as f:
        winners = json.load(f)

    with open(BASE_STRATEGY, encoding="utf-8") as f:
        base_code = f.read()

    # Generate top 5
    top_versions = list(winners.keys())[:5]

    generated = []
    for version in top_versions:
        params = winners[version]
        code, class_name = generate_strategy(version, params, base_code)

        filename = f"{class_name}.py"
        filepath = os.path.join(OUTPUT_DIR, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(code)

        generated.append((version, class_name, filepath))
        print(f"Generated: {class_name} -> {filename}")
        print(f"  Params: TP_TREND={params['TP_TREND']}, SL_TREND={params['SL_TREND']}, "
              f"LEV={params['LEVERAGE_BASE']}-{params['LEVERAGE_MAX']}x, "
              f"BE={params['BREAKEVEN_TRIGGER']}")

    print(f"\n{len(generated)} strategies generated in {OUTPUT_DIR}")
    return generated


if __name__ == "__main__":
    main()
