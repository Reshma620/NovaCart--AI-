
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
    "return_reasons": """
        SELECT return_reason, COUNT(*) AS total_returns
        FROM returns
        GROUP BY return_reason
        ORDER BY total_returns DESC
    """,
    "return_status": """
        SELECT return_status, COUNT(*) AS total_returns
        FROM returns
        GROUP BY return_status
        ORDER BY total_returns DESC
    """
}

output_path = Path("python/data/processed")
output_path.mkdir(parents=True, exist_ok=True)

try:
    for report_name, query in queries.items():
        df = pd.read_sql(query, engine)
        print(f"\n=== {report_name.upper()} ===")
        print(df.to_string(index=False))
        df.to_csv(output_path / f"{report_name}.csv", index=False)

    print("\nReturn analysis CSV reports saved successfully!")

finally:
    engine.dispose()
