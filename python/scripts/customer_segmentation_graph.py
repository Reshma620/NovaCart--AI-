
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

file_path = Path(
    "python/data/processed/customer_segmentation_analysis.csv"
)
df = pd.read_csv(file_path)

segment_counts = df["customer_segment"].value_counts()

plt.figure(figsize=(8, 5))
segment_counts.plot(kind="bar")

plt.title("NovaCart AI - Customer Segmentation")
plt.xlabel("Customer Segment")
plt.ylabel("Number of Customers")
plt.xticks(rotation=0)
plt.tight_layout()

output_path = Path("python/reports")
output_path.mkdir(parents=True, exist_ok=True)

plt.savefig(
    output_path / "customer_segmentation.png",
    dpi=150
)

print("Customer segmentation graph saved successfully!")
print(segment_counts)
