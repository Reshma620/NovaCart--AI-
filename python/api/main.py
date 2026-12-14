from fastapi.middleware.cors import CORSMiddleware
import os
import csv
import logging
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

import mysql.connector
from fastapi import FastAPI, HTTPException


# ==================================================
# LOGGING
# ==================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ==================================================
# NOVACART AI - FASTAPI APPLICATION
# ==================================================

app = FastAPI(
    title="NovaCart AI API",
    description="Business analytics backend for NovaCart AI",
    version="1.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


# ==================================================
# DATABASE CONNECTION
# ==================================================

def get_db_connection():
    password = os.getenv("NOVACART_DB_PASSWORD")

    if not password:
        raise RuntimeError(
            "NOVACART_DB_PASSWORD environment variable is not set."
        )

    return mysql.connector.connect(
        host=os.getenv("NOVACART_DB_HOST", "127.0.0.1"),
        port=int(os.getenv("NOVACART_DB_PORT", "3306")),
        user=os.getenv("NOVACART_DB_USER", "root"),
        password=password,
        database=os.getenv("NOVACART_DB_NAME", "novacart_db"),
        connection_timeout=5,
    )


# ==================================================
# SHARED HELPERS
# ==================================================

def format_date(value):
    return value.isoformat() if value else None


def execute_query(query, params=None):
    """Execute an analytics query and return dictionary rows."""

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(query, params or ())

        return cursor.fetchall()

    finally:
        if cursor is not None:
            try:
                cursor.close()
            except mysql.connector.Error:
                logger.exception("Failed to close database cursor")

        if connection is not None:
            try:
                if connection.is_connected():
                    connection.close()
            except mysql.connector.Error:
                logger.exception("Failed to close database connection")


# ==================================================
# HOME
# ==================================================

@app.get("/")
def home():
    return {
        "project": "NovaCart AI",
        "message": "Business analytics backend is running!",
        "status": "online",
        "version": "1.3.0",
    }


# ==================================================
# HEALTH CHECK
# ==================================================

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "NovaCart AI API",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ==================================================
# ANALYTICS OVERVIEW
# ==================================================

@app.get("/api/analytics/overview")
def analytics_overview():

    try:
        order_rows = execute_query(
            """
            SELECT
                COUNT(*) AS total_orders,
                COUNT(DISTINCT customer_id) AS ordering_customers,
                COALESCE(SUM(final_amount), 0)
                    AS recorded_order_revenue,
                COALESCE(AVG(final_amount), 0)
                    AS average_order_value
            FROM orders
            """
        )

        customer_rows = execute_query(
            """
            SELECT
                COUNT(*) AS total_customers,
                COALESCE(
                    SUM(
                        CASE
                            WHEN customer_status = 'Active'
                            THEN 1
                            ELSE 0
                        END
                    ), 0
                ) AS active_customers,
                COALESCE(
                    SUM(
                        CASE
                            WHEN customer_status = 'Inactive'
                            THEN 1
                            ELSE 0
                        END
                    ), 0
                ) AS inactive_customers
            FROM customers
            """
        )

        status_rows = execute_query(
            """
            SELECT
                order_status,
                COUNT(*) AS total
            FROM orders
            GROUP BY order_status
            ORDER BY total DESC
            """
        )

        orders = order_rows[0]
        customers = customer_rows[0]

        return {
            "status": "success",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": "novacart_db",

            "orders": {
                "total_orders": int(
                    orders["total_orders"] or 0
                ),
                "ordering_customers": int(
                    orders["ordering_customers"] or 0
                ),
                "recorded_order_revenue": round(
                    float(
                        orders["recorded_order_revenue"] or 0
                    ),
                    2,
                ),
                "average_order_value": round(
                    float(
                        orders["average_order_value"] or 0
                    ),
                    2,
                ),
                "status_breakdown": [
                    {
                        "order_status": row["order_status"],
                        "total": int(row["total"]),
                    }
                    for row in status_rows
                ],
            },

            "customers": {
                "total_customers": int(
                    customers["total_customers"] or 0
                ),
                "active_customers": int(
                    customers["active_customers"] or 0
                ),
                "inactive_customers": int(
                    customers["inactive_customers"] or 0
                ),
            },

            "notes": [
                "Revenue is based on orders.final_amount.",
                "Recorded revenue is not verified net profit.",
                "All order statuses are included unless stated otherwise.",
            ],
        }

    except mysql.connector.Error:
        logger.exception(
            "Overview database query failed"
        )

        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve overview from the database.",
        )

    except RuntimeError:
        logger.exception(
            "Overview database configuration failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Database configuration is incomplete.",
        )


