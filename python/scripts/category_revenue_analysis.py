
import pandas as pd
from sqlalchemy import create_engine
from urllib.parse import quote_plus
from pathlib import Path

# Database connection
username = "root"
password = quote_plus("reshma@21")

engine = create_engine(
    f"mysql+pymysql://{username}:{password}@localhost:3306/novacart_db"
)

query = """
SELECT
    c.category_name,
    COUNT(DISTINCT o.order_id) AS total_orders,
    ROUND(SUM(oi.quantity * oi.unit_price), 2) AS gross_sales,
    ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount / 100)), 2)
        AS discounted_sales
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
JOIN categories c ON p.category_id = c.category_id
JOIN orders o ON oi.order_id = o.order_id
GROUP BY c.category_name
ORDER BY discounted_sales DESC;
"""

df = pd.read_sql(query, engine)

print("\nCATEGORY-WISE REVENUE ANALYSIS")
print(df.to_string(index=False))

output_path = Path("python/data/processed")
output_path.mkdir(parents=True, exist_ok=True)
df.to_csv(output_path / "category_revenue_analysis.csv", index=False)

print("\nAnalysis saved to category_revenue_analysis.csv")

engine.dispose()
