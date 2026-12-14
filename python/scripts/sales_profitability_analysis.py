
from pathlib import Path
import os
import sys

import mysql.connector
import pandas as pd


# =========================================================
# 1. CONFIGURATION
# =========================================================
PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "python" / "data" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": os.getenv("NOVACART_DB_PASSWORD", ""),
    "database": "novacart_db",
}

if not DB_CONFIG["password"]:
    sys.exit(
        "ERROR: NOVACART_DB_PASSWORD is missing. "
        "Set it securely in this terminal before running."
    )


def save_csv(df, filename):
    path = OUTPUT_DIR / filename
    df.to_csv(path, index=False)
    print(f"Saved: {filename} ({len(df):,} rows)")


def build_profit_report(data, group_columns):
    """Aggregate revenue and report profit only for known costs."""
    result = (
        data.groupby(group_columns, dropna=False)
        .agg(
            orders=("order_id", "nunique"),
            order_items=("order_item_id", "nunique"),
            units_sold=("quantity", "sum"),
            revenue=("revenue", "sum"),
            item_discount_amount=("item_discount_amount", "sum"),
            items_with_cost=("cost_available", "sum"),
            items_missing_cost=(
                "cost_available", lambda s: int((~s).sum())
            ),
            revenue_with_known_cost=("revenue_with_known_cost", "sum"),
            cogs_for_known_cost_items=("known_item_cogs", "sum"),
            profit_on_known_cost_items=("known_item_profit", "sum"),
        )
        .reset_index()
    )

    result["cost_coverage_pct"] = (
        result["items_with_cost"]
        / result["order_items"].replace(0, pd.NA)
        * 100
    )

    result["margin_on_known_cost_items_pct"] = (
        result["profit_on_known_cost_items"]
        / result["revenue_with_known_cost"].replace(0, pd.NA)
        * 100
    )

    # Do not label partial-cost profit as total profit.
    result["profit_is_complete"] = result["items_missing_cost"].eq(0)
    result["complete_estimated_gross_profit"] = (
        result["profit_on_known_cost_items"].where(
            result["profit_is_complete"]
        )
    )

    return result


