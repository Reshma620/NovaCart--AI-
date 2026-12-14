
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# Load monthly analysis generated in the previous step
csv_path = Path("python/data/processed/monthly_revenue_analysis.csv")
df = pd.read_csv(csv_path)

# Prepare monthly revenue data
df["month"] = pd.to_datetime(df["month"])
df = df.sort_values("month")

# Create revenue trend graph
plt.figure(figsize=(12, 6))
plt.plot(
    df["month"],
    df["monthly_revenue"],
    marker="o",
    linewidth=2
)

plt.title("NovaCart AI - Monthly Revenue Trend")
plt.xlabel("Month")
plt.ylabel("Revenue")
plt.xticks(rotation=45)
plt.grid(True, alpha=0.3)
plt.tight_layout()

# Save graph
output_path = Path("python/reports")
output_path.mkdir(parents=True, exist_ok=True)

plt.savefig(output_path / "monthly_revenue_trend.png", dpi=150)
plt.show()

print("Revenue graph saved to python/reports/monthly_revenue_trend.png")
