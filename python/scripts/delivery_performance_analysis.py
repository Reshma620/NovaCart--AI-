
import pandas as pd
from sqlalchemy import create_engine
from urllib.parse import quote_plus
from pathlib import Path

username = "root"
password = quote_plus("reshma@21")

engine = create_engine(
    f"mysql+pymysql://{username}:{password}@localhost:3306/novacart_db"
)

queries = {
    "delivery_status": """
        SELECT shipment_status, COUNT(*) AS total_shipments
        FROM shipments
        GROUP BY shipment_status
        ORDER BY total_shipments DESC
    """,
    "carrier_performance": """
        SELECT
            carrier,
            COUNT(*) AS total_shipments,
            ROUND(AVG(delivery_days), 2) AS average_delivery_days,
            SUM(CASE
                WHEN actual_delivery_date > estimated_delivery_date
                THEN 1 ELSE 0
            END) AS delayed_shipments,
            ROUND(
                100.0 * SUM(CASE
                    WHEN actual_delivery_date > estimated_delivery_date
                    THEN 1 ELSE 0
                END) / COUNT(*),
                2
            ) AS delay_rate_percent
        FROM shipments
        WHERE actual_delivery_date IS NOT NULL
          AND estimated_delivery_date IS NOT NULL
        GROUP BY carrier
        ORDER BY delay_rate_percent DESC
    """
}

output_path = Path("python/data/processed")
output_path.mkdir(parents=True, exist_ok=True)

try:
    for name, query in queries.items():
        df = pd.read_sql(query, engine)
        print(f"\n=== {name.upper()} ===")
        print(df.to_string(index=False))
        df.to_csv(output_path / f"{name}.csv", index=False)

    print("\nDelivery analysis reports saved successfully!")

finally:
    engine.dispose()
