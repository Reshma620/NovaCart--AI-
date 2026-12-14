
from pathlib import Path

import pandas as pd

from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import average_precision_score, classification_report
from sklearn.model_selection import train_test_split

# 1. Load evaluation dataset
path = Path("python/data/processed/demand_model_evaluation.csv")
df = pd.read_csv(path, parse_dates=["order_date"])
df = df.sort_values("order_date").reset_index(drop=True)

# 2. Select historical features
features = [
    "product_id",
    "day_of_week",
    "month",
    "day_of_month",
    "lag_1",
    "lag_7",
    "rolling_mean_7",
]

required = features + ["units_sold", "order_date"]
missing = [col for col in required if col not in df.columns]

if missing:
    raise ValueError(f"Missing columns: {missing}")

df = df.dropna(subset=features + ["units_sold"]).copy()
df["has_demand"] = (df["units_sold"] > 0).astype(int)

# 3. Chronological split
dates = sorted(df["order_date"].unique())
split_index = int(len(dates) * 0.8)
split_index = min(max(split_index, 1), len(dates) - 1)
split_date = pd.Timestamp(dates[split_index])

train = df[df["order_date"] < split_date].copy()
test = df[df["order_date"] >= split_date].copy()

X_train = train[features]
y_train = train["has_demand"]
X_test = test[features]
y_test = test["has_demand"]

# 4. Baseline and classifier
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
probabilities = model.predict_proba(X_test)[:, 1]

print("\n--- Feature Analysis ---")
print(f"Train rows: {len(train):,}")
print(f"Test rows: {len(test):,}")
print(f"Test start date: {split_date.date()}")
print(f"Actual demand rate: {y_test.mean():.2%}")

print("\nAverage precision:")
print(f"Prior baseline: {average_precision_score(y_test, baseline_probs):.4f}")
print(f"Random Forest:  {average_precision_score(y_test, probabilities):.4f}")

# 5. Inspect feature importance
importance = permutation_importance(
    model,
    X_test,
    y_test,
    scoring="average_precision",
    n_repeats=3,
    random_state=42,
    n_jobs=2,
)

importance_df = pd.DataFrame({
    "feature": features,
    "importance_mean": importance.importances_mean,
    "importance_std": importance.importances_std,
}).sort_values("importance_mean", ascending=False)

print("\nPermutation importance (average precision):")
print(importance_df.to_string(index=False, float_format=lambda x: f"{x:.5f}"))

# 6. Save analysis
out = Path("python/data/processed")
out.mkdir(parents=True, exist_ok=True)

importance_df.to_csv(
    out / "demand_feature_importance.csv",
    index=False,
)

print("\nSaved: python/data/processed/demand_feature_importance.csv")
print("\nFeature analysis completed.")