def main():
    connection = None

    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        print("Connected to novacart_db.")

        # -------------------------------------------------
        # 2. LOAD DATA
        # Rename discounts at source to avoid merge collisions.
        # -------------------------------------------------
        orders = pd.read_sql(
            """
            SELECT
                order_id,
                order_date,
                order_status,
                payment_status,
                order_amount,
                discount_percentage AS order_discount_percentage,
                discount_amount AS order_discount_amount,
                final_amount
            FROM orders
            """,
            connection,
        )

        items = pd.read_sql(
            """
            SELECT
                order_item_id,
                order_id,
                product_id,
                quantity,
                unit_price,
                discount_percentage AS item_discount_percentage,
                discount_amount AS item_discount_amount,
                total_amount
            FROM order_items
            """,
            connection,
        )

        products = pd.read_sql(
            """
            SELECT
                product_id,
                category_id,
                product_name,
                brand,
                cost_price,
                selling_price,
                profit_margin,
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

        if orders.empty or items.empty:
            print("No orders or order-item data found.")
            return

        # -------------------------------------------------
        # 3. CONVERT TYPES
        # -------------------------------------------------
        numeric_columns = {
            "orders": [
                "order_amount", "order_discount_percentage",
                "order_discount_amount", "final_amount",
            ],
            "items": [
                "quantity", "unit_price", "item_discount_percentage",
                "item_discount_amount", "total_amount",
            ],
            "products": [
                "cost_price", "selling_price", "profit_margin",
            ],
        }

        for frame_name, columns in numeric_columns.items():
            frame = {
                "orders": orders,
                "items": items,
                "products": products,
            }[frame_name]

            for column in columns:
                frame[column] = pd.to_numeric(
                    frame[column], errors="coerce"
                )

        orders["order_date"] = pd.to_datetime(
            orders["order_date"], errors="coerce"
        )

        # -------------------------------------------------
        # 4. JOIN TABLES
        # -------------------------------------------------
        df = items.merge(
            orders,
            on="order_id",
            how="left",
            validate="many_to_one",
        )

        df = df.merge(
            products,
            on="product_id",
            how="left",
            validate="many_to_one",
        )

        df = df.merge(
            categories,
            on="category_id",
            how="left",
            validate="many_to_one",
        )

        df["product_name"] = df["product_name"].fillna("Unknown")
        df["category_name"] = df["category_name"].fillna("Unknown")

        # -------------------------------------------------
        # 5. DATA QUALITY CHECKS
        # -------------------------------------------------
        duplicate_item_ids = int(
            items["order_item_id"].duplicated().sum()
        )

        unmatched_order_items = int(df["order_date"].isna().sum())

        unmatched_products = int(
            df["product_name"].eq("Unknown").sum()
        )

        # Check line total against quantity * unit price
        # minus the recorded ITEM discount.
        df["expected_line_amount"] = (
            df["quantity"] * df["unit_price"]
            - df["item_discount_amount"].fillna(0)
        )

        df["line_amount_difference"] = (
            df["total_amount"] - df["expected_line_amount"]
        )

        # The stored line total is the revenue source.
        df["revenue"] = df["total_amount"]

        # Cost is current product cost, not historical purchase cost.
        df["cost_available"] = (
            df["cost_price"].notna()
            & df["quantity"].notna()
        )

        df["known_item_cogs"] = (
            df["quantity"] * df["cost_price"]
        ).where(df["cost_available"])

        df["known_item_profit"] = (
            df["revenue"] - df["known_item_cogs"]
        ).where(df["cost_available"] & df["revenue"].notna())

        df["revenue_with_known_cost"] = df["revenue"].where(
            df["cost_available"]
        )

        # -------------------------------------------------
        # 6. DELIVERED SALES ONLY
        # Exclude cancelled, returned, shipped and other statuses.
        # -------------------------------------------------
        status = (
            df["order_status"].astype(str).str.strip().str.lower()
        )

        sales = df.loc[status.eq("delivered")].copy()

        if sales.empty:
            print("No delivered order items found.")
            return

        total_revenue = sales["revenue"].sum(min_count=1)
        cost_mask = sales["cost_available"]
        known_cost_revenue = sales["revenue_with_known_cost"].sum(
            min_count=1
        )
        known_cogs = sales["known_item_cogs"].sum(min_count=1)

        if pd.notna(known_cost_revenue) and pd.notna(known_cogs):
            known_cost_profit = known_cost_revenue - known_cogs
        else:
            known_cost_profit = None

        # -------------------------------------------------
        # 7. OVERALL SALES SUMMARY
        # -------------------------------------------------
        summary = pd.DataFrame([{
            "delivered_order_items": len(sales),
            "unique_delivered_orders": sales["order_id"].nunique(),
            "unique_products_sold": sales["product_id"].nunique(),
            "units_sold": sales["quantity"].sum(),
            "item_revenue": total_revenue,
            "recorded_item_discount_amount": (
                sales["item_discount_amount"].sum()
            ),
            "items_with_cost": int(cost_mask.sum()),
            "items_missing_cost": int((~cost_mask).sum()),
            "cost_coverage_pct": cost_mask.mean() * 100,
            "revenue_with_known_cost": known_cost_revenue,
            "cogs_for_known_cost_items": known_cogs,
            "profit_on_known_cost_items": known_cost_profit,
            "margin_on_known_cost_items_pct": (
                known_cost_profit / known_cost_revenue * 100
                if known_cost_profit is not None
                and pd.notna(known_cost_revenue)
                and known_cost_revenue != 0
                else None
            ),
            "line_amount_mismatch_count": int(
                sales["line_amount_difference"]
                .abs().gt(0.01).fillna(False).sum()
            ),
        }])

        save_csv(summary, "sales_profitability_summary.csv")

        # -------------------------------------------------
        # 8. ORDER-LEVEL RECONCILIATION
        # Compare order totals with summed item totals.
        # Never add these two revenue sources together.
        # -------------------------------------------------
        delivered_orders = orders[
            orders["order_status"].astype(str).str.strip().str.lower()
            .eq("delivered")
        ].copy()

        item_totals = (
            sales.groupby("order_id", as_index=False)
            .agg(item_revenue=("revenue", "sum"))
        )

        reconciliation = delivered_orders[
            [
                "order_id", "order_date", "order_amount",
                "order_discount_amount", "final_amount",
            ]
        ].merge(
            item_totals,
            on="order_id",
            how="outer",
            indicator=True,
            validate="one_to_one",
        )

        reconciliation["item_minus_final_amount"] = (
            reconciliation["item_revenue"]
            - reconciliation["final_amount"]
        )

        reconciliation["order_amount_minus_item_revenue"] = (
            reconciliation["order_amount"]
            - reconciliation["item_revenue"]
        )

        save_csv(
            reconciliation,
            "sales_order_reconciliation.csv",
        )

        # -------------------------------------------------
        # 9. PRODUCT PROFITABILITY
        # -------------------------------------------------
        product_report = build_profit_report(
            sales,
            ["product_id", "product_name", "category_name"],
        ).sort_values("revenue", ascending=False)

        save_csv(
            product_report,
            "product_profitability_analysis.csv",
        )

        # -------------------------------------------------
        # 10. CATEGORY PROFITABILITY
        # -------------------------------------------------
        category_report = build_profit_report(
            sales,
            ["category_name"],
        ).sort_values("revenue", ascending=False)

        save_csv(
            category_report,
            "category_profitability_analysis.csv",
        )

        # -------------------------------------------------
        # 11. MONTHLY SALES & PROFITABILITY
        # -------------------------------------------------
        monthly_sales = sales.dropna(subset=["order_date"]).copy()
        monthly_sales["month"] = (
            monthly_sales["order_date"].dt.to_period("M").astype(str)
        )

        monthly_report = build_profit_report(
            monthly_sales,
            ["month"],
        ).sort_values("month")

        save_csv(
            monthly_report,
            "monthly_sales_profitability.csv",
        )

        # -------------------------------------------------
        # 12. ORDER STATUS SUMMARY
        # -------------------------------------------------
        status_report = (
            orders.assign(
                order_status=orders["order_status"].fillna("Unknown")
            )
            .groupby("order_status", dropna=False)
            .agg(
                orders=("order_id", "nunique"),
                order_amount=("order_amount", "sum"),
                order_discount_amount=("order_discount_amount", "sum"),
                final_amount=("final_amount", "sum"),
            )
            .reset_index()
            .sort_values("orders", ascending=False)
        )

        save_csv(status_report, "sales_order_status_summary.csv")

        # -------------------------------------------------
        # 13. DATA QUALITY REPORT
        # -------------------------------------------------
        quality_report = pd.DataFrame([
            {
                "check": "Duplicate order_item_id in source",
                "value": duplicate_item_ids,
            },
            {
                "check": "Order items without matched order date",
                "value": unmatched_order_items,
            },
            {
                "check": "Order items without matched product",
                "value": unmatched_products,
            },
            {
                "check": "Delivered items with missing revenue",
                "value": int(sales["revenue"].isna().sum()),
            },
            {
                "check": "Delivered items with missing cost",
                "value": int((~sales["cost_available"]).sum()),
            },
            {
                "check": "Delivered lines differing from expected total > ₹0.01",
                "value": int(
                    sales["line_amount_difference"]
                    .abs().gt(0.01).fillna(False).sum()
                ),
            },
        ])

        save_csv(quality_report, "sales_data_quality_report.csv")

        # -------------------------------------------------
        # 14. TOP / BOTTOM PRODUCTS BY KNOWN-COST PROFIT
        # -------------------------------------------------
        ranked = product_report.sort_values(
            "profit_on_known_cost_items",
            ascending=False,
            na_position="last",
        )

        save_csv(
            ranked.head(10),
            "top_10_products_by_known_cost_profit.csv",
        )

        save_csv(
            ranked.tail(10).sort_values(
                "profit_on_known_cost_items",
                ascending=True,
                na_position="first",
            ),
            "bottom_10_products_by_known_cost_profit.csv",
        )

        # -------------------------------------------------
        # 15. PRINT RESULTS
        # -------------------------------------------------
        print("\n========== NOVACART SALES & PROFITABILITY ==========")
        print(f"Delivered order items: {len(sales):,}")
        print(f"Unique delivered orders: {sales['order_id'].nunique():,}")
        print(f"Units sold: {sales['quantity'].sum():,.0f}")

        if pd.notna(total_revenue):
            print(f"Recorded item revenue: ₹{total_revenue:,.2f}")
        else:
            print("Recorded item revenue: unavailable")

        print(
            f"Items with known cost: {cost_mask.sum():,} "
            f"({cost_mask.mean() * 100:.2f}%)"
        )

        if known_cost_profit is not None:
            print(f"Revenue on known-cost items: ₹{known_cost_revenue:,.2f}")
            print(f"COGS on known-cost items: ₹{known_cogs:,.2f}")
            print(f"Profit on known-cost items: ₹{known_cost_profit:,.2f}")

            if known_cost_revenue:
                print(
                    "Margin on known-cost items: "
                    f"{known_cost_profit / known_cost_revenue * 100:.2f}%"
                )

        print("\nTop 5 categories by item revenue:")
        print(
            category_report[
                [
                    "category_name",
                    "revenue",
                    "profit_on_known_cost_items",
                    "cost_coverage_pct",
                ]
            ].head(5).to_string(index=False)
        )

        print(f"\nReports saved in:\n{OUTPUT_DIR}")
        print(
            "\nNote: profit is an estimate using current product costs. "
            "It excludes operating expenses and separately recorded refunds."
        )

    except Exception as exc:
        print(f"\nERROR: {exc}")
        raise

    finally:
        if connection is not None and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    main()
