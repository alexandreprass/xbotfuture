"""
Strategy Generator - Creates HFTBrain variants with different parameters.
Each variant is a copy of HFTBrain with specific parameter values set.
"""
import json
import os
import re
import random
import sys

STRATEGIES_DIR = os.path.join(os.path.dirname(__file__), "..", "user_data", "strategies")
DELEGATION_FILE = os.path.join(os.path.dirname(__file__), "delegation.json")
RESULTS_FILE = os.path.join(os.path.dirname(__file__), "results", "test_results.md")

# Parameter space for optimization
# Round 2: Narrowed ranges based on Round 1 analysis
# Best performers had: high entry score, moderate ML, conservative leverage
PARAM_SPACE = {
    "ENTRY_SCORE_MIN": {"min": 7, "max": 9, "type": "int"},
    "ML_CONFIDENCE": {"min": 0.8, "max": 1.5, "step": 0.1, "type": "float"},
    "TP_TREND": {"min": 0.018, "max": 0.035, "step": 0.002, "type": "float"},
    "TP_RANGE": {"min": 0.010, "max": 0.020, "step": 0.002, "type": "float"},
    "TP_VOLATILE": {"min": 0.025, "max": 0.040, "step": 0.005, "type": "float"},
    "SL_TREND": {"min": -0.028, "max": -0.020, "step": 0.002, "type": "float"},
    "SL_RANGE": {"min": -0.023, "max": -0.015, "step": 0.002, "type": "float"},
    "SL_VOLATILE": {"min": -0.035, "max": -0.025, "step": 0.005, "type": "float"},
    "ADX_TREND": {"min": 25, "max": 32, "type": "int"},
    "BB_WIDTH_RANGE": {"min": 0.015, "max": 0.030, "step": 0.005, "type": "float"},
    "VOL_SPIKE": {"min": 2.0, "max": 2.8, "step": 0.1, "type": "float"},
    "LEVERAGE": {"min": 2, "max": 3, "type": "int"},
    "MAX_HOLD_CANDLES": {"min": 80, "max": 144, "type": "int"},
    "MIN_HOLD_CANDLES": {"min": 6, "max": 12, "type": "int"},
    "TRAIL_TRIGGER": {"min": 0.006, "max": 0.012, "step": 0.001, "type": "float"},
    "TRAIL_OFFSET": {"min": 0.004, "max": 0.008, "step": 0.001, "type": "float"},
}


def sample_params(seed=None):
    """Generate a random parameter set."""
    if seed is not None:
        random.seed(seed)
    params = {}
    for name, spec in PARAM_SPACE.items():
        if spec["type"] == "int":
            params[name] = random.randint(spec["min"], spec["max"])
        else:
            step = spec.get("step", 0.001)
            steps = int((spec["max"] - spec["min"]) / step)
            params[name] = round(spec["min"] + random.randint(0, steps) * step, 3)
    # Enforce constraints
    params["TP_VOLATILE"] = max(params["TP_VOLATILE"], params["TP_TREND"])
    params["TP_TREND"] = max(params["TP_TREND"], params["TP_RANGE"])
    params["SL_VOLATILE"] = min(params["SL_VOLATILE"], params["SL_TREND"])
    params["SL_TREND"] = min(params["SL_TREND"], params["SL_RANGE"])
    return params


def generate_strategy(version: int, params: dict) -> str:
    """Generate a strategy file by reading HFTBrain.py and replacing defaults."""
    base_path = os.path.join(STRATEGIES_DIR, "HFTBrain.py")
    with open(base_path, "r", encoding="utf-8") as f:
        content = f.read()

    class_name = f"HFTBrain_v{version}"
    content = content.replace("class HFTBrain(IStrategy):", f"class {class_name}(IStrategy):")

    # Replace default values in Parameter declarations
    param_map = {
        "ENTRY_SCORE_MIN": ("default=", ", space"),
        "ML_CONFIDENCE": ("default=", ", decimals"),
        "TP_TREND": ("default=", ", decimals"),
        "TP_RANGE": ("default=", ", decimals"),
        "TP_VOLATILE": ("default=", ", decimals"),
        "SL_TREND": ("default=", ", decimals"),
        "SL_RANGE": ("default=", ", decimals"),
        "SL_VOLATILE": ("default=", ", decimals"),
        "ADX_TREND": ("default=", ", space"),
        "BB_WIDTH_RANGE": ("default=", ", decimals"),
        "VOL_SPIKE": ("default=", ", decimals"),
        "LEVERAGE": ("default=", ", space"),
        "MAX_HOLD_CANDLES": ("default=", ", space"),
        "MIN_HOLD_CANDLES": ("default=", ", space"),
        "TRAIL_TRIGGER": ("default=", ", decimals"),
        "TRAIL_OFFSET": ("default=", ", decimals"),
    }

    for param_name, (before, after) in param_map.items():
        if param_name in params:
            val = params[param_name]
            pattern = rf'({param_name}\s*=\s*\w+Parameter\([^)]*){before}[\d.\-]+({after})'
            replacement = rf'\g<1>{before}{val}\g<2>'
            content = re.sub(pattern, replacement, content)

    out_path = os.path.join(STRATEGIES_DIR, f"{class_name}.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)

    return class_name


def generate_batch(start_version: int, count: int, strategy_type="random") -> list:
    """Generate a batch of strategies and return their names + params."""
    strategies = []
    for i in range(count):
        v = start_version + i
        params = sample_params(seed=v * 137 + 42)
        name = generate_strategy(v, params)
        strategies.append({"version": v, "name": name, "params": params})
    return strategies


def create_delegation(agent_id: int, strategies: list, config_path: str, timerange: str):
    """Add a delegation task to the delegation file."""
    if os.path.exists(DELEGATION_FILE):
        with open(DELEGATION_FILE, "r") as f:
            delegation = json.load(f)
    else:
        delegation = {"round": 1, "agents": {}}

    delegation["agents"][str(agent_id)] = {
        "status": "pending",
        "strategies": [s["name"] for s in strategies],
        "params": {s["name"]: s["params"] for s in strategies},
        "config": config_path,
        "timerange": timerange,
        "results": []
    }

    with open(DELEGATION_FILE, "w") as f:
        json.dump(delegation, f, indent=2)


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    start = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    batch = generate_batch(start, count)
    print(f"Generated {len(batch)} strategies: {[s['name'] for s in batch]}")
    for s in batch:
        print(f"  {s['name']}: {json.dumps(s['params'], indent=2)}")
