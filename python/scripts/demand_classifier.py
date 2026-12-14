
import json
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    average_precision_score,
    precision_score,
    recall_score,
)

# --------------------------------------------------
# 1. Load evaluation data
# --------------------------------------------------
input_path = Path("python/data/processed/demand_model_evaluation.csv")
output_dir = Path("python/data/processed")
output_dir.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(input_path, parse_dates=["order_date"])
df = df.sort_values("order_date").reset_index(drop=True)

# Use only historical features available in this file.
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
missing = [column for column in required if column not in df.columns]

if missing:
    raise ValueError(
        f"Missing columns in evaluation CSV: {missing}. "
        "Regenerate demand_model_evaluation.csv using the updated "
        "product_demand_prediction.py script."
    )

df["has_demand"] = (df["units_sold"] > 0).astype(int)

# Remove rows with missing feature values.
df = df.dropna(subset=features + ["has_demand"]).copy()

if df["has_demand"].nunique() < 2:
    raise ValueError("Dataset must contain both zero-demand and demand rows.")

# --------------------------------------------------
# 2. Chronological train/test split
# --------------------------------------------------
dates = np.sort(df["order_date"].unique())

if len(dates) < 2:
    raise ValueError("Not enough unique dates for a chronological split.")

split_index = int(len(dates) * 0.8)
split_index = min(max(split_index, 1), len(dates) - 1)
split_date = pd.Timestamp(dates[split_index])

train = df[df["order_date"] < split_date].copy()
test = df[df["order_date"] >= split_date].copy()

X_train = train[features]
y_train = train["has_demand"]
X_test = test[features]
y_test = test["has_demand"]

if y_train.nunique() < 2:
    raise ValueError("Training data must contain both target classes.")

# --------------------------------------------------
# 3. Baseline classifier
# --------------------------------------------------
baseline = DummyClassifier(strategy="most_frequent")
baseline.fit(X_train, y_train)

baseline_predictions = baseline.predict(X_test)
baseline_probabilities = baseline.predict_proba(X_test)[:, 1]

# --------------------------------------------------
# 4. Train demand classifier
# --------------------------------------------------
model = RandomForestClassifier(
    n_estimators=100,
    max_depth=12,
    min_samples_leaf=5,
    class_weight="balanced",
    random_state=42,
    n_jobs=2,
)

model.fit(X_train, y_train)

predictions = model.predict(X_test)
probabilities = model.predict_proba(X_test)[:, 1]

# --------------------------------------------------
# 5. Evaluate
# --------------------------------------------------
print("\n--- Demand Classification Evaluation ---")
print(f"Train rows: {len(train):,}")
print(f"Test rows: {len(test):,}")
print(f"Test starts: {split_date.date()}")

print("\nTest demand distribution:")
print(y_test.value_counts().rename(index={0: "No demand", 1: "Demand"}))

print("\nBaseline classifier report:")
print(classification_report(
    y_test,
    baseline_predictions,
    labels=[0, 1],
    target_names=["No demand", "Demand"],
    zero_division=0,
))

print("Baseline confusion matrix:")
print(confusion_matrix(y_test, baseline_predictions, labels=[0, 1]))

print("\nRandom Forest classifier report:")
print(classification_report(
    y_test,
    predictions,
    labels=[0, 1],
    target_names=["No demand", "Demand"],
    zero_division=0,
))

print("Random Forest confusion matrix:")
print(confusion_matrix(y_test, predictions, labels=[0, 1]))

if y_test.nunique() == 2:
    print(
        "\nBaseline average precision:",
        round(average_precision_score(y_test, baseline_probabilities), 4),
    )
    print(
        "Random Forest average precision:",
        round(average_precision_score(y_test, probabilities), 4),
    )

# --------------------------------------------------
# 6. Save test predictions and model
# --------------------------------------------------
results = test[
    ["product_id", "order_date", "units_sold"]
].copy()

results["actual_has_demand"] = y_test.to_numpy()
results["predicted_has_demand"] = predictions
results["demand_probability"] = probabilities
results["baseline_prediction"] = baseline_predictions

results.to_csv(
    output_dir / "demand_classification_evaluation.csv",
    index=False,
)

model_dir = Path("python/models")
model_dir.mkdir(parents=True, exist_ok=True)

from joblib import dump

dump(model, model_dir / "demand_classifier.joblib")

metadata = {
    "model": "RandomForestClassifier",
    "features": features,
    "target": "has_demand",
    "split_date": str(split_date.date()),
    "train_rows": int(len(train)),
    "test_rows": int(len(test)),
}

with open(
    output_dir / "demand_classifier_metadata.json",
    "w",
    encoding="utf-8",
) as file:
    json.dump(metadata, file, indent=2)

print("\nSaved:")
print(output_dir / "demand_classification_evaluation.csv")
print(output_dir / "demand_classifier_metadata.json")
print(model_dir / "demand_classifier.joblib")
print("\nDemand classification completed.")
