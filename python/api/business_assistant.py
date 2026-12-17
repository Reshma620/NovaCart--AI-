from dotenv import load_dotenv
load_dotenv(override=True)

import os
import json
import logging
import re
from decimal import Decimal
from datetime import date, datetime
from typing import Any

from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

# Configure GEMINI_MODEL in the environment if you want to use
# a different model available to your Google AI Studio API key.
DEFAULT_MODEL = "gemini-3.5-flash-lite"
MAX_TOOLS_PER_QUESTION = 4

MAX_ROWS_PER_TOOL = 30


# IMPORTANT:
# These are fixed, read-only queries. Gemini may select tool names,
# but it cannot provide SQL that will be executed by the backend.
TOOL_SQL = {
    "business_overview": """
        SELECT
            COUNT(*) AS total_orders,
            COUNT(DISTINCT customer_id) AS ordering_customers,
            ROUND(SUM(order_amount), 2) AS order_amount,
            ROUND(SUM(final_amount), 2) AS final_amount,
            ROUND(AVG(final_amount), 2) AS average_order_value,
            SUM(CASE WHEN order_status = 'Delivered' THEN 1 ELSE 0 END)
                AS delivered_orders,
            SUM(CASE WHEN order_status = 'Cancelled' THEN 1 ELSE 0 END)
                AS cancelled_orders,
            SUM(CASE WHEN order_status = 'Returned' THEN 1 ELSE 0 END)
                AS returned_orders
        FROM orders
    """,

    "monthly_sales": """
        SELECT
            DATE_FORMAT(order_date, '%Y-%m') AS month,
            COUNT(*) AS total_orders,
            ROUND(SUM(final_amount), 2) AS sales,
            ROUND(AVG(final_amount), 2) AS average_order_value
        FROM orders
        WHERE order_date IS NOT NULL
        GROUP BY DATE_FORMAT(order_date, '%Y-%m')
        ORDER BY month DESC
        LIMIT 12
    """,

    "sales_by_status": """
        SELECT
            order_status,
            COUNT(*) AS total_orders,
            ROUND(SUM(final_amount), 2) AS order_value
        FROM orders
        GROUP BY order_status
        ORDER BY total_orders DESC
    """,

    "product_performance": """
        SELECT
            p.product_id,
            p.product_name,
            p.brand,
            c.category_name,
            SUM(oi.quantity) AS units_sold,
            COUNT(DISTINCT oi.order_id) AS orders_count,
            ROUND(SUM(oi.total_amount), 2) AS item_revenue,
            ROUND(AVG(p.rating), 2) AS product_rating
        FROM order_items oi
        JOIN products p ON p.product_id = oi.product_id
        LEFT JOIN categories c ON c.category_id = p.category_id
        JOIN orders o ON o.order_id = oi.order_id
        WHERE o.order_status = 'Delivered'
        GROUP BY p.product_id, p.product_name, p.brand, c.category_name
        ORDER BY item_revenue DESC
        LIMIT 10
    """,

   
"category_performance": """
    SELECT
        c.category_name,
        COUNT(DISTINCT p.product_id) AS product_count,
        SUM(oi.quantity) AS units_sold,
        ROUND(SUM(oi.total_amount), 2) AS item_revenue,
        COUNT(DISTINCT oi.order_id) AS orders_count,
        ROUND(SUM(
            CASE
                WHEN p.cost_price IS NOT NULL
                THEN p.cost_price * oi.quantity
                ELSE 0
            END
        ), 2) AS known_product_cost,
        SUM(
            CASE
                WHEN p.cost_price IS NULL THEN 1
                ELSE 0
            END
        ) AS rows_missing_cost,
        ROUND(SUM(
            CASE
                WHEN p.cost_price IS NOT NULL
                THEN oi.total_amount - (p.cost_price * oi.quantity)
                ELSE 0
            END
        ), 2) AS estimated_gross_profit,
        ROUND(
            100.0 * SUM(
                CASE
                    WHEN p.cost_price IS NOT NULL
                    THEN oi.total_amount - (p.cost_price * oi.quantity)
                    ELSE 0
                END
            ) / NULLIF(
                SUM(
                    CASE
                        WHEN p.cost_price IS NOT NULL
                        THEN oi.total_amount
                        ELSE 0
                    END
                ), 0
            ), 2
        ) AS estimated_gross_margin_pct
    FROM order_items oi
    JOIN products p ON p.product_id = oi.product_id
    JOIN categories c ON c.category_id = p.category_id
    JOIN orders o ON o.order_id = oi.order_id
    WHERE o.order_status = 'Delivered'
    GROUP BY c.category_id, c.category_name
    ORDER BY estimated_gross_margin_pct DESC
    LIMIT 15
""",


    "gross_profit": """
        SELECT
            COUNT(*) AS item_rows,
            SUM(oi.quantity) AS units_sold,
            ROUND(SUM(oi.total_amount), 2) AS item_revenue,
            ROUND(SUM(
                CASE WHEN p.cost_price IS NOT NULL
                     THEN p.cost_price * oi.quantity
                     ELSE 0 END
            ), 2) AS known_product_cost,
            SUM(CASE WHEN p.cost_price IS NULL THEN 1 ELSE 0 END)
                AS rows_missing_cost,
            ROUND(SUM(
                CASE WHEN p.cost_price IS NOT NULL
                     THEN oi.total_amount - p.cost_price * oi.quantity
                     ELSE 0 END
            ), 2) AS estimated_gross_profit
        FROM order_items oi
        JOIN products p ON p.product_id = oi.product_id
        JOIN orders o ON o.order_id = oi.order_id
        WHERE o.order_status = 'Delivered'
    """,

    "low_margin_products": """
        SELECT
            product_id,
            product_name,
            brand,
            selling_price,
            cost_price,
            profit_margin,
            stock_quantity,
            rating
        FROM products
        WHERE cost_price IS NOT NULL
          AND selling_price IS NOT NULL
        ORDER BY profit_margin ASC
        LIMIT 10
    """,

    "inventory_attention": """
        SELECT
            product_id,
            product_name,
            stock_quantity,
            reorder_level,
            selling_price,
            product_status,
            CASE
                WHEN stock_quantity <= 0 THEN 'Out of stock'
                WHEN stock_quantity <= reorder_level THEN 'Reorder attention'
                ELSE 'Stock available'
            END AS stock_alert
        FROM products
        WHERE stock_quantity <= reorder_level
           OR stock_quantity <= 0
        ORDER BY stock_quantity ASC
        LIMIT 30
    """,

    "inventory_items": """
        SELECT
            COUNT(*) AS total_products,
            SUM(CASE WHEN stock_quantity <= 0 THEN 1 ELSE 0 END)
                AS out_of_stock_products,
            SUM(CASE WHEN stock_quantity <= reorder_level
                     AND stock_quantity > 0 THEN 1 ELSE 0 END)
                AS at_or_below_reorder_level,
            SUM(stock_quantity) AS total_units_in_stock
        FROM products
    """,

    "returns_summary": """
        SELECT
            COUNT(*) AS return_records,
            ROUND(SUM(refund_amount), 2) AS recorded_refund_amount,
            ROUND(AVG(refund_amount), 2) AS average_refund_amount
        FROM returns
    """,

    "return_reasons": """
        SELECT
            return_reason,
            COUNT(*) AS return_count,
            ROUND(SUM(refund_amount), 2) AS recorded_refund_amount
        FROM returns
        GROUP BY return_reason
        ORDER BY return_count DESC
        LIMIT 10
    """,

    "customer_activity": """
        SELECT
            customer_status,
            COUNT(*) AS customer_count,
            ROUND(AVG(loyalty_points), 2) AS average_loyalty_points
        FROM customers
        GROUP BY customer_status
        ORDER BY customer_count DESC
    """,

    "customer_value": """
        SELECT
            c.customer_id,
            CONCAT(c.first_name, ' ', c.last_name) AS customer_name,
            c.customer_segment,
            c.customer_status,
            COUNT(o.order_id) AS order_count,
            ROUND(COALESCE(SUM(
                CASE WHEN o.order_status = 'Delivered'
                     THEN o.final_amount ELSE 0 END
            ), 0), 2) AS delivered_order_value
        FROM customers c
        LEFT JOIN orders o ON o.customer_id = c.customer_id
        GROUP BY
            c.customer_id, c.first_name, c.last_name,
            c.customer_segment, c.customer_status
        ORDER BY delivered_order_value DESC
        LIMIT 10
    """,

    "cancelled_orders": """
        SELECT
            COUNT(*) AS cancelled_orders,
            ROUND(SUM(final_amount), 2) AS cancelled_order_value,
            ROUND(AVG(final_amount), 2) AS average_cancelled_order_value
        FROM orders
        WHERE order_status = 'Cancelled'
    """,

    "payment_health": """
        SELECT
            payment_status,
            COUNT(*) AS payment_records,
            ROUND(SUM(payment_amount), 2) AS payment_amount
        FROM payments
        GROUP BY payment_status
        ORDER BY payment_records DESC
    """,

    "shipping_performance": """
        SELECT
            shipment_status,
            COUNT(*) AS shipment_count,
            ROUND(AVG(delivery_days), 2) AS average_delivery_days,
            ROUND(AVG(shipping_cost), 2) AS average_shipping_cost
        FROM shipments
        GROUP BY shipment_status
        ORDER BY shipment_count DESC
    """,

    "reviews_health": """
        SELECT
            COUNT(*) AS total_reviews,
            ROUND(AVG(rating), 2) AS average_rating,
            SUM(CASE WHEN rating <= 2 THEN 1 ELSE 0 END)
                AS low_rating_reviews,
            SUM(CASE WHEN rating >= 4 THEN 1 ELSE 0 END)
                AS positive_reviews
        FROM reviews
    """,

    "supplier_overview": """
        SELECT
            s.supplier_id,
            s.supplier_name,
            s.city,
            s.state,
            COUNT(DISTINCT p.product_id) AS supplied_products,
            SUM(COALESCE(p.stock_quantity, 0)) AS supplied_stock_units
        FROM suppliers s
        LEFT JOIN products p ON p.supplier_id = s.supplier_id
        GROUP BY s.supplier_id, s.supplier_name, s.city, s.state
        ORDER BY supplied_products DESC
        LIMIT 15
    """,
}


