
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "processed"

segments_file = DATA_DIR / "customer_rfm_segments.csv"
summary_file = DATA_DIR / "customer_segment_summary.csv"

if not segments_file.exists():
    raise FileNotFoundError(f"Missing file: {segments_file}")

df = pd.read_csv(segments_file)
summary = pd.read_csv(summary_file)

required = {
    "customer_id",
    "frequency",
    "monetary",
    "recency_days",
    "R_score",
    "F_score",
    "M_score",
    "predicted_segment",
}

missing = required - set(df.columns)
if missing:
    raise ValueError(f"Missing columns: {sorted(missing)}")

print("\n========== CUSTOMER SEGMENT VALIDATION ==========")

print(f"\nTotal customer rows: {len(df)}")
print(f"Unique customers: {df['customer_id'].nunique()}")
print(f"Duplicate customer IDs: {df['customer_id'].duplicated().sum()}")

print("\nMissing values:")
print(df[list(required)].isnull().sum().to_string())

print("\nSegment behaviour:")
checks = (
    df.groupby("predicted_segment")
    .agg(
        customers=("customer_id", "count"),
        avg_recency_days=("recency_days", "mean"),
        median_recency_days=("recency_days", "median"),
        avg_orders=("frequency", "mean"),
        median_orders=("frequency", "median"),
        avg_spend=("monetary", "mean"),
        median_spend=("monetary", "median"),
        min_R_score=("R_score", "min"),
        max_R_score=("R_score", "max"),
        min_F_score=("F_score", "min"),
        max_F_score=("F_score", "max"),
        min_M_score=("M_score", "min"),
        max_M_score=("M_score", "max"),
    )
    .round(2)
    .sort_values("customers", ascending=False)
)

print(checks.to_string())

print("\nScore range checks:")
for score in ["R_score", "F_score", "M_score"]:
    valid = df[score].between(1, 4).all()
    print(f"{score} values between 1 and 4: {valid}")

print("\nSummary revenue reconciliation:")
print(
    f"Customer-level total spend: Rs {df['monetary'].sum():,.2f}"
)

if "total_revenue" in summary.columns:
    print(
        f"Summary-level total revenue: "
        f"Rs {summary['total_revenue'].sum():,.2f}"
    )

output_file = DATA_DIR / "customer_segment_validation.csv"
checks.to_csv(output_file)

print(f"\nValidation report saved: {output_file}")
print("\nValidation run complete. Review the results before using segments.")
