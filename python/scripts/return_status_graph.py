
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

file_path = Path("python/data/processed/return_status.csv")
df = pd.read_csv(file_path)

plt.figure(figsize=(8, 5))
plt.bar(df["return_status"], df["total_returns"])

plt.title("NovaCart AI - Return Status Analysis")
plt.xlabel("Return Status")
plt.ylabel("Number of Returns")
plt.xticks(rotation=0)
plt.tight_layout()

output_path = Path("python/reports")
output_path.mkdir(parents=True, exist_ok=True)

plt.savefig(
    output_path / "return_status_analysis.png",
    dpi=150
)

print("Return status graph saved successfully!")
print(df.to_string(index=False))
