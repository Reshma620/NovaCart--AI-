
from pathlib import Path
import json
import joblib
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    classification_report,
    average_precision_score,
    precision_recall_curve,
)

# --------------------------------------------------
# 1. Paths
# --------------------------------------------------
ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = (
    ROOT / "python" / "data" / "processed"
    / "demand_classifier_full_history_evaluation.csv"
)

MODEL_PATH = (
    ROOT / "python" / "models"
    / "demand_classifier_full_history.joblib"
)

OUTPUT_DIR = ROOT / "python" / "data" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# 2. Load data and model
# --------------------------------------------------
df = pd.read_csv(DATA_PATH)
model = joblib.load(MODEL_PATH)

print("--- Demand Classifier Evaluation ---")
print("CSV columns:", df.columns.tolist())
print("Model loaded successfully.")
print(f"Rows available: {len(df)}")

required_columns = {
    "has_demand",
    "demand_probability",
    "baseline_probability",
}

missing = required_columns - set(df.columns)
if missing:
    raise ValueError(f"Missing required columns: {missing}")

y_true = df["has_demand"].astype(int)
y_prob = df["demand_probability"].astype(float)

if y_prob.isna().any() or not y_prob.between(0, 1).all():
    raise ValueError("Invalid or missing demand probabilities.")

# --------------------------------------------------
# 3. Default threshold evaluation
# --------------------------------------------------
threshold = 0.50
y_pred = (y_prob >= threshold).astype(int)

tn, fp, fn, tp = confusion_matrix(
    y_true, y_pred, labels=[0, 1]
).ravel()

metrics = {
    "threshold": threshold,
    "average_precision": float(
        average_precision_score(y_true, y_prob)
    ),
    "accuracy": float(accuracy_score(y_true, y_pred)),
    "precision": float(
        precision_score(y_true, y_pred, zero_division=0)
    ),
    "recall": float(
        recall_score(y_true, y_pred, zero_division=0)
    ),
    "f1_score": float(
        f1_score(y_true, y_pred, zero_division=0)
    ),
    "true_negatives": int(tn),
    "false_positives": int(fp),
    "false_negatives": int(fn),
    "true_positives": int(tp),
}

print("\n--- Evaluation at threshold 0.50 ---")
for key, value in metrics.items():
    if isinstance(value, float):
        print(f"{key}: {value:.4f}")
    else:
        print(f"{key}: {value}")

print("\nClassification Report:")
print(classification_report(y_true, y_pred, zero_division=0))

with open(
    OUTPUT_DIR / "demand_classifier_metrics.json",
    "w",
    encoding="utf-8",
) as f:
    json.dump(metrics, f, indent=4)

# --------------------------------------------------
# 4. Precision-Recall curve
# --------------------------------------------------
precision_values, recall_values, thresholds = (
    precision_recall_curve(y_true, y_prob)
)

average_precision = average_precision_score(y_true, y_prob)

plt.figure(figsize=(8, 6))
plt.plot(recall_values, precision_values)
plt.xlabel("Recall")
plt.ylabel("Precision")
plt.title(f"Precision-Recall Curve (AP = {average_precision:.4f})")
plt.grid(True)
plt.tight_layout()

pr_path = OUTPUT_DIR / "demand_classifier_precision_recall.png"
plt.savefig(pr_path, dpi=150)
plt.close()

print(f"\nPrecision-Recall curve saved: {pr_path}")

# --------------------------------------------------
# 5. Threshold tuning: find best F1
# --------------------------------------------------
f1_values = (
    2 * precision_values[:-1] * recall_values[:-1]
    / (precision_values[:-1] + recall_values[:-1] + 1e-10)
)

best_index = int(f1_values.argmax())
best_threshold = float(thresholds[best_index])

best_f1_result = {
    "threshold": best_threshold,
    "precision": float(precision_values[best_index]),
    "recall": float(recall_values[best_index]),
    "f1_score": float(f1_values[best_index]),
}

print("\n--- Best F1 threshold (exploratory) ---")
for key, value in best_f1_result.items():
    print(f"{key}: {value:.4f}")

with open(
    OUTPUT_DIR / "demand_best_f1_threshold.json",
    "w",
    encoding="utf-8",
) as f:
    json.dump(best_f1_result, f, indent=4)

threshold_curve_df = pd.DataFrame({
    "threshold": thresholds,
    "precision": precision_values[:-1],
    "recall": recall_values[:-1],
    "f1_score": f1_values,
})

threshold_curve_df.to_csv(
    OUTPUT_DIR / "demand_threshold_curve.csv",
    index=False,
)

# --------------------------------------------------
# 6. Business threshold comparison
# --------------------------------------------------
business_thresholds = [
    0.10, 0.20, 0.30, 0.40,
    best_threshold, 0.50, 0.60, 0.70,
]

comparison = []

for t in business_thresholds:
    predictions = (y_prob >= t).astype(int)

    tn_t, fp_t, fn_t, tp_t = confusion_matrix(
        y_true, predictions, labels=[0, 1]
    ).ravel()

    comparison.append({
        "threshold": t,
        "precision": precision_score(
            y_true, predictions, zero_division=0
        ),
        "recall": recall_score(
            y_true, predictions, zero_division=0
        ),
        "f1_score": f1_score(
            y_true, predictions, zero_division=0
        ),
        "true_positives": int(tp_t),
        "false_positives": int(fp_t),
        "false_negatives": int(fn_t),
        "true_negatives": int(tn_t),
        "predicted_demand_count": int(predictions.sum()),
    })

comparison_df = pd.DataFrame(comparison)
comparison_df = comparison_df.drop_duplicates(
    subset=["threshold"]
).sort_values("threshold")

comparison_path = (
    OUTPUT_DIR / "demand_business_threshold_comparison.csv"
)
comparison_df.to_csv(comparison_path, index=False)

print("\n--- Business Threshold Comparison ---")
print(comparison_df.round(4).to_string(index=False))
print(f"\nComparison saved: {comparison_path}")

print("\nAll evaluation tasks completed successfully.")


# --------------------------------------------------
# 7. Inspect predicted probability distribution
# --------------------------------------------------
print("\n--- Demand Probability Distribution ---")

print(
    df["demand_probability"].describe(
        percentiles=[0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99]
    ).round(4)
)

print("\nProbability bands:")

bins = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]

df["probability_band"] = pd.cut(
    df["demand_probability"],
    bins=bins,
    include_lowest=True,
)

probability_summary = (
    df.groupby("probability_band", observed=False)
    .agg(
        rows=("has_demand", "size"),
        actual_demand_rate=("has_demand", "mean"),
        average_predicted_probability=("demand_probability", "mean"),
    )
    .reset_index()
)

print(probability_summary.round(4).to_string(index=False))

probability_summary.to_csv(
    OUTPUT_DIR / "demand_probability_distribution.csv",
    index=False,
)

print("\nProbability distribution saved.")


# --------------------------------------------------
# 8. Verify saved model and CSV predictions
# --------------------------------------------------
print("\n--- Saved Model Prediction Check ---")

feature_columns = [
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

print("Model expects features:", getattr(model, "n_features_in_", "unknown"))
print("CSV contains required features:",
      all(col in df.columns for col in feature_columns))

print(
    "Saved probability range:",
    round(df["demand_probability"].min(), 4),
    "to",
    round(df["demand_probability"].max(), 4),
)

print(
    "Actual demand rate:",
    round(df["has_demand"].mean(), 4),
)

print(
    "Average saved probability:",
    round(df["demand_probability"].mean(), 4),
)
