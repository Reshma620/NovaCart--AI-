
import os
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import mysql.connector

from sklearn.base import clone
from sklearn.dummy import DummyClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    classification_report,
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score,
)

# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "python" / "data" / "processed"
MODELS = ROOT / "python" / "models"

OUTPUT.mkdir(parents=True, exist_ok=True)
MODELS.mkdir(parents=True, exist_ok=True)

CUTOFF = pd.Timestamp("2026-02-15")
RANDOM_STATE = 42

password = os.getenv("NOVACART_DB_PASSWORD")

if not password:
    raise RuntimeError(
        "NOVACART_DB_PASSWORD missing. Set it in this terminal."
    )

# ==================================================
# 2. LOAD DATABASE DATA
# Use a cursor to avoid pandas DBAPI connection warning.
# ==================================================

conn = mysql.connector.connect(
    host=os.getenv("NOVACART_DB_HOST", "localhost"),
    user=os.getenv("NOVACART_DB_USER", "root"),
    password=password,
    database=os.getenv("NOVACART_DB_NAME", "novacart_db"),
)

try:
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            customer_id,
            registration_date,
            customer_status
        FROM customers
        WHERE registration_date IS NOT NULL
          AND registration_date <= %s
    """, (CUTOFF.date(),))

    customers = pd.DataFrame(cursor.fetchall())

    cursor.execute("""
        SELECT
            customer_id,
            order_date,
            final_amount
        FROM orders
        WHERE order_status = 'Delivered'
          AND order_date <= %s
          AND final_amount IS NOT NULL
          AND final_amount >= 0
        ORDER BY order_date
    """, (CUTOFF.date(),))

    orders = pd.DataFrame(cursor.fetchall())

finally:
    cursor.close()
    conn.close()

if customers.empty:
    raise RuntimeError(
        "No customers registered on or before the cutoff date."
    )

if orders.empty:
    raise RuntimeError(
        "No eligible delivered orders found before the cutoff."
    )

customers["registration_date"] = pd.to_datetime(
    customers["registration_date"]
)
orders["order_date"] = pd.to_datetime(orders["order_date"])

customers["customer_status"] = (
    customers["customer_status"]
    .astype("string")
    .str.strip()
    .str.lower()
)

# Keep only known Active/Inactive labels.
customers = customers[
    customers["customer_status"].isin(["active", "inactive"])
].copy()

customers["inactive_label"] = (
    customers["customer_status"] == "inactive"
).astype(int)

if customers["inactive_label"].nunique() < 2:
    raise RuntimeError(
        "Customer status contains only one class. "
        "A binary classifier cannot be trained."
    )

# ==================================================
# 3. CREATE HISTORICAL CUSTOMER FEATURES
# Only orders on or before the cutoff are used.
# ==================================================

grouped = orders.groupby("customer_id")

history_features = grouped.agg(
    total_orders=("order_date", "size"),
    first_purchase=("order_date", "min"),
    last_purchase=("order_date", "max"),
    total_spend=("final_amount", "sum"),
    average_order_value=("final_amount", "mean"),
    spend_std=("final_amount", "std"),
).reset_index()

data = customers[
    ["customer_id", "registration_date", "inactive_label"]
].merge(
    history_features,
    on="customer_id",
    how="left",
)

# Customers without a delivered purchase before cutoff
# remain in the dataset, with zero historical purchase metrics.
data["total_orders"] = data["total_orders"].fillna(0)
data["total_spend"] = data["total_spend"].fillna(0)
data["average_order_value"] = (
    data["average_order_value"].fillna(0)
)
data["spend_std"] = data["spend_std"].fillna(0)

data["recency_days"] = (
    CUTOFF - data["last_purchase"]
).dt.days

# If no purchase exists before cutoff, use account age
# as a conservative recency proxy.
account_age = (
    CUTOFF - data["registration_date"]
).dt.days.clip(lower=0)

data["recency_days"] = (
    data["recency_days"].fillna(account_age)
)

data["customer_age_days"] = account_age

data["purchase_span_days"] = (
    data["last_purchase"] - data["first_purchase"]
).dt.days.fillna(0)

data["orders_per_90_days"] = (
    data["total_orders"]
    / (data["customer_age_days"].clip(lower=1) / 90)
)

data = data.replace([np.inf, -np.inf], np.nan)

FEATURES = [
    "total_orders",
    "total_spend",
    "average_order_value",
    "spend_std",
    "recency_days",
    "customer_age_days",
    "purchase_span_days",
    "orders_per_90_days",
]

X = data[FEATURES].copy()
y = data["inactive_label"].astype(int)

if len(data) < 50 or y.nunique() < 2:
    raise RuntimeError(
        f"Insufficient training data: rows={len(data)}, "
        f"classes={y.nunique()}."
    )

class_counts = y.value_counts()

if class_counts.min() < 5:
    raise RuntimeError(
        "One status class has fewer than 5 customers. "
        "A reliable train/validation/test comparison is not possible."
    )

# ==================================================
# 4. STRATIFIED TRAIN / VALIDATION / TEST SPLIT
# 70% train, 15% validation, 15% test.
# ==================================================

X_train, X_temp, y_train, y_temp = train_test_split(
    X,
    y,
    test_size=0.30,
    stratify=y,
    random_state=RANDOM_STATE,
)

X_valid, X_test, y_valid, y_test = train_test_split(
    X_temp,
    y_temp,
    test_size=0.50,
    stratify=y_temp,
    random_state=RANDOM_STATE,
)

print("\n--- Dataset Diagnostics ---")
print("Cutoff:", CUTOFF.date())
print("Eligible customers:", len(data))
print("Historical delivered orders:", len(orders))
print("Active labels:", int((y == 0).sum()))
print("Inactive labels:", int((y == 1).sum()))
print("Train rows:", len(X_train))
print("Validation rows:", len(X_valid))
print("Test rows:", len(X_test))
print("Inactive rate:", f"{y.mean():.2%}")

# ==================================================
# 5. DEFINE MODELS
# ==================================================

models = {
    "Prior Baseline": DummyClassifier(strategy="prior"),

    "Logistic Regression": Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("model", LogisticRegression(
            class_weight="balanced",
            max_iter=2000,
            random_state=RANDOM_STATE,
        )),
    ]),

    "Random Forest": Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("model", RandomForestClassifier(
            n_estimators=300,
            min_samples_leaf=5,
            class_weight="balanced",
            random_state=RANDOM_STATE,
            n_jobs=-1,
        )),
    ]),
}

# ==================================================
# 6. SELECT MODEL USING VALIDATION ONLY
# ==================================================

trained = {}
validation_results = []

for name, model in models.items():
    fitted = clone(model)
    fitted.fit(X_train, y_train)

    probabilities = fitted.predict_proba(X_valid)[:, 1]

    ap = average_precision_score(y_valid, probabilities)

    validation_results.append({
        "model": name,
        "validation_average_precision": float(ap),
    })

    trained[name] = fitted

validation_df = pd.DataFrame(validation_results)

candidate_names = [
    "Logistic Regression",
    "Random Forest",
]

best_name = (
    validation_df[
        validation_df["model"].isin(candidate_names)
    ]
    .sort_values(
        "validation_average_precision",
        ascending=False,
    )
    .iloc[0]["model"]
)

best_model = trained[best_name]

# ==================================================
# 7. FINAL TEST EVALUATION
# Test data was not used for model selection.
# ==================================================

test_results = []

for name, model in trained.items():
    probabilities = model.predict_proba(X_test)[:, 1]
    predictions = (probabilities >= 0.5).astype(int)

    test_results.append({
        "model": name,
        "test_average_precision": float(
            average_precision_score(y_test, probabilities)
        ),
        "test_roc_auc": float(
            roc_auc_score(y_test, probabilities)
        ),
        "precision_at_0_5": float(
            precision_score(
                y_test, predictions, zero_division=0
            )
        ),
        "recall_at_0_5": float(
            recall_score(
                y_test, predictions, zero_division=0
            )
        ),
        "f1_at_0_5": float(
            f1_score(y_test, predictions, zero_division=0)
        ),
    })

comparison = pd.DataFrame(test_results)

comparison.to_csv(
    OUTPUT / "customer_churn_model_comparison.csv",
    index=False,
)

validation_df.to_csv(
    OUTPUT / "customer_churn_validation_comparison.csv",
    index=False,
)

test_probabilities = best_model.predict_proba(X_test)[:, 1]
test_predictions = (test_probabilities >= 0.5).astype(int)

test_output = pd.DataFrame({
    "customer_id": data.loc[X_test.index, "customer_id"].values,
    "actual_inactive_status": y_test.values,
    "predicted_inactive_probability": test_probabilities,
    "predicted_inactive_at_0_5": test_predictions,
})

test_output.to_csv(
    OUTPUT / "customer_churn_test_predictions.csv",
    index=False,
)

# ==================================================
# 8. TRAIN FINAL MODEL ON ALL LABELLED CUSTOMERS
# For generating current customer risk scores.
# ==================================================

final_model = clone(models[best_name])
final_model.fit(X, y)

joblib.dump(
    final_model,
    MODELS / "customer_churn_model.joblib",
)

all_probabilities = final_model.predict_proba(X)[:, 1]

risk = pd.DataFrame({
    "customer_id": data["customer_id"].values,
    "inactive_status_probability": all_probabilities,
    "historical_orders": data["total_orders"].values,
    "historical_spend": data["total_spend"].values,
    "recency_days": data["recency_days"].values,
})

risk["risk_band"] = pd.cut(
    risk["inactive_status_probability"],
    bins=[-0.001, 0.33, 0.66, 1.0],
    labels=["Low", "Medium", "High"],
)

risk["recommended_action"] = risk["risk_band"].map({
    "Low": "Maintain regular customer engagement",
    "Medium": "Review purchase recency and customer needs",
    "High": "Prioritise customer review and test a retention offer",
})

risk = risk.sort_values(
    "inactive_status_probability",
    ascending=False,
)

risk.to_csv(
    OUTPUT / "customer_churn_risk_scores.csv",
    index=False,
)

# ==================================================
# 9. SAVE METADATA AND LIMITATIONS
# ==================================================

metadata = {
    "cutoff_date": str(CUTOFF.date()),
    "label_source": "customers.customer_status",
    "positive_label": "Inactive",
    "label_definition": (
        "Predicts the existing Inactive status using purchase "
        "history up to the cutoff. This is a proxy target, "
        "not a verified future churn label."
    ),
    "eligible_customers": int(len(data)),
    "active_count": int((y == 0).sum()),
    "inactive_count": int((y == 1).sum()),
    "inactive_rate": float(y.mean()),
    "features": FEATURES,
    "selected_model": best_name,
    "split": {
        "train": len(X_train),
        "validation": len(X_valid),
        "test": len(X_test),
    },
    "limitations": [
        "Customer status may not mean a confirmed churn event.",
        "Random customer split is not temporal validation.",
        "Risk bands are heuristic and are not calibrated probabilities.",
        "Validate on future labelled outcomes before production use.",
    ],
}

(OUTPUT / "customer_churn_metadata.json").write_text(
    json.dumps(metadata, indent=2),
    encoding="utf-8",
)

# ==================================================
# 10. PRINT FINAL REPORT
# ==================================================

print("\n--- Validation Comparison ---")
print(validation_df.to_string(index=False))

print("\n--- Test Model Comparison ---")
print(comparison.to_string(index=False))

print("\nSelected model:", best_name)

print("\n--- Test Classification Report ---")
print(classification_report(
    y_test,
    test_predictions,
    target_names=["Active", "Inactive"],
    zero_division=0,
))

print("Confusion Matrix:")
print(confusion_matrix(y_test, test_predictions))

print("\nSaved output files:")
print(OUTPUT / "customer_churn_model_comparison.csv")
print(OUTPUT / "customer_churn_validation_comparison.csv")
print(OUTPUT / "customer_churn_test_predictions.csv")
print(OUTPUT / "customer_churn_risk_scores.csv")
print(OUTPUT / "customer_churn_metadata.json")
print(MODELS / "customer_churn_model.joblib")

print("\nCustomer status prediction completed.")