PLANNER_INSTRUCTIONS = """
You select analytics tools for NovaCart, an e-commerce business.

Choose only tool names from the supplied allowlist.
Return ONLY a JSON object in this exact shape:
{"tool_names": ["business_overview"]}

Rules:
- Select up to 4 relevant tools.
- Prefer the narrowest tools that answer the question.
- For a broad business overview, select business_overview,
  monthly_sales, gross_profit and inventory_items.
- For profit/margin questions, select gross_profit and
  low_margin_products.
- For stock/reorder questions, select inventory_items and
  inventory_attention.
- For returns/refunds, select returns_summary and return_reasons.
- For sales trends, select monthly_sales and sales_by_status.
- For products/categories, select product_performance and/or
  category_performance.
- For customers/retention, select customer_activity and customer_value.
- For payments, select payment_health.
- For shipping/delivery, select shipping_performance.
- For reviews, select reviews_health.
- For suppliers, select supplier_overview.
- For cancellation, select cancelled_orders.
- For general strategy questions that do not require database facts,
  return {"tool_names": []}.
- Never invent tool names or return SQL.
"""


def _get_client():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Set it in the backend terminal."
        )
    return genai.Client(api_key=api_key)


def _json_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (int, float, str, bool)) or value is None:
        return value
    return str(value)


