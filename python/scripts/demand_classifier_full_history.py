
import os
from pathlib import Path
from urllib.parse import quote_plus

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score
from joblib import dump

# --------------------------------------------------
# 1. Connect to MySQL
# --------------------------------------------------
password = os.getenv("NOVACART_DB_PASSWORD")

if not password:
    raise EnvironmentError(
        "NOVACART_DB_PASSWORD is not set in this terminal."
    )

engine = create_engine(
    "mysql+pymysql://root:"
    + quote_plus(password)
    + "@localhost:3306/novacart_db",
    pool_pre_ping=True,
)

query = """
SELECT
    DATE(o.order_date) AS order_date,
    oi.product_id,
    SUM(oi.quantity) AS units_sold
FROM order_items oi
JOIN orders o ON o.order_id = oi.order_id
WHERE o.order_status NOT IN ('Cancelled', 'Canceled')
GROUP BY DATE(o.order_date), oi.product_id
ORDER BY DATE(o.order_date), oi.product_id
"""

try:
    with engine.connect() as connection:
        sales = pd.read_sql(text(query), connection)
finally:
    engine.dispose()

if sales.empty:
    raise ValueError("No sales data returned from MySQL.")

sales["order_date"] = pd.to_datetime(sales["order_date"]).dt.normalize()
sales["product_id"] = sales["product_id"].astype(int)
sales["units_sold"] = sales["units_sold"].astype(float)

# --------------------------------------------------
# 2. Select top 100 products and create complete
#    daily history, including zero-sales days
# --------------------------------------------------
top_products = (
    sales.groupby("product_id")["units_sold"]
    .sum()
    .nlargest(100)
    .index.tolist()
)

sales = sales[sales["product_id"].isin(top_products)].copy()

dates = pd.date_range(
    sales["order_date"].min(),
    sales["order_date"].max(),
    freq="D",
)

full_index = pd.MultiIndex.from_product(
    [top_products, dates],
    names=["product_id", "order_date"],
)

daily = (
    sales.groupby(["product_id", "order_date"])["units_sold"]
    .sum()
    .reindex(full_index, fill_value=0)
    .rename("units_sold")
    .reset_index()
    .sort_values(["product_id", "order_date"])
    .reset_index(drop=True)
)

# --------------------------------------------------
# 3. Build features using past days only
# --------------------------------------------------
group = daily.groupby("product_id")["units_sold"]

daily["day_of_week"] = daily["order_date"].dt.dayofweek
daily["month"] = daily["order_date"].dt.month
daily["day_of_month"] = daily["order_date"].dt.day

daily["lag_1"] = group.shift(1)
daily["lag_7"] = group.shift(7)
daily["lag_14"] = group.shift(14)

daily["rolling_mean_7"] = group.transform(
    lambda s: s.shift(1).rolling(7, min_periods=7).mean()
)
daily["rolling_mean_14"] = group.transform(
    lambda s: s.shift(1).rolling(14, min_periods=14).mean()
)
daily["rolling_sum_7"] = group.transform(
    lambda s: s.shift(1).rolling(7, min_periods=7).sum()
)

def calculate_days_since_sale(series):
    values = series.to_numpy(dtype=float)
    result = np.full(len(values), np.nan)
    last_sale = None

    for i, value in enumerate(values):
        if last_sale is not None:
            result[i] = i - last_sale

        if value > 0:
            last_sale = i

    return pd.Series(result, index=series.index)

daily["days_since_last_sale"] = (
    daily.groupby("product_id")["units_sold"]
    .transform(calculate_days_since_sale)
)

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

daily["has_demand"] = (daily["units_sold"] > 0).astype(int)

data = daily.dropna(subset=features).copy()

# --------------------------------------------------
# 4. Chronological train/test split
# --------------------------------------------------
unique_dates = np.sort(data["order_date"].unique())
split_index = int(len(unique_dates) * 0.8)
split_index = min(max(split_index, 1), len(unique_dates) - 1)
split_date = pd.Timestamp(unique_dates[split_index])

train = data[data["order_date"] < split_date].copy()
test = data[data["order_date"] >= split_date].copy()

X_train = train[features]
y_train = train["has_demand"]
X_test = test[features]
y_test = test["has_demand"]

if y_train.nunique() < 2 or y_test.nunique() < 2:
    raise ValueError("Both train and test must contain both target classes.")

# --------------------------------------------------
# 5. Compare prior baseline and Random Forest
# --------------------------------------------------
baseline = DummyClassifier(strategy="prior")
baseline.fit(X_train, y_train)
baseline_probabilities = baseline.predict_proba(X_test)[:, 1]

model = RandomForestClassifier(
    n_estimators=100,
    max_depth=12,
    min_samples_leaf=5,
    class_weight=None,
    random_state=42,
    n_jobs=2,
)
model.fit(X_train, y_train)
probabilities = model.predict_proba(X_test)[:, 1]

baseline_ap = average_precision_score(y_test, baseline_probabilities)
model_ap = average_precision_score(y_test, probabilities)

print("\n--- Full-History Demand Classifier ---")
print(f"Products: {len(top_products)}")
print(f"Historical start: {daily['order_date'].min().date()}")
print(f"Historical end: {daily['order_date'].max().date()}")
print(f"Train rows: {len(train):,}")
print(f"Test rows: {len(test):,}")
print(f"Test start date: {split_date.date()}")
print(f"Test demand rate: {y_test.mean():.2%}")
print(f"Prior baseline average precision: {baseline_ap:.4f}")
print(f"Random Forest average precision: {model_ap:.4f}")

# --------------------------------------------------
# 6. Save evaluation and model artifacts
# --------------------------------------------------
output_dir = Path("python/data/processed")
model_dir = Path("python/models")
output_dir.mkdir(parents=True, exist_ok=True)
model_dir.mkdir(parents=True, exist_ok=True)

results = test[
    ["product_id", "order_date", "units_sold", "has_demand"]
].copy()

results["demand_probability"] = probabilities
results["baseline_probability"] = baseline_probabilities

results.to_csv(
    output_dir / "demand_classifier_full_history_evaluation.csv",
    index=False,
)

dump(model, model_dir / "demand_classifier_full_history.joblib")

print("\nSaved:")
print(output_dir / "demand_classifier_full_history_evaluation.csv")
print(model_dir / "demand_classifier_full_history.joblib")
print("\nFull-history classification completed.")

print("Model feature count:", model.n_features_in_)
print("Test feature shape:", X_test.shape)