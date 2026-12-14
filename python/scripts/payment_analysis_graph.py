
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

file_path = Path(
    "python/data/processed/payment_method_analysis.csv"
)
df = pd.read_csv(file_path)

plt.figure(figsize=(9, 5))
plt.bar(
    df["payment_method"],
    df["total_transactions"]
)

plt.title("NovaCart AI - Payment Method Analysis")
plt.xlabel("Payment Method")
plt.ylabel("Number of Transactions")
plt.xticks(rotation=25, ha="right")
plt.tight_layout()

output_path = Path("python/reports")
output_path.mkdir(parents=True, exist_ok=True)

plt.savefig(
    output_path / "payment_method_analysis.png",
    dpi=150
)

print("Payment visualization saved!")
print(df.to_string(index=False))
