
import os
import sys
from pathlib import Path

import mysql.connector
import pandas as pd


# --------------------------------------------------
# NOVACART AI: CUSTOMER SEGMENTATION USING RFM
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "data" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SEGMENTS_FILE = OUTPUT_DIR / "customer_rfm_segments.csv"
SUMMARY_FILE = OUTPUT_DIR / "customer_segment_summary.csv"


def connect_database():
    password = os.getenv("NOVACART_DB_PASSWORD")

    if not password:
        raise RuntimeError(
            "NOVACART_DB_PASSWORD is missing. "
            "Set it in this terminal before running the script."
        )

    return mysql.connector.connect(
        host="localhost",
        user="root",
        password=password,
        database="novacart_db",
    )


def assign_segment(row):
    r = row["R_score"]
    f = row["F_score"]
    m = row["M_score"]

    if r >= 3 and f >= 3 and m >= 3:
        return "Champions"

    if r >= 2 and f >= 3:
        return "Loyal Customers"

    if r >= 3 and f >= 2:
        return "Potential Loyalists"

    if r >= 3 and f <= 2:
        return "Recent Customers"

    if r <= 2 and f >= 2:
        return "At Risk"

    return "Hibernating"


def main():
    connection = None
    cursor = None

    try:
        print("\nConnecting to NovaCart database...")

        connection = connect_database()
        cursor = connection.cursor()

        query = """
            SELECT
                c.customer_id,
                c.first_name,
                c.last_name,
                c.customer_segment AS existing_segment,
                c.customer_status,
                COUNT(DISTINCT o.order_id) AS frequency,
                COALESCE(SUM(o.final_amount), 0) AS monetary,
                MAX(o.order_date) AS last_purchase_date
            FROM customers c
            LEFT JOIN orders o
                ON c.customer_id = o.customer_id
                AND o.order_status = 'Delivered'
            GROUP BY
                c.customer_id,
                c.first_name,
                c.last_name,
                c.customer_segment,
                c.customer_status
            ORDER BY c.customer_id
        """

        cursor.execute(query)
        rows = cursor.fetchall()
        columns = [item[0] for item in cursor.description]

        df = pd.DataFrame(rows, columns=columns)

        if df.empty:
            raise RuntimeError("No customer records found.")

        df["last_purchase_date"] = pd.to_datetime(
            df["last_purchase_date"], errors="coerce"
        )
        df["frequency"] = pd.to_numeric(
            df["frequency"], errors="coerce"
        ).fillna(0).astype(int)
        df["monetary"] = pd.to_numeric(
            df["monetary"], errors="coerce"
        ).fillna(0.0)

        # Use the latest delivered purchase date in the dataset
        # plus one day as the RFM reference date.
        valid_dates = df["last_purchase_date"].dropna()

        if valid_dates.empty:
            raise RuntimeError(
                "No delivered purchase dates found for RFM analysis."
            )

        reference_date = valid_dates.max().normalize() + pd.Timedelta(days=1)

        df["recency_days"] = (
            reference_date - df["last_purchase_date"].dt.normalize()
        ).dt.days

        # Customers with no delivered purchases receive
        # a high recency value and zero frequency/spend.
        df["recency_days"] = df["recency_days"].fillna(
            (reference_date - pd.Timestamp("2000-01-01")).days
        ).clip(lower=0)

        # Create quartile scores. Rank(method="first") helps
        # handle tied values, including repeated purchase counts.
        if len(df) < 4:
            raise RuntimeError(
                "At least four customers are required for RFM scoring."
            )

        df["R_score"] = pd.qcut(
            df["recency_days"].rank(method="first"),
            q=4,
            labels=[4, 3, 2, 1],
        ).astype(int)

        df["F_score"] = pd.qcut(
            df["frequency"].rank(method="first"),
            q=4,
            labels=[1, 2, 3, 4],
        ).astype(int)

        df["M_score"] = pd.qcut(
            df["monetary"].rank(method="first"),
            q=4,
            labels=[1, 2, 3, 4],
        ).astype(int)

        df["RFM_score"] = (
            df["R_score"].astype(str)
            + df["F_score"].astype(str)
            + df["M_score"].astype(str)
        )

        df["predicted_segment"] = df.apply(assign_segment, axis=1)

        # Prioritize high-value customers in the output.
        df = df.sort_values(
            ["R_score", "F_score", "M_score"],
            ascending=[False, False, False],
        )

        df.to_csv(SEGMENTS_FILE, index=False)

        summary = (
            df.groupby("predicted_segment", as_index=False)
            .agg(
                customer_count=("customer_id", "count"),
                total_revenue=("monetary", "sum"),
                average_spend=("monetary", "mean"),
                average_orders=("frequency", "mean"),
                average_recency_days=("recency_days", "mean"),
            )
            .sort_values("customer_count", ascending=False)
        )

        summary["customer_percentage"] = (
            summary["customer_count"] / len(df) * 100
        ).round(2)

        summary.to_csv(SUMMARY_FILE, index=False)

        print("\n========== RFM ANALYSIS COMPLETE ==========")
        print(f"Customers analysed: {len(df)}")
        print(f"Reference date: {reference_date.date()}")

        print("\nCustomer segment summary:")
        print(
            summary.round(2).to_string(
                index=False,
                formatters={
                    "total_revenue": lambda x: f"Rs {x:,.2f}",
                    "average_spend": lambda x: f"Rs {x:,.2f}",
                },
            )
        )

        print("\nTop 10 customers:")
        print(
            df[
                [
                    "customer_id",
                    "frequency",
                    "monetary",
                    "recency_days",
                    "RFM_score",
                    "predicted_segment",
                ]
            ].head(10).to_string(index=False)
        )

        print(f"\nSaved customer-level results: {SEGMENTS_FILE}")
        print(f"Saved segment summary: {SUMMARY_FILE}")
        print("\nNext: validate these segments before using them for business decisions.")

    except Exception as error:
        print(f"\nERROR: {error}")
        sys.exit(1)

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    main()
