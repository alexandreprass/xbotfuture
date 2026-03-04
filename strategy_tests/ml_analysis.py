"""Quick analysis of ML prediction quality in the cache."""
import os, numpy as np, pandas as pd

CACHE_DIR = r"C:\freqtrade-bot\user_data\strategies\prediction_cache"

all_data = []
for f in sorted(os.listdir(CACHE_DIR)):
    if f.endswith(".pkl"):
        df = pd.read_pickle(os.path.join(CACHE_DIR, f))
        df["pair"] = f.replace(".pkl", "")
        all_data.append(df)

combined = pd.concat(all_data, ignore_index=True)
valid = combined[combined["do_predict"] == 1].copy()

print(f"=== ML PREDICTION QUALITY ANALYSIS ===")
print(f"Total candles: {len(combined)}, Valid predictions: {len(valid)}, Pairs: {combined['pair'].nunique()}")
print(f"\n--- ML Prediction Distribution ---")
print(f"Mean: {valid['ml_pred'].mean():.6f}, Std: {valid['ml_pred'].std():.6f}")
print(f"Min: {valid['ml_pred'].min():.6f}, Max: {valid['ml_pred'].max():.6f}")

for q in [0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99]:
    print(f"  {q*100:5.1f}%: {valid['ml_pred'].quantile(q):.6f}")

for thresh in [0.005, 0.008, 0.01, 0.015, 0.02]:
    sl = (valid["ml_pred"] > thresh).sum()
    ss = (valid["ml_pred"] < -thresh).sum()
    print(f"ML>{thresh:.3f}: {sl} longs ({100*sl/len(valid):.1f}%) | ML<-{thresh:.3f}: {ss} shorts ({100*ss/len(valid):.1f}%)")

# Compute actual future returns
for pk in combined["pair"].unique():
    mask = combined["pair"] == pk
    combined.loc[mask, "actual_12"] = combined.loc[mask, "close"].shift(-12) / combined.loc[mask, "close"] - 1

valid = combined[(combined["do_predict"] == 1)].dropna(subset=["actual_12"]).copy()
print(f"\n--- ML ACCURACY (vs 12-candle actual) ---")
correct = ((valid["ml_pred"] > 0) & (valid["actual_12"] > 0)) | ((valid["ml_pred"] < 0) & (valid["actual_12"] < 0))
print(f"Direction accuracy (all): {100*correct.mean():.1f}%")

for thresh in [0.005, 0.008, 0.01, 0.015, 0.02]:
    sl = valid[valid["ml_pred"] > thresh]
    ss = valid[valid["ml_pred"] < -thresh]
    if len(sl) > 0:
        print(f"  Long ML>{thresh:.3f} ({len(sl):5d}): dir_acc={100*(sl['actual_12']>0).mean():.1f}% avg_ret={100*sl['actual_12'].mean():.3f}%")
    if len(ss) > 0:
        print(f"  Short ML<-{thresh:.3f} ({len(ss):5d}): dir_acc={100*(ss['actual_12']<0).mean():.1f}% avg_ret={100*(-ss['actual_12']).mean():.3f}%")

print(f"\n--- ENTRY SCORE + ML ACCURACY ---")
for ms in [7, 8, 9]:
    for thresh in [0.005, 0.01]:
        le = valid[(valid["long_score"] >= ms) & (valid["ml_pred"] > thresh)]
        se = valid[(valid["short_score"] >= ms) & (valid["ml_pred"] < -thresh)]
        if len(le) + len(se) > 0:
            lw = (le["actual_12"] > 0).sum() if len(le) > 0 else 0
            sw = (se["actual_12"] < 0).sum() if len(se) > 0 else 0
            tot = len(le) + len(se)
            wr = 100 * (lw + sw) / tot
            alr = 100 * le["actual_12"].mean() if len(le) > 0 else 0
            asr = 100 * (-se["actual_12"]).mean() if len(se) > 0 else 0
            print(f"  Score>={ms} ML>{thresh:.3f}: {tot:5d} entries | WR: {wr:.1f}% | avg_long: {alr:.3f}% | avg_short: {asr:.3f}%")

# Theoretical max with perfect prediction
print(f"\n--- THEORETICAL MAX (PERFECT ENTRIES) ---")
pl = valid[(valid["long_score"] >= 8) & (valid["actual_12"] > 0.001)]
ps = valid[(valid["short_score"] >= 8) & (valid["actual_12"] < -0.001)]
print(f"Perfect longs: {len(pl)} (avg: {100*pl['actual_12'].mean():.3f}%)")
print(f"Perfect shorts: {len(ps)} (avg: {100*(-ps['actual_12']).mean():.3f}%)")
total_p = len(pl) + len(ps)
avg_r = (pl["actual_12"].sum() + (-ps["actual_12"]).sum()) / max(total_p, 1)
for lev in [3, 5, 7, 10]:
    w = 10000
    for _ in range(total_p):
        w += w * 0.01 * lev * avg_r - w * 0.01 * lev * 0.0008  # fees
    print(f"  {lev}x lev, {total_p} perfect trades: ${w:.0f} ({100*(w/10000-1):.1f}%)")
