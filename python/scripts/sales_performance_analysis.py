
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
    COUNT(*) AS total_orders,
    ROUND(SUM(final_amount), 2) AS total_revenue,
    ROUND(AVG(final_amount), 2) AS average_order_value,
    ROUND(MIN(final_amount), 2) AS minimum_order_value,
    ROUND(MAX(final_amount), 2) AS maximum_order_value
FROM orders;
"""

df = pd.read_sql(query, engine)

print("\n=== NOVACART AI: SALES PERFORMANCE ===")
print(df.to_string(index=False))

output_path = Path("python/data/processed")
output_path.mkdir(parents=True, exist_ok=True)

df.to_csv(
    output_path / "sales_performance_analysis.csv",
    index=False
)

print("\nSaved sales_performance_analysis.csv")

engine.dispose()
