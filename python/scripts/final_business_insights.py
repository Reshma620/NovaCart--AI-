
import pandas as pd
from sqlalchemy import create_engine
from urllib.parse import quote_plus
from pathlib import Path

# Use the same MySQL credentials as test_db_connection.py
username = "root"
password = quote_plus("reshma@21")
host = "localhost"
database = "novacart_db"

engine = create_engine(
    f"mysql+pymysql://{username}:{password}@{host}:3306/{database}"
)

query = """
SELECT
    'Low Stock Products' AS business_metric,
    COUNT(*) AS metric_value
FROM products
WHERE stock_quantity <= reorder_level

UNION ALL

SELECT
    'Returned Orders',
    COUNT(DISTINCT order_id)
FROM returns

UNION ALL

SELECT
    'Delayed Shipments',
    COUNT(*)
FROM shipments
WHERE actual_delivery_date > estimated_delivery_date

UNION ALL

SELECT
    'Repeat Customers',
    COUNT(*)
FROM (
    SELECT customer_id
    FROM orders
    GROUP BY customer_id
    HAVING COUNT(*) > 1
) AS repeat_buyers;
"""

output_dir = Path("python/data/processed")
output_dir.mkdir(parents=True, exist_ok=True)

with engine.connect() as connection:
    df = pd.read_sql(query, connection)

output_file = output_dir / "final_business_insights.csv"
df.to_csv(output_file, index=False)

print(df.to_string(index=False))
print(f"\nReport saved to: {output_file}")
