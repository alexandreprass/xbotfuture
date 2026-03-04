"""
Generate TOP 10 production-ready strategies.
All SHORT-ONLY, tested with 6-month FreqAI walk-forward backtesting.
"""
import os, re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRATEGIES_DIR = os.path.join(BASE_DIR, "user_data", "strategies")
SOURCE_FILE = os.path.join(STRATEGIES_DIR, "HFTBrain_v6_1212.py")
PROD_DIR = os.path.join(STRATEGIES_DIR, "production")

# TOP 10 PRODUCTION STRATEGIES
# Sorted by weighted score (return * 0.5 + PF * 20 + sharpe * 0.2 + WR * 0.1)
PRODUCTION = {
    # === AGGRESSIVE (10%+ monthly, score=6 entries) ===
    "PROD_01_V3": {
        "desc": "BEST TOTAL: +74.63% (12.44%/mo) PF=1.16 Sharpe=29.5",
        "SHORT_SCORE_MIN": 6, "SL_TREND": -0.018, "SL_RANGE": -0.009,
        "SL_VOLATILE": -0.018, "LEVERAGE_BASE": 24, "LEVERAGE_MAX": 28,
    },
    "PROD_02_V2": {
        "desc": "BEST RISK-ADJ: +73.20% (12.20%/mo) PF=1.18 Sharpe=32.0",
        "SHORT_SCORE_MIN": 6, "SL_TREND": -0.015, "SL_RANGE": -0.008,
        "SL_VOLATILE": -0.015, "LEVERAGE_BASE": 22, "LEVERAGE_MAX": 25,
    },
    "PROD_03_T2": {
        "desc": "WIDE TP: +71.93% (11.99%/mo) PF=1.17 Sharpe=31.6",
        "SHORT_SCORE_MIN": 6, "TP_TREND": 0.06, "TP_VOLATILE": 0.12,
        "SL_TREND": -0.02, "SL_RANGE": -0.01, "SL_VOLATILE": -0.02,
        "LEVERAGE_BASE": 22, "LEVERAGE_MAX": 25,
    },
    "PROD_04_V1": {
        "desc": "HIGHEST SHARPE: +68.56% (11.43%/mo) PF=1.19 Sharpe=33.9",
        "SHORT_SCORE_MIN": 6, "SL_TREND": -0.015, "SL_RANGE": -0.008,
        "SL_VOLATILE": -0.015, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
    },
    "PROD_05_R1": {
        "desc": "CLEANEST: +66.54% (11.09%/mo) PF=1.18 Sharpe=33.1",
        "SHORT_SCORE_MIN": 6, "SL_TREND": -0.02, "SL_RANGE": -0.01,
        "SL_VOLATILE": -0.02, "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
    },
    # === SAFE (PF >= 1.21, score=7 entries) ===
    "PROD_06_M3": {
        "desc": "SAFEST HIGH PF: +46.69% (7.78%/mo) PF=1.25 Sharpe=23.5",
        "SL_TREND": -0.02, "SL_RANGE": -0.01, "SL_VOLATILE": -0.02,
        "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
    },
    "PROD_07_S3": {
        "desc": "HIGHEST WR: +53.74% (8.96%/mo) PF=1.21 WR=44.0%",
        "SL_TREND": -0.02, "SL_RANGE": -0.01, "SL_VOLATILE": -0.02,
        "LEVERAGE_BASE": 25, "LEVERAGE_MAX": 30,
    },
    "PROD_08_U1": {
        "desc": "TIGHT SL SAFE: +48.97% (8.16%/mo) PF=1.23 Sharpe=21.8",
        "SL_TREND": -0.015, "SL_RANGE": -0.008, "SL_VOLATILE": -0.015,
        "LEVERAGE_BASE": 22, "LEVERAGE_MAX": 25,
    },
    "PROD_09_Q1": {
        "desc": "WIDE TP SAFE: +44.40% (7.40%/mo) PF=1.24 Sharpe=22.3",
        "TP_TREND": 0.06, "TP_VOLATILE": 0.12,
        "LEVERAGE_BASE": 20, "LEVERAGE_MAX": 22,
    },
    "PROD_10_M1": {
        "desc": "MOST CONSERVATIVE: +35.29% (5.88%/mo) PF=1.25 Sharpe=23.4",
        # Uses all base defaults (H2 base) - no extra changes
    },
}

