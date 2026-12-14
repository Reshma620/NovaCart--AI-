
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
    p.product_id,
    p.product_name,
    SUM(oi.quantity) AS units_sold,
    ROUND(SUM(oi.quantity * oi.unit_price), 2) AS gross_sales
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
GROUP BY p.product_id, p.product_name
ORDER BY gross_sales DESC;
"""

df = pd.read_sql(query, engine)

print("\nTOP 10 PRODUCTS BY GROSS SALES")
print(df.head(10).to_string(index=False))

output_path = Path("python/data/processed")
output_path.mkdir(parents=True, exist_ok=True)

df.to_csv(output_path / "product_performance_analysis.csv", index=False)

print("\nTotal products analyzed:", len(df))
print("Saved product_performance_analysis.csv")

engine.dispose()
