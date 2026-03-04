"""Extract parameters from all combos that scored 15%+ in fast evaluators."""
import random, json, os, sys

# V3 param space and sampling
V3_SPACE = {
    "ENTRY_SCORE_MIN": {"min": 7, "max": 9, "type": "int"},
    "ML_CONFIDENCE": {"min": 0.4, "max": 1.0, "step": 0.1, "type": "float"},
    "VOL_FILTER": {"min": 0.7, "max": 1.2, "step": 0.1, "type": "float"},
    "LONG_ONLY": {"min": 0, "max": 1, "type": "int"},
    "TP_TREND": {"min": 0.015, "max": 0.050, "step": 0.005, "type": "float"},
    "TP_RANGE": {"min": 0.010, "max": 0.025, "step": 0.005, "type": "float"},
    "TP_VOLATILE": {"min": 0.025, "max": 0.080, "step": 0.005, "type": "float"},
    "SL_TREND": {"min": -0.020, "max": -0.010, "step": 0.002, "type": "float"},
    "SL_RANGE": {"min": -0.015, "max": -0.006, "step": 0.002, "type": "float"},
    "SL_VOLATILE": {"min": -0.028, "max": -0.014, "step": 0.002, "type": "float"},
    "ADX_TREND": {"min": 22, "max": 30, "type": "int"},
    "BB_WIDTH_RANGE": {"min": 0.015, "max": 0.035, "step": 0.005, "type": "float"},
    "VOL_SPIKE": {"min": 2.0, "max": 3.0, "step": 0.2, "type": "float"},
    "LEVERAGE_BASE": {"min": 3, "max": 8, "type": "int"},
    "LEVERAGE_MAX": {"min": 7, "max": 15, "type": "int"},
    "LEVERAGE_SCALE": {"min": 0, "max": 1, "type": "int"},
    "MAX_HOLD_CANDLES": {"min": 48, "max": 144, "type": "int"},
    "MIN_HOLD_CANDLES": {"min": 3, "max": 8, "type": "int"},
    "TRAIL_TRIGGER": {"min": 0.004, "max": 0.015, "step": 0.001, "type": "float"},
    "TRAIL_OFFSET": {"min": 0.002, "max": 0.006, "step": 0.001, "type": "float"},
    "MAX_PER_PAIR": {"min": 1, "max": 3, "type": "int"},
    "PARTIAL_TP_PCT": {"min": 0, "max": 80, "type": "int"},
}

V4_SPACE = {
    "ENTRY_SCORE_MIN": {"min": 7, "max": 9, "type": "int"},
    "ML_CONFIDENCE": {"min": 0.3, "max": 0.9, "step": 0.1, "type": "float"},
    "VOL_FILTER": {"min": 0.6, "max": 1.0, "step": 0.1, "type": "float"},
    "TP_TREND": {"min": 0.020, "max": 0.060, "step": 0.005, "type": "float"},
    "TP_RANGE": {"min": 0.012, "max": 0.030, "step": 0.002, "type": "float"},
    "TP_VOLATILE": {"min": 0.035, "max": 0.100, "step": 0.005, "type": "float"},
    "SL_TREND": {"min": -0.018, "max": -0.008, "step": 0.002, "type": "float"},
    "SL_RANGE": {"min": -0.014, "max": -0.005, "step": 0.001, "type": "float"},
    "SL_VOLATILE": {"min": -0.024, "max": -0.012, "step": 0.002, "type": "float"},
    "ADX_TREND": {"min": 22, "max": 30, "type": "int"},
    "BB_WIDTH_RANGE": {"min": 0.015, "max": 0.035, "step": 0.005, "type": "float"},
    "VOL_SPIKE": {"min": 2.0, "max": 3.0, "step": 0.2, "type": "float"},
    "LEVERAGE_BASE": {"min": 8, "max": 15, "type": "int"},
    "LEVERAGE_MAX": {"min": 12, "max": 20, "type": "int"},
    "MAX_HOLD_CANDLES": {"min": 48, "max": 120, "type": "int"},
    "MIN_HOLD_CANDLES": {"min": 3, "max": 7, "type": "int"},
    "TRAIL_TRIGGER": {"min": 0.003, "max": 0.012, "step": 0.001, "type": "float"},
    "TRAIL_OFFSET": {"min": 0.001, "max": 0.005, "step": 0.001, "type": "float"},
    "MAX_PER_PAIR": {"min": 1, "max": 3, "type": "int"},
    "PARTIAL_TP_PCT": {"min": 40, "max": 70, "type": "int"},
    "EXTENDED_TP_MULT": {"min": 15, "max": 30, "type": "int"},
}

