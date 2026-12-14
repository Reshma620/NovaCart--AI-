
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score

# --------------------------------------------------
# 1. Load daily sales data from the existing evaluation file
# --------------------------------------------------
path = Path("python/data/processed/demand_model_evaluation.csv")
df = pd.read_csv(path, parse_dates=["order_date"])
df = df.sort_values(["product_id", "order_date"]).copy()

required = ["product_id", "order_date", "units_sold"]
missing = [c for c in required if c not in df.columns]

if missing:
    raise ValueError(f"Missing required columns: {missing}")

# Important: this CSV contains only evaluation-period rows,
# so these experimental features use the available rows only.
# For production, generate features from the full daily history.
df["has_demand"] = (df["units_sold"] > 0).astype(int)

group = df.groupby("product_id")["units_sold"]

# --------------------------------------------------
# 2. Create historical features without current-day leakage
# --------------------------------------------------
df["lag_1"] = group.shift(1)
df["lag_7"] = group.shift(7)
df["lag_14"] = group.shift(14)

df["rolling_mean_7"] = group.transform(
    lambda s: s.shift(1).rolling(7, min_periods=7).mean()
)
df["rolling_mean_14"] = group.transform(
    lambda s: s.shift(1).rolling(14, min_periods=14).mean()
)
df["rolling_sum_7"] = group.transform(
    lambda s: s.shift(1).rolling(7, min_periods=7).sum()
)

# Days since the previous positive-sales row.
def days_since_sale(series):
    values = series.to_numpy(dtype=float)
    result = np.full(len(values), np.nan)
    last_sale_position = None

    for i, value in enumerate(values):
        if last_sale_position is not None:
            result[i] = i - last_sale_position

        if value > 0:
            last_sale_position = i

    return pd.Series(result, index=series.index)

df["days_since_last_sale"] = (
    df.groupby("product_id")["units_sold"]
    .transform(days_since_sale)
)

df["day_of_week"] = df["order_date"].dt.dayofweek
df["month"] = df["order_date"].dt.month
df["day_of_month"] = df["order_date"].dt.day

features = [
    "product_id",
    "day_of_week",
    "month",
    "day_of_month",
    "lag_1",
    "lag_7",
    "lag_14",
    "rolling_mean_7",
    "rolling_mean_14",
    "rolling_sum_7",
    "days_since_last_sale",
]

df = df.dropna(subset=features + ["has_demand"]).copy()

# --------------------------------------------------
# 3. Chronological split
# --------------------------------------------------
dates = np.sort(df["order_date"].unique())

if len(dates) < 2:
    raise ValueError(
        "Not enough dates after feature creation. "
        "Use the full daily history to calculate lag features."
    )

split_index = int(len(dates) * 0.8)
split_index = min(max(split_index, 1), len(dates) - 1)
split_date = pd.Timestamp(dates[split_index])

train = df[df["order_date"] < split_date]
test = df[df["order_date"] >= split_date]

X_train = train[features]
y_train = train["has_demand"]
X_test = test[features]
y_test = test["has_demand"]

if y_train.nunique() < 2 or y_test.nunique() < 2:
    raise ValueError("Both train and test need zero-demand and demand rows.")

# --------------------------------------------------
# 4. Compare baseline and improved-feature classifier
# --------------------------------------------------
baseline = DummyClassifier(strategy="prior")
baseline.fit(X_train, y_train)
baseline_probs = baseline.predict_proba(X_test)[:, 1]

model = RandomForestClassifier(
    n_estimators=100,
    max_depth=12,
    min_samples_leaf=5,
    class_weight="balanced",
    random_state=42,
    n_jobs=2,
)
model.fit(X_train, y_train)
model_probs = model.predict_proba(X_test)[:, 1]

baseline_ap = average_precision_score(y_test, baseline_probs)
model_ap = average_precision_score(y_test, model_probs)

print("\n--- Demand Feature Experiment ---")
print(f"Train rows: {len(train):,}")
print(f"Test rows: {len(test):,}")
print(f"Test start: {split_date.date()}")
print(f"Actual demand rate: {y_test.mean():.2%}")
print(f"Baseline average precision: {baseline_ap:.4f}")
print(f"Improved-feature average precision: {model_ap:.4f}")

importance = pd.DataFrame({
    "feature": features,
    "importance": model.feature_importances_,
}).sort_values("importance", ascending=False)

print("\nFeature importance:")
print(importance.to_string(index=False, float_format=lambda x: f"{x:.5f}"))

out = Path("python/data/processed")
out.mkdir(parents=True, exist_ok=True)

importance.to_csv(
    out / "demand_feature_experiment_importance.csv",
    index=False,
)

print("\nSaved: python/data/processed/demand_feature_experiment_importance.csv")
print("Experiment completed.")
