"""Quick check of 6-month prediction cache quality."""
import pandas as pd
import os

CACHE_DIR = "C:/freqtrade-bot/user_data/strategies/prediction_cache"

total_rows = 0
total_predict = 0
print(f"{'Pair':25s} {'Rows':>7} {'Predict':>8} {'Date Range':40s} {'ML mean':>10} {'ML std':>10}")
print("-" * 105)

for f in sorted(os.listdir(CACHE_DIR)):
    if not f.endswith(".pkl"):
        continue
    df = pd.read_pickle(os.path.join(CACHE_DIR, f))
    pair = f.replace(".pkl", "")
    pred_mask = df["do_predict"] == 1
    n_pred = pred_mask.sum()
    ml_mean = df.loc[pred_mask, "ml_pred"].mean() if n_pred > 0 else 0
    ml_std = df.loc[pred_mask, "ml_pred"].std() if n_pred > 0 else 0
    date_min = df["date"].min()
    date_max = df["date"].max()
    total_rows += len(df)
    total_predict += n_pred
    print(f"{pair:25s} {len(df):>7} {n_pred:>8} {str(date_min)[:19]} to {str(date_max)[:19]} {ml_mean:>+10.5f} {ml_std:>10.5f}")

print(f"\nTOTAL: {total_rows:,} rows, {total_predict:,} with predictions ({100*total_predict/total_rows:.1f}%)")
print(f"Months covered: {(df['date'].max() - df['date'].min()).days / 30:.1f}")

# Check long_score distribution
print(f"\nLong score distribution (across all pairs, do_predict=1 only):")
all_scores = []
for f in sorted(os.listdir(CACHE_DIR)):
    if not f.endswith(".pkl"):
        continue
    df = pd.read_pickle(os.path.join(CACHE_DIR, f))
    scores = df.loc[df["do_predict"] == 1, "long_score"]
    all_scores.extend(scores.tolist())

import numpy as np
scores_arr = np.array(all_scores)
for threshold in [5, 6, 7, 8, 9]:
    count = (scores_arr >= threshold).sum()
    pct = 100 * count / len(scores_arr)
    print(f"  Score >= {threshold}: {count:>8} ({pct:.1f}%)")