def _fallback_tools(question: str) -> list[str]:
    """Deterministic routing if Gemini planning is unavailable or invalid."""
    q = question.lower()
    selected = []

    def add(*names):
        for name in names:
            if name in TOOL_SQL and name not in selected:
                selected.append(name)

    if re.search(r"\b(return|returns|refund|refunded|refunds)\b", q):
        add("returns_summary", "return_reasons")
    if re.search(r"\b(out of stock|stockout|stock-out|inventory|stock|reorder)\b", q):
        add("inventory_items", "inventory_attention")
    if re.search(r"\b(profit|profitability|margin|margins|cost)\b", q):
        add("gross_profit", "low_margin_products")
    if re.search(r"\b(product|products|best.sell|top.sell|popular item)\b", q):
        add("product_performance")
    if re.search(r"\b(category|categories)\b", q):
        add("category_performance")
    if re.search(r"\b(month|monthly|trend|growth|decline|sales|revenue)\b", q):
        add("monthly_sales", "sales_by_status")
    if re.search(r"\b(customer|customers|retention|loyalty|segment|rfm|churn)\b", q):
        add("customer_activity", "customer_value")
    if re.search(r"\b(cancel|cancelled|canceled|cancellation)\b", q):
        add("cancelled_orders")
    if re.search(r"\b(payment|payments|transaction)\b", q):
        add("payment_health")
    if re.search(r"\b(ship|shipping|delivery|delivered|carrier|late)\b", q):
        add("shipping_performance")
    if re.search(r"\b(review|reviews|rating|ratings|satisfaction)\b", q):
        add("reviews_health")
    if re.search(r"\b(supplier|suppliers|vendor|vendors)\b", q):
        add("supplier_overview")
    if re.search(r"\b(overview|overall|business|performance|manager|owner)\b", q):
        add("business_overview", "gross_profit", "inventory_items")

    return selected[:MAX_TOOLS_PER_QUESTION]


