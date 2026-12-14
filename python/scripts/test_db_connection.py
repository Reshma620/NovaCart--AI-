import pandas as pd
from sqlalchemy import create_engine, text
from urllib.parse import quote_plus

username = "root"
password = quote_plus("reshma@21")
host = "localhost"
database = "novacart_db"

connection_string = (
    f"mysql+pymysql://{username}:{password}"
    f"@{host}:3306/{database}"
)

engine = create_engine(connection_string)

try:
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT COUNT(*) FROM orders")
        )
        total_orders = result.scalar()

    print("MySQL connection successful!")
    print("Total orders:", total_orders)

except Exception as error:
    print("Connection failed:", error)
