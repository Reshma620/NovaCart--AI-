
import os
import json
import warnings
from pathlib import Path
from urllib.parse import quote_plus

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from joblib import dump

warnings.filterwarnings("ignore", category=UserWarning)

# 1. Database connection
username = "root"
password = os.getenv("NOVACART_DB_PASSWORD")
host = "localhost"
database = "novacart_db"

if not password:
    raise EnvironmentError(
        "NOVACART_DB_PASSWORD is not set. Set it in PowerShell before running."
    )

engine = create_engine(
    f"mysql+pymysql://{username}:{quote_plus(password)}@{host}:3306/{database}",
    pool_pre_ping=True,
)

# 2. Extract daily product sales
query = """
SELECT
    DATE(o.order_date) AS order_date,
    oi.product_id,
    SUM(oi.quantity) AS units_sold
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
WHERE o.order_status NOT IN ('Cancelled', 'Canceled')
GROUP BY DATE(o.order_date), oi.product_id
ORDER BY DATE(o.order_date), oi.product_id
"""

try:
    with engine.connect() as connection:
        df = pd.read_sql(text(query), connection)
finally:
    engine.dispose()

if df.empty:
    raise ValueError("No sales data returned from the database.")

df["order_date"] = pd.to_datetime(df["order_date"]).dt.normalize()
df["product_id"] = pd.to_numeric(df["product_id"]).astype(int)
df["units_sold"] = pd.to_numeric(df["units_sold"])

# 3. Select top 100 products
top_n_products = 100
top_products = (
    df.groupby("product_id")["units_sold"]
    .sum()
    .nlargest(top_n_products)
    .index
)

df = df[df["product_id"].isin(top_products)].copy()

all_dates = pd.date_range(
    df["order_date"].min(),
    df["order_date"].max(),
    freq="D",
)

full_index = pd.MultiIndex.from_product(
    [top_products, all_dates],
    names=["product_id", "order_date"],
)

daily = (
    df.groupby(["product_id", "order_date"], as_index=False)["units_sold"]
    .sum()
    .set_index(["product_id", "order_date"])
    .reindex(full_index, fill_value=0)
    .reset_index()
    .sort_values(["product_id", "order_date"])
    .reset_index(drop=True)
)

# 4. Feature engineering
daily["day_of_week"] = daily["order_date"].dt.dayofweek
daily["month"] = daily["order_date"].dt.month
daily["day_of_month"] = daily["order_date"].dt.day

grouped = daily.groupby("product_id")["units_sold"]

daily["lag_1"] = grouped.shift(1)
daily["lag_7"] = grouped.shift(7)
daily["rolling_mean_7"] = grouped.transform(
    lambda s: s.shift(1).rolling(7, min_periods=7).mean()
)

features = [
    "product_id",
    "day_of_week",
    "month",
    "day_of_month",
    "lag_1",
    "lag_7",
    "rolling_mean_7",
]

model_data = (
    daily.dropna(subset=features + ["units_sold"])
    .sort_values(["order_date", "product_id"])
    .reset_index(drop=True)
)

if model_data.empty:
    raise ValueError("No rows remain after feature engineering.")

# 5. Chronological train/test split
unique_dates = np.sort(model_data["order_date"].unique())

if len(unique_dates) < 10:
    raise ValueError("Not enough historical dates for evaluation.")

split_index = int(len(unique_dates) * 0.8)
split_index = min(max(split_index, 1), len(unique_dates) - 1)
split_date = pd.Timestamp(unique_dates[split_index])

train = model_data[model_data["order_date"] < split_date].copy()
test = model_data[model_data["order_date"] >= split_date].copy()

if train.empty or test.empty:
    raise ValueError("Train/test split produced an empty dataset.")

X_train = train[features]
y_train = train["units_sold"]
X_test = test[features]
y_test = test["units_sold"]

# 6. Train Random Forest
model = RandomForestRegressor(
    n_estimators=100,
    max_depth=12,
    min_samples_leaf=3,
    max_features=0.8,
    random_state=42,
    n_jobs=2,
)

model.fit(X_train, y_train)
rf_predictions = np.maximum(model.predict(X_test), 0)

zero_predictions = np.zeros(len(test))
average_predictions = np.maximum(
    test["rolling_mean_7"].to_numpy(dtype=float), 0
)

def calculate_metrics(actual, predicted):
    return {
        "MAE": mean_absolute_error(actual, predicted),
        "RMSE": np.sqrt(mean_squared_error(actual, predicted)),
        "R2": r2_score(actual, predicted) if len(actual) > 1 else np.nan,
    }

