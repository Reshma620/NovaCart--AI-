
import pandas as pd
from sqlalchemy import create_engine
from urllib.parse import quote_plus
from pathlib import Path

username = "root"
password = quote_plus("reshma@21")

engine = create_engine(
    f"mysql+pymysql://{username}:{password}@localhost:3306/novacart_db"
)

query = """
SELECT
    customer_id,
    COUNT(order_id) AS total_orders,
    ROUND(SUM(final_amount), 2) AS total_spent
FROM orders
GROUP BY customer_id
ORDER BY total_orders DESC;
"""

df = pd.read_sql(query, engine)

df["customer_type"] = df["total_orders"].apply(
    lambda count: "Repeat Customer" if count > 1
    else "One-time Customer"
)

print("\nCUSTOMER PURCHASE ANALYSIS")
print(df.head(10).to_string(index=False))

print("\nCustomer Summary:")
print(df["customer_type"].value_counts())

output_path = Path("python/data/processed")
output_path.mkdir(parents=True, exist_ok=True)
df.to_csv(output_path / "customer_purchase_analysis.csv", index=False)

print("\nSaved customer_purchase_analysis.csv")

engine.dispose()
