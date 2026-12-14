
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

file_path = Path(
    "python/data/processed/carrier_performance.csv"
)
df = pd.read_csv(file_path)

# Carrier-wise delay rate
df = df.sort_values("delay_rate_percent", ascending=False)

plt.figure(figsize=(10, 6))
plt.bar(df["carrier"], df["delay_rate_percent"])

plt.title("NovaCart AI - Carrier-wise Delivery Delay Rate")
plt.xlabel("Delivery Carrier")
plt.ylabel("Delayed Shipments (%)")
plt.xticks(rotation=30, ha="right")
plt.tight_layout()

output_path = Path("python/reports")
output_path.mkdir(parents=True, exist_ok=True)

plt.savefig(
    output_path / "delivery_delay_rate.png",
    dpi=150
)

print("Delivery performance graph saved!")
print(df[["carrier", "delay_rate_percent"]].to_string(index=False))
