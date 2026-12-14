
from pathlib import Path
import os
import sys

import mysql.connector
import pandas as pd


# =====================================================
# CONFIGURATION
# =====================================================
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "python" / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": os.getenv("NOVACART_DB_PASSWORD", ""),
    "database": "novacart_db",
}

if not DB_CONFIG["password"]:
    sys.exit(
        "ERROR: NOVACART_DB_PASSWORD is missing. "
        "Set it in this terminal and rerun."
    )


def save_csv(df, filename):
    path = OUT / filename
    df.to_csv(path, index=False)
    print(f"Saved: {filename} ({len(df):,} rows)")


def main():
    connection = None

    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        print("Connected to novacart_db.")

        # Load products and categories.
        products = pd.read_sql(
            """
            SELECT
                product_id,
                category_id,
                product_name,
                brand,
                cost_price,
                selling_price,
                stock_quantity,
                reorder_level,
                popularity_score,
                product_status
            FROM products
            """,
            connection,
        )

        categories = pd.read_sql(
            """
            SELECT category_id, category_name
            FROM categories
            """,
            connection,
        )

        # Load delivered item sales for a simple demand estimate.
        # Recent 90 days are measured relative to the latest order date.
        orders = pd.read_sql(
            """
            SELECT order_id, order_date, order_status
            FROM orders
            """,
            connection,
        )

        items = pd.read_sql(
            """
            SELECT order_id, product_id, quantity
            FROM order_items
            """,
            connection,
        )

        if products.empty:
            print("No products found.")
            return

        # -------------------------------------------------
        # CLEAN DATA
        # -------------------------------------------------
        for col in [
            "stock_quantity",
            "reorder_level",
            "cost_price",
            "selling_price",
            "popularity_score",
        ]:
            products[col] = pd.to_numeric(
                products[col], errors="coerce"
            )

        items["quantity"] = pd.to_numeric(
            items["quantity"], errors="coerce"
        )

        orders["order_date"] = pd.to_datetime(
            orders["order_date"], errors="coerce"
        )

        products = products.merge(
            categories,
            on="category_id",
            how="left",
            validate="many_to_one",
        )

        products["category_name"] = products[
            "category_name"
        ].fillna("Unknown")

        # -------------------------------------------------
        # DEMAND WINDOW
        # -------------------------------------------------
        valid_orders = orders[
            orders["order_status"].astype(str).str.strip().str.lower()
            .eq("delivered")
            & orders["order_date"].notna()
        ].copy()

        if valid_orders.empty:
            print("No dated delivered orders found.")
            return

        latest_date = valid_orders["order_date"].max()
        window_start = latest_date - pd.Timedelta(days=89)

        recent_orders = valid_orders[
            valid_orders["order_date"].between(
                window_start, latest_date
            )
        ]

        recent_items = items.merge(
            recent_orders[["order_id", "order_date"]],
            on="order_id",
            how="inner",
            validate="many_to_one",
        )

        recent_demand = (
            recent_items.groupby("product_id")
            .agg(
                units_sold_90d=("quantity", "sum"),
                selling_days=("order_date", "nunique"),
            )
            .reset_index()
        )

        # Use actual calendar window length based on available data.
        observed_days = max(
            1, (latest_date.normalize() - window_start.normalize()).days + 1
        )

        # -------------------------------------------------
        # INVENTORY ANALYSIS
        # -------------------------------------------------
        report = products.merge(
            recent_demand,
            on="product_id",
            how="left",
            validate="one_to_one",
        )

        report["units_sold_90d"] = (
            report["units_sold_90d"].fillna(0)
        )
        report["selling_days"] = report["selling_days"].fillna(0)

        report["avg_daily_demand"] = (
            report["units_sold_90d"] / observed_days
        )

        report["days_of_inventory"] = (
            report["stock_quantity"]
            / report["avg_daily_demand"].replace(0, pd.NA)
        )

        report["stock_value_at_cost"] = (
            report["stock_quantity"] * report["cost_price"]
        )

        report["potential_sales_value"] = (
            report["stock_quantity"] * report["selling_price"]
        )

        report["reorder_gap"] = (
            report["reorder_level"] - report["stock_quantity"]
        ).clip(lower=0)

        def classify_stock(row):
            stock = row["stock_quantity"]
            reorder = row["reorder_level"]
            daily_demand = row["avg_daily_demand"]
            days_left = row["days_of_inventory"]

            if pd.isna(stock):
                return "Unknown Stock"
            if stock < 0:
                return "Invalid Stock"
            if stock == 0 and daily_demand > 0:
                return "Stockout"
            if stock == 0:
                return "Out of Stock"
            if pd.notna(reorder) and stock <= reorder:
                return "Reorder Now"
            if daily_demand > 0 and pd.notna(days_left) and days_left <= 7:
                return "Critical: Under 7 Days"
            if daily_demand > 0 and pd.notna(days_left) and days_left <= 14:
                return "Low: Under 14 Days"
            return "Healthy"

        report["inventory_status"] = report.apply(
            classify_stock, axis=1
        )

        report["estimated_reorder_quantity"] = (
            (
                report["avg_daily_demand"] * 30
                - report["stock_quantity"].fillna(0)
            ).clip(lower=0).round().astype("Int64")
        )

        # -------------------------------------------------
        # SAVE PRODUCT INVENTORY REPORT
        # -------------------------------------------------
        report = report.sort_values(
            ["inventory_status", "days_of_inventory"],
            na_position="last",
        )

        save_csv(report, "inventory_stockout_analysis.csv")

        # -------------------------------------------------
        # CATEGORY SUMMARY
        # -------------------------------------------------
        category_summary = (
            report.groupby("category_name", dropna=False)
            .agg(
                products=("product_id", "nunique"),
                total_stock_units=("stock_quantity", "sum"),
                total_stock_value_at_cost=("stock_value_at_cost", "sum"),
                units_sold_90d=("units_sold_90d", "sum"),
                products_at_reorder=(
                    "inventory_status",
                    lambda s: int(
                        s.isin([
                            "Reorder Now",
                            "Stockout",
                            "Out of Stock",
                            "Critical: Under 7 Days",
                        ]).sum()
                    ),
                ),
            )
            .reset_index()
            .sort_values("products_at_reorder", ascending=False)
        )

        save_csv(
            category_summary,
            "inventory_category_summary.csv",
        )

        # -------------------------------------------------
        # REORDER LIST
        # -------------------------------------------------
        reorder_statuses = [
            "Stockout",
            "Out of Stock",
            "Reorder Now",
            "Critical: Under 7 Days",
            "Low: Under 14 Days",
        ]

        reorder_list = report[
            report["inventory_status"].isin(reorder_statuses)
        ].copy()

        reorder_list = reorder_list.sort_values(
            ["inventory_status", "estimated_reorder_quantity"],
            ascending=[True, False],
        )

        save_csv(reorder_list, "inventory_reorder_recommendations.csv")

        # -------------------------------------------------
        # SUMMARY
        # -------------------------------------------------
        print("\n========== INVENTORY & STOCKOUT ANALYSIS ==========")
        print(f"Products analysed: {len(report):,}")
        print(f"Demand window: {window_start.date()} to {latest_date.date()}")
        print(f"Observed days: {observed_days}")

        print("\nInventory status counts:")
        print(
            report["inventory_status"]
            .value_counts(dropna=False)
            .to_string()
        )

        print(
            "\nTotal stock units: "
            f"{report['stock_quantity'].sum():,.0f}"
        )

        print(
            "Stock value at recorded cost: "
            f"₹{report['stock_value_at_cost'].sum():,.2f}"
        )

        print(
            "\nProducts needing attention: "
            f"{len(reorder_list):,}"
        )

        print("\nTop 10 products needing attention:")
        display_columns = [
            "product_id",
            "product_name",
            "category_name",
            "stock_quantity",
            "reorder_level",
            "units_sold_90d",
            "avg_daily_demand",
            "days_of_inventory",
            "inventory_status",
            "estimated_reorder_quantity",
        ]
        print(
            reorder_list[display_columns]
            .head(10)
            .to_string(index=False)
        )

        print(f"\nReports saved to: {OUT}")
        print(
            "\nNote: demand uses the latest 90-day delivered sales "
            "window. Reorder quantities are planning estimates, "
            "not purchase orders."
        )

    except Exception as exc:
        print(f"\nERROR: {exc}")
        raise

    finally:
        if connection is not None and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    main()
