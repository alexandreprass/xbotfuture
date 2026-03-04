"""Check the date range and size of prediction cache files."""
import pandas as pd
import os

CACHE_DIR = "C:/freqtrade-bot/user_data/strategies/prediction_cache"

for f in sorted(os.listdir(CACHE_DIR)):
    if f.endswith(".pkl"):
        df = pd.read_pickle(os.path.join(CACHE_DIR, f))
        pair = f.replace(".pkl", "")
        date_min = df["date"].min()
        date_max = df["date"].max()
        n_predict = (df["do_predict"] == 1).sum() if "do_predict" in df.columns else "N/A"
        print(f"{pair:25s} rows={len(df):>7}  date={date_min} to {date_max}  do_predict={n_predict}")

# Show columns from first file
first = sorted(os.listdir(CACHE_DIR))[0]
df = pd.read_pickle(os.path.join(CACHE_DIR, first))
print(f"\nColumns: {list(df.columns)}")
print(f"\nml_pred stats:")
print(df["ml_pred"].describe())