comparison_rows = []

for name, predictions in [
    ("Zero-demand baseline", zero_predictions),
    ("7-day average baseline", average_predictions),
    ("Random Forest", rf_predictions),
]:
    comparison_rows.append({
        "model": name,
        **calculate_metrics(y_test, predictions),
    })

comparison = pd.DataFrame(comparison_rows)

print("\n--- Product Demand Model Evaluation ---")
print(f"Products selected: {len(top_products)}")
print(f"Historical start: {daily['order_date'].min().date()}")
print(f"Historical end:   {daily['order_date'].max().date()}")
print(f"Training rows: {len(train):,}")
print(f"Testing rows: {len(test):,}")
print(f"Test starts: {split_date.date()}")
print(f"Zero-demand test rows: {(y_test == 0).sum():,}/{len(test):,}")

print("\nModel comparison (lower MAE/RMSE is better):")
print(comparison.to_string(index=False, formatters={
    "MAE": "{:.4f}".format,
    "RMSE": "{:.4f}".format,
    "R2": "{:.4f}".format,
}))

# 7. Save evaluation outputs
output_dir = Path("python/data/processed")
output_dir.mkdir(parents=True, exist_ok=True)

model_dir = Path("python/models")
model_dir.mkdir(parents=True, exist_ok=True)

test_results = test[
    ["product_id", "order_date", "units_sold"] + features[1:]
].copy()

test_results["has_demand"] = (
    test_results["units_sold"] > 0
).astype(int)

test_results["zero_baseline_prediction"] = zero_predictions
test_results["baseline_prediction"] = average_predictions
test_results["random_forest_prediction"] = rf_predictions

comparison.to_csv(
    output_dir / "demand_backtest_comparison.csv",
    index=False,
)
test_results.to_csv(
    output_dir / "demand_model_evaluation.csv",
    index=False,
)

# 8. Train final model on all available history
final_model = RandomForestRegressor(
    n_estimators=100,
    max_depth=12,
    min_samples_leaf=3,
    max_features=0.8,
    random_state=42,
    n_jobs=2,
)

final_model.fit(model_data[features], model_data["units_sold"])

dump(
    final_model,
    model_dir / "product_demand_random_forest.joblib",
)

# 9. Generate recursive 7-day forecast
forecast_rows = []
last_date = daily["order_date"].max()

for product_id, history_df in daily.groupby("product_id", sort=True):
    history = (
        history_df.sort_values("order_date")["units_sold"]
        .astype(float)
        .tolist()
    )

    if len(history) < 7:
        continue

    for step in range(1, 8):
        forecast_date = last_date + pd.Timedelta(days=step)

        row = pd.DataFrame([{
            "product_id": int(product_id),
            "day_of_week": forecast_date.dayofweek,
            "month": forecast_date.month,
            "day_of_month": forecast_date.day,
            "lag_1": history[-1],
            "lag_7": history[-7],
            "rolling_mean_7": float(np.mean(history[-7:])),
        }])

        predicted = max(
            float(final_model.predict(row[features])[0]),
            0.0,
        )

        forecast_rows.append({
            "product_id": int(product_id),
            "forecast_date": forecast_date,
            "predicted_units": round(predicted, 2),
        })

        history.append(predicted)

forecast_df = pd.DataFrame(forecast_rows)

forecast_df.to_csv(
    output_dir / "product_demand_forecast.csv",
    index=False,
)

# 10. Save metadata
metadata = {
    "model": "RandomForestRegressor",
    "top_n_products": int(len(top_products)),
    "features": features,
    "historical_start": str(daily["order_date"].min().date()),
    "historical_end": str(daily["order_date"].max().date()),
    "test_start": str(split_date.date()),
    "training_rows": int(len(train)),
    "testing_rows": int(len(test)),
    "forecast_horizon_days": 7,
    "note": (
        "Chronological holdout evaluation. Forecasts are expected units, "
        "not confirmed orders. Compare model metrics against baselines."
    ),
}

with open(
    output_dir / "demand_model_metadata.json",
    "w",
    encoding="utf-8",
) as file:
    json.dump(metadata, file, indent=2)

print("\nSaved files:")
print(output_dir / "demand_backtest_comparison.csv")
print(output_dir / "demand_model_evaluation.csv")
print(output_dir / "product_demand_forecast.csv")
print(output_dir / "demand_model_metadata.json")
print(model_dir / "product_demand_random_forest.joblib")

print(f"\nForecast rows: {len(forecast_df):,}")
print("\nDemand forecasting pipeline completed.")
