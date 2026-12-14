
import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from urllib.parse import quote_plus
from pathlib import Path
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# Use the same credentials as your working test_db_connection.py
username = "root"
password = quote_plus("reshma@21")
host = "localhost"
database = "novacart_db"

engine = create_engine(
    f"mysql+pymysql://{username}:{password}@{host}:3306/{database}"
)

query = """
SELECT
    o.order_date,
    oi.product_id,
    SUM(oi.quantity) AS units_sold
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
WHERE o.order_status NOT IN ('Cancelled', 'Canceled')
GROUP BY o.order_date, oi.product_id
ORDER BY o.order_date, oi.product_id
"""

with engine.connect() as connection:
    df = pd.read_sql(query, connection)

df["order_date"] = pd.to_datetime(df["order_date"])

if df.empty:
    raise ValueError("No sales data returned from the database.")

# Build a daily date series for each product.
# Missing sales on a date are treated as zero sales.
all_dates = pd.date_range(
    df["order_date"].min(), df["order_date"].max(), freq="D"
)
product_ids = df["product_id"].unique()

full_index = pd.MultiIndex.from_product(
    [product_ids, all_dates],
    names=["product_id", "order_date"]
)

daily = (
    df.set_index(["product_id", "order_date"])["units_sold"]
    .reindex(full_index, fill_value=0)
    .reset_index()
    .sort_values(["product_id", "order_date"])
)

# Historical features only: previous sales and calendar information.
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
    "product_id", "day_of_week", "month", "day_of_month",
    "lag_1", "lag_7", "rolling_mean_7"
]

model_data = daily.dropna(subset=features + ["units_sold"]).copy()
model_data = model_data.sort_values("order_date")

# Time-based holdout: latest 20% of dates are used for testing.
unique_dates = np.sort(model_data["order_date"].unique())
if len(unique_dates) < 10:
    raise ValueError("Not enough historical dates for reliable evaluation.")

split_index = int(len(unique_dates) * 0.8)
split_index = min(max(split_index, 1), len(unique_dates) - 1)
split_date = unique_dates[split_index]

train = model_data[model_data["order_date"] < split_date]
test = model_data[model_data["order_date"] >= split_date]

X_train, y_train = train[features], train["units_sold"]
X_test, y_test = test[features], test["units_sold"]

model = RandomForestRegressor(
    n_estimators=100,
    max_depth=12,
    min_samples_leaf=2,
    random_state=42,
    n_jobs=-1
)
model.fit(X_train, y_train)

predictions = np.maximum(model.predict(X_test), 0)

mae = mean_absolute_error(y_test, predictions)
rmse = np.sqrt(mean_squared_error(y_test, predictions))
r2 = r2_score(y_test, predictions) if len(y_test) > 1 else float("nan")

print("\n--- Product Demand Model Evaluation ---")
print(f"Training rows: {len(train):,}")
print(f"Testing rows: {len(test):,}")
print(f"Test starts: {pd.Timestamp(split_date).date()}")
print(f"MAE: {mae:.3f} units")
print(f"RMSE: {rmse:.3f} units")
print(f"R²: {r2:.3f}")

# Export actual vs predicted values for test period.
test_results = test[["product_id", "order_date", "units_sold"]].copy()
test_results["predicted_units"] = predictions

# Train a final model on all available historical examples.
final_model = RandomForestRegressor(
    n_estimators=100,
    max_depth=12,
    min_samples_leaf=2,
    random_state=42,
    n_jobs=-1
)
final_model.fit(model_data[features], model_data["units_sold"])

# Recursive seven-day forecast for each product.
forecast_rows = []

for product_id, history in daily.groupby("product_id"):
    history = history.sort_values("order_date")["units_sold"].astype(float).tolist()
    if len(history) < 7:
        continue

    last_date = daily["order_date"].max()

    for step in range(1, 8):
        forecast_date = last_date + pd.Timedelta(days=step)
        row = pd.DataFrame([{
            "product_id": product_id,
            "day_of_week": forecast_date.dayofweek,
            "month": forecast_date.month,
            "day_of_month": forecast_date.day,
            "lag_1": history[-1],
            "lag_7": history[-7],
            "rolling_mean_7": np.mean(history[-7:])
        }])

        predicted = max(float(final_model.predict(row[features])[0]), 0.0)
        forecast_rows.append({
            "product_id": product_id,
            "forecast_date": forecast_date,
            "predicted_units": round(predicted, 2)
        })
        history.append(predicted)

output_dir = Path("python/data/processed")
output_dir.mkdir(parents=True, exist_ok=True)

test_results.to_csv(
    output_dir / "demand_model_evaluation.csv", index=False
)
pd.DataFrame(forecast_rows).to_csv(
    output_dir / "product_demand_forecast.csv", index=False
)

print("\nSaved:")
print(output_dir / "demand_model_evaluation.csv")
print(output_dir / "product_demand_forecast.csv")
print(f"Forecast rows: {len(forecast_rows):,}")
