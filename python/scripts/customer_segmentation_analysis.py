
import pandas as pd
from pathlib import Path

file_path = Path("python/data/processed/customer_purchase_analysis.csv")
df = pd.read_csv(file_path)

# Segment customers by their total number of orders
df["customer_segment"] = pd.cut(
    df["total_orders"],
    bins=[0, 1, 3, float("inf")],
    labels=["One-time", "Occasional", "Frequent"],
    include_lowest=True
)

print("\n=== CUSTOMER SEGMENTATION ===")
print(df[["customer_id", "total_orders", "total_spent",
          "customer_segment"]].head(10).to_string(index=False))

print("\n=== SEGMENT SUMMARY ===")
summary = df.groupby(
    "customer_segment", observed=False
).agg(
    customers=("customer_id", "count"),
    average_spending=("total_spent", "mean"),
    total_revenue=("total_spent", "sum")
).round(2)

print(summary)

output_path = Path("python/data/processed")
output_path.mkdir(parents=True, exist_ok=True)

df.to_csv(output_path / "customer_segmentation_analysis.csv", index=False)
summary.to_csv(output_path / "customer_segment_summary.csv")

print("\nSaved both segmentation CSV files.")