def sample_params(space, seed):
    random.seed(seed)
    params = {}
    for name, spec in space.items():
        if spec["type"] == "int":
            params[name] = random.randint(spec["min"], spec["max"])
        else:
            step = spec.get("step", 0.001)
            steps = int(round((spec["max"] - spec["min"]) / step))
            params[name] = round(spec["min"] + random.randint(0, max(steps, 1)) * step, 4)
    params["TP_VOLATILE"] = max(params.get("TP_VOLATILE", 0), params.get("TP_TREND", 0))
    params["TP_TREND"] = max(params.get("TP_TREND", 0), params.get("TP_RANGE", 0))
    params["SL_VOLATILE"] = min(params.get("SL_VOLATILE", 0), params.get("SL_TREND", 0))
    params["SL_TREND"] = min(params.get("SL_TREND", 0), params.get("SL_RANGE", 0))
    if "LEVERAGE_MAX" in params:
        params["LEVERAGE_MAX"] = max(params["LEVERAGE_MAX"], params.get("LEVERAGE_BASE", params["LEVERAGE_MAX"]))
    if "PARTIAL_TP_PCT" in params and params["PARTIAL_TP_PCT"] > 10:
        params["PARTIAL_TP_PCT"] = (params["PARTIAL_TP_PCT"] // 10) * 10
    if "EXTENDED_TP_MULT" in params:
        params["EXTENDED_TP_MULT"] = params["EXTENDED_TP_MULT"] / 10.0
    return params

def v3_smart(seed):
    params = sample_params(V3_SPACE, seed)
    random.seed(seed + 9999)
    if random.random() < 0.7: params["LONG_ONLY"] = 1
    if random.random() < 0.6:
        params["LEVERAGE_BASE"] = random.randint(5, 8)
        params["LEVERAGE_MAX"] = random.randint(8, 15)
        params["LEVERAGE_SCALE"] = 1
    if random.random() < 0.5:
        params["TP_TREND"] = round(random.uniform(0.025, 0.050), 3)
        params["TP_RANGE"] = round(random.uniform(0.015, 0.025), 3)
        params["TP_VOLATILE"] = round(random.uniform(0.040, 0.080), 3)
    if random.random() < 0.5:
        params["SL_TREND"] = round(random.uniform(-0.016, -0.010), 3)
        params["SL_RANGE"] = round(random.uniform(-0.012, -0.006), 3)
        params["SL_VOLATILE"] = round(random.uniform(-0.022, -0.014), 3)
    if random.random() < 0.4: params["PARTIAL_TP_PCT"] = 50
    params["TP_VOLATILE"] = max(params["TP_VOLATILE"], params["TP_TREND"])
    params["TP_TREND"] = max(params["TP_TREND"], params["TP_RANGE"])
    params["SL_VOLATILE"] = min(params["SL_VOLATILE"], params["SL_TREND"])
    params["SL_TREND"] = min(params["SL_TREND"], params["SL_RANGE"])
    params["LEVERAGE_MAX"] = max(params["LEVERAGE_MAX"], params["LEVERAGE_BASE"])
    return params

# Winners: v3_30, v4_20, v4_21, v4_35, v4_16, v4_23, v4_34, v4_36, v4_15
winners = {
    # V3 winners (seed = (i + 1000) * 211 + 13, i is 0-indexed)
    "v3_30": ("v3", 29),   # +19.01%

    # V4 winners (seed = (i + 2000) * 251 + 31, i is 0-indexed)
    "v4_20": ("v4", 19),   # +25.65%
    "v4_21": ("v4", 20),   # +22.19%
    "v4_35": ("v4", 34),   # +16.95%
    "v4_16": ("v4", 15),   # +16.77%
    "v4_23": ("v4", 22),   # +16.54%
    "v4_34": ("v4", 33),   # +16.36%
    "v4_36": ("v4", 35),   # +15.49%
    "v4_15": ("v4", 14),   # +15.07%
}

print("=== EXTRACTING PARAMETERS FOR ALL 15%+ WINNERS ===\n")

all_params = {}
for name, (ver, idx) in sorted(winners.items(), key=lambda x: x[0]):
    if ver == "v3":
        seed = (idx + 1000) * 211 + 13
        if idx < 200 * 0.7:
            params = v3_smart(seed)
        else:
            params = sample_params(V3_SPACE, seed)
    else:
        seed = (idx + 2000) * 251 + 31
        params = sample_params(V4_SPACE, seed)

    all_params[name] = params
    print(f"\n--- {name} (seed={seed}) ---")
    print(json.dumps(params, indent=2))

# Save all params
out_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "winners_params.json")
with open(out_file, "w") as f:
    json.dump(all_params, f, indent=2)
print(f"\n\nAll params saved to {out_file}")