# ==================================================
# CUSTOMER SEGMENTATION
# ==================================================

@app.get("/api/analytics/segments")
def customer_segments():

    csv_path = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "processed"
        / "customer_rfm_segments.csv"
    )

    if not csv_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Customer segmentation CSV not found.",
        )

    try:
        with csv_path.open(
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as file:

            reader = csv.DictReader(file)
            rows = list(reader)

        if not rows:
            return {
                "status": "success",
                "total_customers": 0,
                "segment_column": None,
                "segments": [],
            }

        possible_columns = {
            "segment",
            "customer_segment",
            "predicted_segment",
            "rfm_segment",
        }

        segment_column = next(
            (
                column
                for column in rows[0]
                if column
                and column.strip().lower() in possible_columns
            ),
            None,
        )

        if segment_column is None:
            raise HTTPException(
                status_code=500,
                detail=(
                    "No recognized segment column found in CSV. "
                    "Check the CSV column names."
                ),
            )

        counts = Counter(
            (
                (row.get(segment_column) or "").strip()
                or "Unknown"
            )
            for row in rows
        )

        total_customers = len(rows)

        return {
            "status": "success",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": csv_path.name,
            "total_customers": total_customers,
            "segment_column": segment_column,

            "segments": [
                {
                    "name": name,
                    "customers": count,
                    "percentage": round(
                        count / total_customers * 100,
                        2,
                    ),
                }
                for name, count in counts.most_common()
            ],
        }

    except HTTPException:
        raise

    except (OSError, csv.Error, UnicodeError) as exc:
        logger.exception(
            "Could not read customer segmentation CSV"
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Could not read segmentation CSV: "
                f"{type(exc).__name__}"
            ),
        ) from exc


# ==================================================
# SALES ANALYTICS
# ==================================================

@app.get("/api/analytics/sales")
def sales_analytics():

    try:
        summary_rows = execute_query(
            """
            SELECT
                COUNT(*) AS total_orders,
                COALESCE(SUM(final_amount), 0)
                    AS total_revenue,
                COALESCE(AVG(final_amount), 0)
                    AS average_order_value,
                MIN(order_date) AS first_order_date,
                MAX(order_date) AS last_order_date
            FROM orders
            """
        )

        daily_rows = execute_query(
            """
            SELECT
                DATE(order_date) AS sales_date,
                COUNT(*) AS total_orders,
                COALESCE(SUM(final_amount), 0)
                    AS revenue
            FROM orders
            GROUP BY DATE(order_date)
            ORDER BY sales_date
            """
        )

        status_rows = execute_query(
            """
            SELECT
                order_status,
                COUNT(*) AS total_orders,
                COALESCE(SUM(final_amount), 0)
                    AS revenue
            FROM orders
            GROUP BY order_status
            ORDER BY total_orders DESC
            """
        )

        summary = summary_rows[0]

        return {
            "status": "success",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": "novacart_db.orders",

            "summary": {
                "total_orders": int(
                    summary["total_orders"] or 0
                ),
                "total_revenue": round(
                    float(summary["total_revenue"] or 0),
                    2,
                ),
                "average_order_value": round(
                    float(
                        summary["average_order_value"] or 0
                    ),
                    2,
                ),
                "first_order_date": format_date(
                    summary["first_order_date"]
                ),
                "last_order_date": format_date(
                    summary["last_order_date"]
                ),
            },

            "daily_sales": [
                {
                    "date": format_date(row["sales_date"]),
                    "total_orders": int(
                        row["total_orders"]
                    ),
                    "revenue": round(
                        float(row["revenue"] or 0),
                        2,
                    ),
                }
                for row in daily_rows
            ],

            "order_status_breakdown": [
                {
                    "order_status": row["order_status"],
                    "total_orders": int(
                        row["total_orders"]
                    ),
                    "revenue": round(
                        float(row["revenue"] or 0),
                        2,
                    ),
                }
                for row in status_rows
            ],

            "notes": [
                "Revenue uses orders.final_amount.",
                "All order statuses are included.",
                "Revenue is not equivalent to net profit.",
            ],
        }

    except mysql.connector.Error:
        logger.exception(
            "Sales analytics database query failed"
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "Unable to retrieve sales analytics "
                "from the database."
            ),
        )

    except RuntimeError:
        logger.exception(
            "Sales analytics database configuration failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Database configuration is incomplete.",
        )


