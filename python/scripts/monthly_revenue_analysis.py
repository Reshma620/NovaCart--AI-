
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

# Analyze monthly business performance
query = """
SELECT
    DATE_FORMAT(order_date, '%%Y-%%m') AS month,
    COUNT(*) AS total_orders,
    ROUND(SUM(final_amount), 2) AS monthly_revenue,
    ROUND(AVG(final_amount), 2) AS average_order_value
FROM orders
GROUP BY DATE_FORMAT(order_date, '%%Y-%%m')
ORDER BY month;
"""

df = pd.read_sql(query, engine)

# Display results
print("\nMONTHLY REVENUE ANALYSIS")
print(df.to_string(index=False))

# Save results to CSV
output_path = Path("python/data/processed")
output_path.mkdir(parents=True, exist_ok=True)

df.to_csv(output_path / "monthly_revenue_analysis.csv", index=False)

print("\nAnalysis completed!")
print("CSV file saved:", output_path / "monthly_revenue_analysis.csv")

engine.dispose()