def _plan_tools(client, model: str, question: str) -> list[str]:
    response = client.models.generate_content(
        model=model,
        contents=(
            PLANNER_INSTRUCTIONS
            + "\nAllowed tools: "
            + json.dumps(list(TOOL_SQL.keys()))
            + "\nBusiness question: "
            + question
        ),
        config=types.GenerateContentConfig(
            temperature=0,
            response_mime_type="application/json",
        ),
    )

    raw = getattr(response, "text", None) or ""
    plan = json.loads(raw)
    names = plan.get("tool_names", [])

    if not isinstance(names, list):
        return []

    # Strict allowlist; no model-supplied SQL is accepted.
    return [
        name for name in names
        if isinstance(name, str) and name in TOOL_SQL
    ][:MAX_TOOLS_PER_QUESTION]


def answer_business_question(question, execute_query, customer_segments=None):
    """
    Use Gemini to select approved read-only analytics queries,
    execute those queries, and explain the evidence to the user.
    """
    client = _get_client()
    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL

    try:
        tool_names = _plan_tools(client, model, question)
    except Exception:
        logger.warning(
            "Gemini tool planning failed; using deterministic routing.",
            exc_info=True,
        )
        tool_names = _fallback_tools(question)

    # If planning returned no tools, use deterministic routing for
    # business-data questions; leave genuinely general questions unqueried.
    if not tool_names:
        tool_names = _fallback_tools(question)

    evidence = {}
    tool_errors = {}

    for name in tool_names:
        try:
            rows = execute_query(TOOL_SQL[name])
            evidence[name] = _json_safe(rows)[:MAX_ROWS_PER_TOOL]
        except Exception as exc:
            logger.exception("Analytics tool failed: %s", name)
            tool_errors[name] = type(exc).__name__

    if not evidence and tool_errors:
        raise RuntimeError(
            "All selected analytics queries failed. Check database schema "
            "and backend logs."
        )

    # General strategy questions may not need database queries.
    if not evidence and not tool_errors:
        evidence_note = (
            "No database metrics were retrieved for this question. "
            "Answer as general e-commerce management guidance, clearly "
            "label recommendations as general advice, and do not invent "
            "NovaCart-specific figures."
        )
    else:
        evidence_note = (
            "Use only the evidence below for NovaCart-specific claims. "
            "If a metric is absent, say it is unavailable."
        )

    answer_prompt = f"""
You are NovaCart's business analytics assistant for an e-commerce manager.

Answer the user's actual question directly. Be specific, practical,
professional and easy to understand. Use headings or bullets when useful.

Rules:
1. Distinguish measured facts from hypotheses and recommendations.
2. Never invent numbers, dates, trends, causes, or business results.
3. When suggesting a cause that the data cannot prove, call it a hypothesis
   and recommend how to verify it.
4. Do not call cancelled order value or returned order value a confirmed loss.
5. The returns table's refund_amount is the recorded refund amount.
6. Product gross profit is an estimate based on item revenue minus known
   product cost; it is not net profit and excludes unknown operating costs.
7. If cost data is missing, disclose it.
8. If the data does not answer the question, explain the limitation and
   provide useful next steps.
9. Never claim a database action was taken. This assistant is read-only.
10. For general questions, provide useful general advice without pretending
    it is derived from NovaCart's database.
11. Answer in the language used by the user; if they use Hinglish, use
    clear Hinglish.
12. End with concrete next actions when the evidence supports them.

{evidence_note}

User question:
{question}

Available analytics evidence:
{json.dumps(evidence, ensure_ascii=False, allow_nan=False)}

Query errors, if any:
{json.dumps(tool_errors)}

Return a useful answer, not raw JSON.
"""

    try:
        response = client.models.generate_content(
            model=model,
            contents=answer_prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
            ),
        )
        answer = (getattr(response, "text", None) or "").strip()
    except Exception as exc:
        logger.exception("Gemini answer generation failed")
        raise RuntimeError(
            f"Gemini answer generation failed ({type(exc).__name__}). "
            "Check GEMINI_API_KEY, GEMINI_MODEL and backend logs."
        ) from exc

    if not answer:
        raise RuntimeError(
            "Gemini returned an empty answer. Check model availability "
            "and backend logs."
        )

    sources = [
        {
            "tool": name,
            "description": name.replace("_", " ").title(),
            "rows_returned": len(rows) if isinstance(rows, list) else 1,
        }
        for name, rows in evidence.items()
    ]

    if tool_errors:
        sources.append({
            "warning": "Some analytics queries failed",
            "failed_tools": list(tool_errors.keys()),
        })

    return {
        "answer": answer,
        "sources": sources,
        "data": evidence,
    }