# Base params (H2 winner from Round 2 = C1 from Round 1 with tight SL)
BASE_DEFAULTS = {
    "ENTRY_SCORE_MIN": 9,
    "ML_CONFIDENCE": 0.3,
    "VOL_FILTER": 0.8,
    "SHORT_SCORE_MIN": 7,
    "TP_TREND": 0.045,
    "TP_RANGE": 0.03,
    "TP_VOLATILE": 0.09,
    "SL_TREND": -0.025,
    "SL_RANGE": -0.012,
    "SL_VOLATILE": -0.025,
    "ADX_TREND": 21,
    "BB_WIDTH_RANGE": 0.035,
    "VOL_SPIKE": 1.6,
    "LEVERAGE_BASE": 16,
    "LEVERAGE_MAX": 17,
    "MAX_HOLD_CANDLES": 36,
    "MIN_HOLD_CANDLES": 7,
    "BREAKEVEN_MODE": 2,
    "PARTIAL_TP_PCT": 0.5,
    "EXTENDED_TP_MULT": 2.0,
    "BTC_FILTER": 2,
}


def generate_strategy(name, overrides):
    """Generate a production strategy file."""
    with open(SOURCE_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    # Merge base + overrides
    params = {**BASE_DEFAULTS, **{k: v for k, v in overrides.items() if k != "desc"}}

    # Rename class
    class_name = f"HFTBrain_{name}"
    content = content.replace("class HFTBrain_v6_1212(IStrategy):", f"class {class_name}(IStrategy):")

    # ALL production strategies are SHORT-ONLY
    content = content.replace(
        '(dataframe["long_score"] >= min_score) &',
        '(False) &  # LONG DISABLED - shorts only\n            (dataframe["long_score"] >= min_score) &'
    )

    # Update docstring
    desc = overrides.get("desc", "")
    content = content.replace(
        '"""',
        f'"""\n{class_name} - PRODUCTION SHORT-ONLY\n{desc}\n',
        1
    )

    # Apply all parameter changes
    param_patterns = {
        "ENTRY_SCORE_MIN": r"(ENTRY_SCORE_MIN\s*=\s*IntParameter\([^)]*default=)\d+",
        "ML_CONFIDENCE": r"(ML_CONFIDENCE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "VOL_FILTER": r"(VOL_FILTER\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "SHORT_SCORE_MIN": r"(SHORT_SCORE_MIN\s*=\s*IntParameter\([^)]*default=)\d+",
        "TP_TREND": r"(TP_TREND\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "TP_RANGE": r"(TP_RANGE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "TP_VOLATILE": r"(TP_VOLATILE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "SL_TREND": r"(SL_TREND\s*=\s*DecimalParameter\([^)]*default=)[\d.\-]+",
        "SL_RANGE": r"(SL_RANGE\s*=\s*DecimalParameter\([^)]*default=)[\d.\-]+",
        "SL_VOLATILE": r"(SL_VOLATILE\s*=\s*DecimalParameter\([^)]*default=)[\d.\-]+",
        "ADX_TREND": r"(ADX_TREND\s*=\s*IntParameter\([^)]*default=)\d+",
        "BB_WIDTH_RANGE": r"(BB_WIDTH_RANGE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "VOL_SPIKE": r"(VOL_SPIKE\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "LEVERAGE_BASE": r"(LEVERAGE_BASE\s*=\s*IntParameter\([^)]*default=)\d+",
        "LEVERAGE_MAX": r"(LEVERAGE_MAX\s*=\s*IntParameter\([^)]*default=)\d+",
        "MAX_HOLD_CANDLES": r"(MAX_HOLD_CANDLES\s*=\s*IntParameter\([^)]*default=)\d+",
        "MIN_HOLD_CANDLES": r"(MIN_HOLD_CANDLES\s*=\s*IntParameter\([^)]*default=)\d+",
        "BREAKEVEN_MODE": r"(BREAKEVEN_MODE\s*=\s*IntParameter\([^)]*default=)\d+",
        "PARTIAL_TP_PCT": r"(PARTIAL_TP_PCT\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "EXTENDED_TP_MULT": r"(EXTENDED_TP_MULT\s*=\s*DecimalParameter\([^)]*default=)[\d.]+",
        "BTC_FILTER": r"(BTC_FILTER\s*=\s*IntParameter\([^)]*default=)\d+",
    }

    for param_name, pattern in param_patterns.items():
        if param_name in params:
            content = re.sub(pattern, rf"\g<1>{params[param_name]}", content)

    out_path = os.path.join(PROD_DIR, f"{class_name}.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)
    return class_name, out_path


def main():
    os.makedirs(PROD_DIR, exist_ok=True)

    print("=" * 70)
    print("  GENERATING TOP 10 PRODUCTION STRATEGIES")
    print("  All SHORT-ONLY, 6-month FreqAI validated")
    print("=" * 70)

    for name, overrides in PRODUCTION.items():
        class_name, path = generate_strategy(name, overrides)
        desc = overrides.get("desc", "")
        print(f"  [OK] {class_name}")
        print(f"       {desc}")
        print(f"       -> {path}")

    print(f"\n  All {len(PRODUCTION)} strategies generated in: {PROD_DIR}")
    print("\n  To run in production:")
    print("  freqtrade trade --config config_hft.json --strategy HFTBrain_PROD_01_V3 --freqaimodel LightGBMRegressor")


if __name__ == "__main__":
    main()