# ==================================================
# REVENUE TRENDS
# ==================================================

@app.get("/api/analytics/revenue-trends")
def get_revenue_trends():

    try:
        rows = execute_query(
            """
            SELECT
                DATE_FORMAT(order_date, '%Y-%m') AS month,
                COUNT(*) AS total_orders,
                COALESCE(
                    ROUND(SUM(final_amount), 2),
                    0
                ) AS revenue
            FROM orders
            WHERE order_date IS NOT NULL
            GROUP BY DATE_FORMAT(order_date, '%Y-%m')
            ORDER BY month ASC
            """
        )

        return {
            "status": "success",
            "source": "novacart_db",

            "data": [
                {
                    "month": row["month"],
                    "total_orders": int(
                        row["total_orders"] or 0
                    ),
                    "revenue": float(
                        row["revenue"] or 0
                    ),
                }
                for row in rows
            ],
        }

    except mysql.connector.Error:
        logger.exception(
            "Revenue trends database query failed"
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "Unable to retrieve revenue trends. "
                "Check the backend logs."
            ),
        )

    except RuntimeError:
        logger.exception(
            "Revenue trends database configuration failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Database configuration is incomplete.",
        )


# ==================================================
# AI BUSINESS ASSISTANT
# ==================================================

@app.post("/api/assistant/ask")
def ask_business_assistant(payload: dict):
    question = payload.get("question", "")

    if not isinstance(question, str) or not question.strip():
        raise HTTPException(
            status_code=400,
            detail="Please provide a valid business question.",
        )

    question = question.strip().lower()

    try:
        # REVENUE AND SALES
        if any(word in question for word in [
            "revenue", "sales", "earning", "income",
            "average order value", "aov"
        ]):
            rows = execute_query("""
                SELECT
                    COUNT(*) AS total_orders,
                    COALESCE(SUM(final_amount), 0) AS total_revenue,
                    COALESCE(AVG(final_amount), 0) AS average_order_value
                FROM orders
            """)

            data = rows[0] if rows else {}

            total_orders = int(data.get("total_orders") or 0)
            revenue = float(data.get("total_revenue") or 0)
            avg_order_value = float(
                data.get("average_order_value") or 0
            )

            if "average order value" in question or "aov" in question:
                answer = (
                    f"The average order value is "
                    f"₹{avg_order_value:,.2f}."
                )
            else:
                answer = (
                    f"NovaCart has recorded total revenue of "
                    f"₹{revenue:,.2f} across "
                    f"{total_orders:,} orders."
                )

        # CUSTOMER ANALYTICS
        elif "customer" in question:
            rows = execute_query("""
                SELECT
                    COUNT(*) AS total_customers,
                    COALESCE(SUM(
                        CASE WHEN customer_status = 'Active'
                        THEN 1 ELSE 0 END
                    ), 0) AS active_customers,
                    COALESCE(SUM(
                        CASE WHEN customer_status = 'Inactive'
                        THEN 1 ELSE 0 END
                    ), 0) AS inactive_customers
                FROM customers
            """)

            data = rows[0] if rows else {}

            total = int(data.get("total_customers") or 0)
            active = int(data.get("active_customers") or 0)
            inactive = int(data.get("inactive_customers") or 0)

            answer = (
                f"NovaCart has {total:,} customers: "
                f"{active:,} active and {inactive:,} inactive."
            )

        
        
        # RETURN ANALYTICS AND BUSINESS INVESTIGATION
        elif any(word in question for word in [
            "return", "returned", "returns", "refund", "refunded"
        ]):

            # PRODUCT-LEVEL RETURN INVESTIGATION
            if any(word in question for word in [
                "product", "products", "item", "items", "sku"
            ]):
                rows = execute_query("""
                    WITH return_orders AS (
                        SELECT DISTINCT order_id
                        FROM returns
                    ),
                    product_orders AS (
                        SELECT DISTINCT
                            p.product_id,
                            p.product_name,
                            p.brand,
                            c.category_name,
                            o.order_id,
                            CASE
                                WHEN r.order_id IS NOT NULL THEN 1
                                ELSE 0
                            END AS has_return
                        FROM products p
                        JOIN categories c
                            ON c.category_id = p.category_id
                        JOIN order_items oi
                            ON oi.product_id = p.product_id
                        JOIN orders o
                            ON o.order_id = oi.order_id
                        LEFT JOIN return_orders r
                            ON r.order_id = o.order_id
                    )
                    SELECT
                        product_id,
                        product_name,
                        brand,
                        category_name,
                        COUNT(*) AS order_count,
                        SUM(has_return) AS associated_returns,
                        ROUND(
                            100.0 * SUM(has_return) /
                            NULLIF(COUNT(*), 0), 2
                        ) AS associated_return_rate
                    FROM product_orders
                    GROUP BY
                        product_id, product_name,
                        brand, category_name
                    HAVING COUNT(*) >= 30
                    ORDER BY associated_return_rate DESC,
                             order_count DESC
                    LIMIT 5
                """)

                if rows:
                    answer = (
                        "Product return investigation candidates: "
                        + "; ".join(
                            f"{row['product_name']} "
                            f"(ID {row['product_id']}, "
                            f"{row['category_name']}): "
                            f"{row['associated_returns']} of "
                            f"{row['order_count']} orders associated "
                            f"with return records "
                            f"({float(row['associated_return_rate']):.2f}%)"
                            for row in rows
                        )
                        + ". These are order-level associations, "
                        "not confirmed item-level returns. "
                        "Investigate these products first; the data "
                        "does not prove they caused the returns."
                    )
                else:
                    answer = (
                        "No product investigation candidates were "
                        "found with at least 30 orders."
                    )

            # CATEGORY-LEVEL RETURN INVESTIGATION
            elif "categor" in question:
                rows = execute_query("""
                    WITH return_orders AS (
                        SELECT DISTINCT order_id
                        FROM returns
                    ),
                    category_orders AS (
                        SELECT DISTINCT
                            c.category_id,
                            c.category_name,
                            o.order_id,
                            CASE
                                WHEN r.order_id IS NOT NULL THEN 1
                                ELSE 0
                            END AS has_return
                        FROM categories c
                        JOIN products p
                            ON p.category_id = c.category_id
                        JOIN order_items oi
                            ON oi.product_id = p.product_id
                        JOIN orders o
                            ON o.order_id = oi.order_id
                        LEFT JOIN return_orders r
                            ON r.order_id = o.order_id
                    )
                    SELECT
                        category_name,
                        COUNT(*) AS order_count,
                        SUM(has_return) AS associated_returns,
                        ROUND(
                            100.0 * SUM(has_return) /
                            NULLIF(COUNT(*), 0), 2
                        ) AS associated_return_rate
                    FROM category_orders
                    GROUP BY category_id, category_name
                    ORDER BY associated_return_rate DESC
                """)

                answer = (
                    "Category return investigation: "
                    + "; ".join(
                        f"{row['category_name']}: "
                        f"{row['associated_return_rate']}% "
                        f"({row['associated_returns']} of "
                        f"{row['order_count']} category-associated orders)"
                        for row in rows[:5]
                    )
                    + ". These rates identify areas to investigate, "
                    "not proven causes. One order can contain "
                    "products from multiple categories."
                ) if rows else "No category data is available."

            # REFUND ANALYSIS
            elif any(word in question for word in [
                "refund", "refunded", "money", "amount", "financial loss"
            ]):
                rows = execute_query("""
                    SELECT
                        COALESCE(return_status, 'Not recorded')
                            AS return_status,
                        COUNT(*) AS return_records,
                        COALESCE(SUM(refund_amount), 0)
                            AS recorded_refunds
                    FROM returns
                    GROUP BY COALESCE(return_status, 'Not recorded')
                    ORDER BY return_records DESC
                """)

                total_refunds = sum(
                    float(row["recorded_refunds"] or 0)
                    for row in rows
                )

                answer = (
                    f"Recorded refund amounts total "
                    f"₹{total_refunds:,.2f} across return records. "
                    + "; ".join(
                        f"{row['return_status']}: "
                        f"{row['return_records']:,} records, "
                        f"₹{float(row['recorded_refunds'] or 0):,.2f}"
                        for row in rows
                    )
                    + ". These are amounts recorded in the returns "
                    "table; they are not independently verified "
                    "payments or net financial loss."
                )

            # RETURN REASONS AND ROOT-CAUSE INVESTIGATION
            elif any(word in question for word in [
                "why", "reason", "cause", "root cause",
                "problem", "investigate", "investigation",
                "improve", "reduce"
            ]):
                rows = execute_query("""
                    SELECT
                        COALESCE(return_reason, 'Not recorded')
                            AS return_reason,
                        COUNT(*) AS return_records,
                        COALESCE(SUM(refund_amount), 0)
                            AS recorded_refunds
                    FROM returns
                    GROUP BY COALESCE(return_reason, 'Not recorded')
                    ORDER BY return_records DESC
                    LIMIT 5
                """)

                answer = (
                    "Most frequently recorded return reasons: "
                    + "; ".join(
                        f"{row['return_reason']}: "
                        f"{row['return_records']:,} records"
                        for row in rows
                    )
                    + ". Investigation steps: compare reason counts "
                    "and rates against order volumes; investigate "
                    "delivery complaints against shipment records; "
                    "review product-condition and expectation-related "
                    "complaints; and reconcile return statuses with "
                    "refund records. These recorded reasons are "
                    "evidence of reported reasons, not proof of the "
                    "underlying root cause."
                ) if rows else (
                    "No return reasons are currently recorded "
                    "in the returns table."
                )

            # GENERAL RETURN SUMMARY
            else:
                rows = execute_query("""
                    SELECT
                        COUNT(*) AS total_orders,
                        COALESCE(SUM(
                            CASE WHEN order_status = 'Returned'
                            THEN 1 ELSE 0 END
                        ), 0) AS returned_orders,
                        COALESCE(SUM(
                            CASE WHEN order_status = 'Returned'
                            THEN final_amount ELSE 0 END
                        ), 0) AS returned_order_value
                    FROM orders
                """)

                data = rows[0] if rows else {}
                total = int(data.get("total_orders") or 0)
                returned = int(data.get("returned_orders") or 0)
                value = float(data.get("returned_order_value") or 0)
                rate = returned / total * 100 if total else 0

                answer = (
                    f"Return summary: {returned:,} of {total:,} orders "
                    f"are marked Returned ({rate:.2f}%). The recorded "
                    f"order value associated with these orders is "
                    f"₹{value:,.2f}; this is not a verified refund "
                    f"amount or financial loss. Ask about return "
                    f"reasons, products, categories or refunds "
                    f"for a more detailed investigation."
                )


        # CANCELLED ORDERS
        elif any(word in question for word in [
            "cancel", "cancelled", "canceled", "cancellation"
        ]):
            rows = execute_query("""
                SELECT COUNT(*) AS total
                FROM orders
                WHERE order_status = %s
            """, ("Cancelled",))

            count = int(rows[0]["total"] or 0) if rows else 0
            answer = f"NovaCart has {count:,} cancelled orders."

        # ORDER STATUS BREAKDOWN
        elif "order" in question or "shipment" in question:
            rows = execute_query("""
                SELECT order_status, COUNT(*) AS total
                FROM orders
                GROUP BY order_status
                ORDER BY total DESC
            """)

            if rows:
                answer = "Order status breakdown: " + "; ".join(
                    f"{row['order_status']}: {int(row['total']):,}"
                    for row in rows
                ) + "."
            else:
                answer = "No order data is currently available."

        # UNSUPPORTED QUESTIONS
        else:
            answer = (
                "I can answer questions about revenue, sales, "
                "average order value, customers, returns, "
                "cancelled orders, and order status. "
                "Please try one of these topics."
            )

        return {
            "status": "success",
            "assistant": "NovaCart Business Assistant",
            "question": question,
            "answer": answer,
            "source": "novacart_db",
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Business assistant request failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to answer right now. Please try again.",
        )