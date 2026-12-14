
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# Load customer analysis results
file_path = Path("python/data/processed/customer_purchase_analysis.csv")
df = pd.read_csv(file_path)

# Count each customer type
customer_counts = df["customer_type"].value_counts()

# Create bar chart
plt.figure(figsize=(8, 5))
customer_counts.plot(kind="bar")

plt.title("NovaCart AI - Customer Purchase Behaviour")
plt.xlabel("Customer Type")
plt.ylabel("Number of Customers")
plt.xticks(rotation=0)
plt.tight_layout()

# Save chart
output_path = Path("python/reports")
output_path.mkdir(parents=True, exist_ok=True)

plt.savefig(output_path / "customer_purchase_behaviour.png", dpi=150)


print("\nCustomer Summary:")
print(customer_counts)
print("\nGraph saved to python/reports/customer_purchase_behaviour.png")
