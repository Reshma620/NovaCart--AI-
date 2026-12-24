from dotenv import load_dotenv
load_dotenv()

from fastapi.middleware.cors import CORSMiddleware
from python.api.business_assistant import answer_business_question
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
# GEMINI-POWERED AI BUSINESS ASSISTANT
# ==================================================

from fastapi import Body


@app.post("/api/assistant/ask")
def ask_business_assistant(payload: dict = Body(...)):
    """
    Answer e-commerce business questions using Gemini
    and allowlisted, read-only database analytics tools.
    """

    # Validate request
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400,
            detail="Request body must be a JSON object.",
        )

    question = payload.get("question")

    if not isinstance(question, str) or not question.strip():
        raise HTTPException(
            status_code=400,
            detail="Please provide a valid business question.",
        )

    question = question.strip()

    if len(question) > 2000:
        raise HTTPException(
            status_code=400,
            detail="Please keep your question under 2,000 characters.",
        )

    try:
        # Gemini understands the question and selects approved
        # analytics tools. The helper must never execute AI-generated SQL.
        result = answer_business_question(
            question=question,
            execute_query=execute_query,
            customer_segments=customer_segments,
        )

        answer = result.get("answer", "")

        if not isinstance(answer, str) or not answer.strip():
            answer = (
                "I couldn't generate a reliable answer from the "
                "available business data. Please rephrase your question."
            )

        return {
            "status": "success",
            "assistant": "NovaCart Business Assistant",
            "question": question,
            "answer": answer,
            "sources": result.get("sources", []),
            "data": result.get("data", {}),
            "source": "novacart_db_and_gemini",
        }

    except HTTPException:
        raise

    except RuntimeError as exc:
        logger.exception(
            "NovaCart assistant configuration/provider error"
        )

        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "NovaCart assistant request failed"
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Business assistant failed. Check backend logs "
                "for the actual error."
            ),
        ) from exc
