
import os
import sys
from pathlib import Path

import mysql.connector
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "data" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

PRODUCT_REPORT = OUTPUT_DIR / "product_return_analysis.csv"
CATEGORY_REPORT = OUTPUT_DIR / "category_return_analysis.csv"
REASON_REPORT = OUTPUT_DIR / "return_reason_analysis.csv"
STATUS_REPORT = OUTPUT_DIR / "return_status_analysis.csv"
SUMMARY_REPORT = OUTPUT_DIR / "returns_business_summary.csv"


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


def main():
    connection = None
    cursor = None

    try:
        print("\nConnecting to NovaCart database...")

        connection = connect_database()
        cursor = connection.cursor()

        # One row per product within each returned order.
        # Aggregate returned orders first to avoid multiplying
        # refund amounts when an order contains multiple products.
        query = """
            SELECT
                oi.product_id,
                p.product_name,
                c.category_name,
                COUNT(DISTINCT oi.order_id) AS product_orders,
                COALESCE(SUM(oi.quantity), 0) AS units_ordered,
                COALESCE(SUM(oi.total_amount), 0) AS item_sales_amount,
                COALESCE(ret.return_orders, 0) AS return_orders,
                COALESCE(ret.return_records, 0) AS return_records,
                COALESCE(ret.refund_amount, 0) AS refund_amount
            FROM order_items oi
            JOIN orders o
                ON oi.order_id = o.order_id
            LEFT JOIN products p
                ON oi.product_id = p.product_id
            LEFT JOIN categories c
                ON p.category_id = c.category_id
            LEFT JOIN (
                SELECT
                    order_id,
                    COUNT(*) AS return_records,
                    SUM(
                        CASE
                            WHEN LOWER(COALESCE(return_status, ''))
                                 IN ('approved', 'completed', 'processed')
                            THEN COALESCE(refund_amount, 0)
                            ELSE 0
                        END
                    ) AS refund_amount,
                    1 AS return_orders
                FROM returns
                GROUP BY order_id
            ) ret
                ON oi.order_id = ret.order_id
            WHERE LOWER(COALESCE(o.order_status, '')) <> 'cancelled'
              AND LOWER(COALESCE(o.order_status, '')) <> 'canceled'
            GROUP BY
                oi.product_id,
                p.product_name,
                c.category_name,
                ret.return_orders,
                ret.return_records,
                ret.refund_amount
        """

        cursor.execute(query)
        rows = cursor.fetchall()
        columns = [item[0] for item in cursor.description]
        product_order = pd.DataFrame(rows, columns=columns)

        if product_order.empty:
            raise RuntimeError("No order-item records found.")

        numeric_columns = [
            "product_orders",
            "units_ordered",
            "item_sales_amount",
            "return_orders",
            "return_records",
            "refund_amount",
        ]

        for column in numeric_columns:
            product_order[column] = pd.to_numeric(
                product_order[column], errors="coerce"
            ).fillna(0)

        # Aggregate to product level. Return data is associated
        # with orders, so an order with several products may
        # count as a return for each product in that order.
        product_report = (
            product_order.groupby(
                ["product_id", "product_name", "category_name"],
                dropna=False,
                as_index=False,
            )
            .agg(
                orders=("product_orders", "sum"),
                units_ordered=("units_ordered", "sum"),
                item_sales_amount=("item_sales_amount", "sum"),
                return_order_links=("return_orders", "sum"),
                return_records_linked=("return_records", "sum"),
                allocated_refund_amount=("refund_amount", "sum"),
            )
        )

        product_report["return_order_rate_pct"] = (
            product_report["return_order_links"]
            / product_report["orders"].replace(0, pd.NA)
            * 100
        ).fillna(0).round(2)

        product_report["refund_to_item_sales_pct"] = (
            product_report["allocated_refund_amount"]
            / product_report["item_sales_amount"].replace(0, pd.NA)
            * 100
        ).fillna(0).round(2)

        product_report = product_report.sort_values(
            ["return_order_rate_pct", "return_order_links"],
            ascending=False,
        )

        product_report.to_csv(PRODUCT_REPORT, index=False)

        # Category roll-up. These are order-level associations,
        # not exact returned units, because returns has no product_id.
        category_report = (
            product_report.groupby(
                "category_name", dropna=False, as_index=False
            )
            .agg(
                products=("product_id", "nunique"),
                orders=("orders", "sum"),
                item_sales_amount=("item_sales_amount", "sum"),
                return_order_links=("return_order_links", "sum"),
                allocated_refund_amount=("allocated_refund_amount", "sum"),
            )
        )

        category_report["return_order_rate_pct"] = (
            category_report["return_order_links"]
            / category_report["orders"].replace(0, pd.NA)
            * 100
        ).fillna(0).round(2)

        category_report["refund_to_item_sales_pct"] = (
            category_report["allocated_refund_amount"]
            / category_report["item_sales_amount"].replace(0, pd.NA)
            * 100
        ).fillna(0).round(2)

        category_report = category_report.sort_values(
            "allocated_refund_amount", ascending=False
        )
        category_report.to_csv(CATEGORY_REPORT, index=False)

        # Return reason report
        cursor.execute("""
            SELECT
                COALESCE(NULLIF(TRIM(return_reason), ''), 'Unknown')
                    AS return_reason,
                COUNT(*) AS return_records,
                COUNT(DISTINCT order_id) AS affected_orders,
                SUM(COALESCE(refund_amount, 0)) AS recorded_refund_amount
            FROM returns
            GROUP BY COALESCE(NULLIF(TRIM(return_reason), ''), 'Unknown')
            ORDER BY return_records DESC
        """)
        reason_rows = cursor.fetchall()
        reason_columns = [item[0] for item in cursor.description]
        reason_report = pd.DataFrame(reason_rows, columns=reason_columns)
        reason_report.to_csv(REASON_REPORT, index=False)

        # Return status report
        cursor.execute("""
            SELECT
                COALESCE(NULLIF(TRIM(return_status), ''), 'Unknown')
                    AS return_status,
                COUNT(*) AS return_records,
                COUNT(DISTINCT order_id) AS affected_orders,
                SUM(COALESCE(refund_amount, 0)) AS recorded_refund_amount
            FROM returns
            GROUP BY COALESCE(NULLIF(TRIM(return_status), ''), 'Unknown')
            ORDER BY return_records DESC
        """)
        status_rows = cursor.fetchall()
        status_columns = [item[0] for item in cursor.description]
        status_report = pd.DataFrame(status_rows, columns=status_columns)
        status_report.to_csv(STATUS_REPORT, index=False)

        # Overall return-table totals; recorded refunds are
        # kept separate from approved/completed refund estimates.
        cursor.execute("""
            SELECT
                COUNT(*) AS total_return_records,
                COUNT(DISTINCT order_id) AS unique_return_orders,
                SUM(COALESCE(refund_amount, 0)) AS recorded_refunds,
                SUM(
                    CASE
                        WHEN LOWER(COALESCE(return_status, ''))
                             IN ('approved', 'completed', 'processed')
                        THEN COALESCE(refund_amount, 0)
                        ELSE 0
                    END
                ) AS approved_or_processed_refunds
            FROM returns
        """)
        overall = cursor.fetchone()
        overall_columns = [item[0] for item in cursor.description]

        summary = pd.DataFrame(
            [
                {
                    "metric": name,
                    "value": value,
                }
                for name, value in zip(overall_columns, overall)
            ]
        )
        summary.to_csv(SUMMARY_REPORT, index=False)

        print("\n========== PRODUCT RETURNS ANALYSIS ==========")
        print(f"Products analysed: {product_report['product_id'].nunique()}")
        print(f"Categories analysed: {category_report['category_name'].nunique()}")
        print(f"Return records: {overall[0]}")
        print(f"Unique return orders: {overall[1]}")
        print(f"Recorded refunds: Rs {float(overall[2] or 0):,.2f}")
        print(
            "Approved/processed refunds: "
            f"Rs {float(overall[3] or 0):,.2f}"
        )

        print("\nTop 10 products by linked return-order rate:")
        print(
            product_report[
                [
                    "product_id",
                    "product_name",
                    "category_name",
                    "orders",
                    "return_order_links",
                    "return_order_rate_pct",
                    "allocated_refund_amount",
                ]
            ].head(10).to_string(index=False)
        )

        print("\nCategory analysis:")
        print(
            category_report[
                [
                    "category_name",
                    "products",
                    "orders",
                    "return_order_links",
                    "return_order_rate_pct",
                    "allocated_refund_amount",
                ]
            ].to_string(index=False)
        )

        print("\nReturn reasons:")
        print(reason_report.to_string(index=False))

        print("\nReturn statuses:")
        print(status_report.to_string(index=False))

        print("\nSaved reports:")
        for path in [
            PRODUCT_REPORT,
            CATEGORY_REPORT,
            REASON_REPORT,
            STATUS_REPORT,
            SUMMARY_REPORT,
        ]:
            print(path)

        print(
            "\nIMPORTANT: returns are linked by order_id, not product_id. "
            "Product/category return rates are order-level associations, "
            "not verified product-specific return rates. "
            "Refund allocation may be duplicated across products in "
            "multi-product orders. Do not interpret it as exact product "
            "refund impact."
        )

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
