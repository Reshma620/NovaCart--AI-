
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
    "payment_method_analysis": """
        SELECT
            payment_method,
            COUNT(*) AS total_transactions,
            ROUND(SUM(payment_amount), 2) AS total_payment_amount
        FROM payments
        GROUP BY payment_method
        ORDER BY total_transactions DESC
    """,
    "payment_status_analysis": """
        SELECT
            payment_status,
            COUNT(*) AS total_transactions,
            ROUND(SUM(payment_amount), 2) AS total_payment_amount
        FROM payments
        GROUP BY payment_status
        ORDER BY total_transactions DESC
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

    print("\nPayment reports saved successfully!")

finally:
    engine.dispose()
