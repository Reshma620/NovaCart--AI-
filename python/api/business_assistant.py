"""Gemini-powered, read-only business assistant for NovaCart."""

from __future__ import annotations

from dotenv import load_dotenv

load_dotenv(override=True)

import json
import logging
import os
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable

from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.5-flash-lite"
MAX_TOOLS_PER_QUESTION = 4
MAX_ROWS_PER_TOOL = 30


# Fixed, read-only queries. Gemini can select tool names, never SQL.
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
                CASE WHEN p.cost_price IS NULL THEN 1 ELSE 0 END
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
                CASE
                    WHEN p.cost_price IS NOT NULL
                    THEN p.cost_price * oi.quantity
                    ELSE 0
                END
            ), 2) AS known_product_cost,
            SUM(
                CASE WHEN p.cost_price IS NULL THEN 1 ELSE 0 END
            ) AS rows_missing_cost,
            ROUND(SUM(
                CASE
                    WHEN p.cost_price IS NOT NULL
                    THEN oi.total_amount - p.cost_price * oi.quantity
                    ELSE 0
                END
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
            SUM(
                CASE
                    WHEN stock_quantity <= reorder_level
                     AND stock_quantity > 0
                    THEN 1 ELSE 0
                END
            ) AS at_or_below_reorder_level,
            SUM(stock_quantity) AS total_units_in_stock
        FROM products
    """,

    "returns_summary": """
        SELECT
            COUNT(*) AS return_records,
            ROUND(COALESCE(SUM(refund_amount), 0), 2)
                AS recorded_refund_amount,
            ROUND(COALESCE(AVG(refund_amount), 0), 2)
                AS average_refund_amount
        FROM returns
    """,

    "return_reasons": """
        SELECT
            COALESCE(return_reason, 'Unknown') AS return_reason,
            COUNT(*) AS return_count,
            ROUND(COALESCE(SUM(refund_amount), 0), 2)
                AS recorded_refund_amount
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
                CASE
                    WHEN o.order_status = 'Delivered'
                    THEN o.final_amount ELSE 0
                END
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
            ROUND(COALESCE(SUM(final_amount), 0), 2)
                AS cancelled_order_value,
            ROUND(COALESCE(AVG(final_amount), 0), 2)
                AS average_cancelled_order_value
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
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, (int, float, str, bool)) or value is None:
        return value
    return str(value)


def _fallback_tools(question: str) -> list[str]:
    """Choose allowlisted analytics tools if Gemini planning fails."""
    q = question.lower()

    if any(word in q for word in ("return", "refund", "returned")):
        return ["returns_summary", "return_reasons"]

    if any(word in q for word in (
        "inventory", "stock", "out of stock", "reorder", "low stock"
    )):
        return ["inventory_items", "inventory_attention"]

    if any(word in q for word in (
        "gross profit", "profit", "margin", "cogs", "cost"
    )):
        return ["gross_profit", "low_margin_products"]

    if any(word in q for word in ("cancel", "cancellation")):
        return ["cancelled_orders"]

    if any(word in q for word in (
        "payment", "failed payment", "payment method"
    )):
        return ["payment_health"]

    if any(word in q for word in (
        "shipping", "delivery time", "delayed delivery", "shipment"
    )):
        return ["shipping_performance"]

    if any(word in q for word in ("supplier", "vendor")):
        return ["supplier_overview"]

    if any(word in q for word in (
        "review", "rating", "customer feedback"
    )):
        return ["reviews_health"]

    if any(word in q for word in ("category", "categories")):
        return ["category_performance"]

    if any(word in q for word in (
        "product", "best selling", "top selling", "worst selling"
    )):
        return ["product_performance"]

    if any(word in q for word in (
        "customer", "customers", "retention", "loyalty",
        "churn", "rfm", "segment", "segments"
    )):
        return ["customer_activity", "customer_value"]

    if any(word in q for word in (
        "monthly", "month", "trend", "growth", "decline",
        "over time", "sales trend", "revenue trend"
    )):
        return ["monthly_sales", "sales_by_status"]

    if any(word in q for word in (
        "revenue", "sales", "turnover", "overall",
        "overview", "business performance", "business health"
    )):
        return ["business_overview", "monthly_sales"]

    return []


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

    try:
        plan = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        logger.warning("Gemini returned invalid tool-planning JSON.")
        return []

    names = plan.get("tool_names", [])
    if not isinstance(names, list):
        return []

    return list(dict.fromkeys(
        name for name in names
        if isinstance(name, str) and name in TOOL_SQL
    ))[:MAX_TOOLS_PER_QUESTION]


def format_returns_fallback(evidence: dict[str, Any]) -> str:
    """Produce a readable returns report from retrieved database evidence."""
    summary_rows = evidence.get("returns_summary", [])
    reason_rows = evidence.get("return_reasons", [])

    lines = [
        "Returns Analysis",
        "The AI service is temporarily unavailable. "
        "This report uses retrieved database evidence.",
        "",
    ]

    if (
        isinstance(summary_rows, list)
        and summary_rows
        and isinstance(summary_rows[0], dict)
    ):
        summary = summary_rows[0]
        records = summary.get("return_records") or 0
        refunds = summary.get("recorded_refund_amount") or 0
        average = summary.get("average_refund_amount")

        lines.extend([
            "Overall Summary",
            f"- Return records: {records:,}",
            f"- Recorded refunds: ₹{refunds:,.2f}",
        ])

        if average is not None:
            lines.append(
                f"- Average recorded refund: ₹{average:,.2f}"
            )

        lines.append("")

    valid_rows = (
        [row for row in reason_rows if isinstance(row, dict)]
        if isinstance(reason_rows, list)
        else []
    )

    if valid_rows:
        ranked = sorted(
            valid_rows,
            key=lambda row: row.get("return_count") or 0,
            reverse=True,
        )

        lines.append("Return Reasons — Ranked by Record Count")

        for index, row in enumerate(ranked, start=1):
            reason = row.get("return_reason") or "Unknown"
            count = row.get("return_count") or 0
            amount = row.get("recorded_refund_amount") or 0

            lines.append(
                f"{index}. {reason}: {count:,} records | "
                f"Recorded refunds: ₹{amount:,.2f}"
            )

        if len(ranked) >= 3:
            cutoff = ranked[2].get("return_count") or 0
            tied_rows = [
                row for row in ranked
                if (row.get("return_count") or 0) >= cutoff
            ]
            combined_count = sum(
                row.get("return_count") or 0 for row in tied_rows
            )

            lines.extend([
                "",
                f"Third-place cutoff: {cutoff:,} records.",
                "Categories at or above this cutoff: "
                + ", ".join(
                    row.get("return_reason") or "Unknown"
                    for row in tied_rows
                ),
                f"Combined records across these categories: "
                f"{combined_count:,}",
            ])
    else:
        lines.extend([
            "Return reasons",
            "No return-reason rows were retrieved.",
        ])

    lines.extend([
        "",
        "Limitations",
        "- Recorded refunds are not necessarily net financial losses.",
        "- Return reasons alone do not prove the underlying cause.",
        "- Return records may not represent unique returned orders.",
    ])

    return "\n".join(lines)



def _format_generic_fallback(
    evidence: dict[str, Any],
    tool_errors: dict[str, str],
) -> str:
    """Create readable, evidence-based answers when Gemini is unavailable."""

    lines = [
        "AI analysis is temporarily unavailable. "
        "Here is the analysis based on available NovaCart data.",
        "",
    ]

    def money(value: Any) -> str:
        try:
            return f"₹{float(value):,.2f}"
        except (TypeError, ValueError):
            return "Unavailable"

    def number(value: Any) -> str:
        try:
            return f"{float(value):,.0f}"
        except (TypeError, ValueError):
            return "Unavailable"

    # Category-level business analysis
    categories = evidence.get("category_performance")

    if isinstance(categories, list) and categories:
        valid = [
            row for row in categories
            if isinstance(row, dict)
        ]
        ranked = sorted(
            valid,
            key=lambda row: float(row.get("item_revenue") or 0),
            reverse=True,
        )

        lines.extend([
            "## Category Performance",
            f"Available categories analyzed: {len(valid)}",
            "",
        ])

        for index, row in enumerate(ranked[:5], start=1):
            lines.extend([
                f"{index}. **{row.get('category_name', 'Unknown')}**",
                f"   - Item revenue: "
                f"{money(row.get('item_revenue'))}",
                f"   - Units sold: "
                f"{number(row.get('units_sold'))}",
                f"   - Orders: "
                f"{number(row.get('orders_count'))}",
                f"   - Estimated gross profit: "
                f"{money(row.get('estimated_gross_profit'))}",
                f"   - Estimated gross margin: "
                f"{row.get('estimated_gross_margin_pct', 'Unavailable')}%",
            ])

        if ranked:
            top = ranked[0]
            lines.extend([
                "",
                "### Business insight",
                f"{top.get('category_name', 'The leading category')} "
                "has the highest item revenue among the returned "
                f"categories: {money(top.get('item_revenue'))}.",
                "This identifies a revenue leader, but does not by "
                "itself prove the category is the most profitable "
                "or has the best growth potential.",
                "Compare margins, return rates, inventory availability "
                "and performance over time before making decisions.",
            ])

    # Product-level business analysis
    products = evidence.get("product_performance")

    if isinstance(products, list) and products:
        valid_products = [
            row for row in products if isinstance(row, dict)
        ]
        ranked_products = sorted(
            valid_products,
            key=lambda row: float(row.get("item_revenue") or 0),
            reverse=True,
        )

        lines.extend([
            "",
            "## Product Performance",
            f"Products available for analysis: {len(valid_products)}",
            "",
        ])

        for index, row in enumerate(ranked_products[:5], start=1):
            lines.extend([
                f"{index}. **{row.get('product_name', 'Unknown product')}**",
                f"   - Category: {row.get('category_name', 'Unknown')}",
                f"   - Item revenue: {money(row.get('item_revenue'))}",
                f"   - Units sold: {number(row.get('units_sold'))}",
                f"   - Orders: {number(row.get('orders_count'))}",
                f"   - Rating: {row.get('product_rating', 'Unavailable')}",
            ])

    # General fallback for other analytics tools
    formatted_tools = {
        "category_performance",
        "product_performance",
    }

    for tool_name, rows in evidence.items():
        if tool_name in formatted_tools:
            continue

        title = tool_name.replace("_", " ").title()
        lines.extend(["", f"## {title}"])

        if isinstance(rows, list):
            lines.append(f"Records returned: {len(rows)}")

            for row in rows[:5]:
                lines.append(f"- {row}")

        elif rows is not None:
            lines.append(str(rows))

    if tool_errors:
        lines.extend([
            "",
            "## Data availability warnings",
            "Some analytics queries could not be completed:",
        ])

        for tool_name, error in tool_errors.items():
            lines.append(
                f"- {tool_name.replace('_', ' ').title()}: "
                f"query failed ({error})"
            )

    if not evidence:
        lines.extend([
            "",
            "No usable analytics evidence was retrieved. "
            "Please check the database connection and backend logs.",
        ])

    lines.extend([
        "",
        "Note: These findings describe the returned database evidence. "
        "They do not establish business causes or guarantee future results. "
        "Gross profit and gross margin are estimates, not net profit.",
    ])

    return "\n".join(lines)


def answer_business_question(
    question: str,
    execute_query: Callable,
    customer_segments: Callable | None = None,
) -> dict[str, Any]:


    """Answer business questions using allowlisted, read-only SQL tools."""
    q = (question or "").strip()

    if len(q) < 2:
        return {
            "answer": "Please ask a business question with a little more detail.",
            "sources": [],
            "data": {},
        }

    if len(q) > 2000:
        return {
            "answer": "Please keep the question under 2,000 characters.",
            "sources": [],
            "data": {},
        }

    client = _get_client()
    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL

    try:
        tool_names = _plan_tools(client, model, q)
    except Exception:
        logger.warning(
            "Gemini tool planning failed; using deterministic routing.",
            exc_info=True,
        )
        tool_names = []

    if not tool_names:
        tool_names = _fallback_tools(q)

    evidence: dict[str, Any] = {}
    tool_errors: dict[str, str] = {}

    for name in tool_names:
        try:
            # execute_query in the current NovaCart integration accepts SQL.
            rows = execute_query(TOOL_SQL[name])
            safe_rows = _json_safe(rows)

            evidence[name] = (
                safe_rows[:MAX_ROWS_PER_TOOL]
                if isinstance(safe_rows, list)
                else safe_rows
            )
        except Exception as exc:
            logger.exception("Analytics tool failed: %s", name)
            tool_errors[name] = type(exc).__name__

    if customer_segments and re.search(
        r"\b(segment|rfm|at risk|champion|loyal customer|retention segment)\b",
        q,
        re.I,
    ):
        try:
            evidence["customer_segments"] = _json_safe(customer_segments())
        except Exception as exc:
            logger.exception("Customer segment data could not be loaded.")
            tool_errors["customer_segments"] = type(exc).__name__

    if not evidence and tool_errors:
        return {
            "answer": (
                "The selected analytics queries failed. "
                "Please check the backend logs and database configuration."
            ),
            "sources": [{
                "warning": "Analytics queries failed",
                "failed_tools": list(tool_errors.keys()),
            }],
            "data": {},
        }

    if evidence:
        evidence_note = (
            "Use only the evidence below for NovaCart-specific claims. "
            "If a metric is absent, say it is unavailable."
        )
    else:
        evidence_note = (
            "No database metrics were retrieved. Give general e-commerce "
            "guidance and do not invent NovaCart-specific figures."
        )

    answer_prompt = f"""
You are NovaCart's business analytics assistant for an e-commerce manager.

Answer the user's actual question directly. Be specific, practical,
professional and easy to understand. Use headings or bullets when useful.

Rules:
1. Distinguish measured facts from hypotheses and recommendations.
2. Never invent numbers, dates, trends, causes, or business results.
3. Label unproven causes as hypotheses and suggest how to verify them.
4. Returned or cancelled order value is not necessarily a confirmed loss.
5. refund_amount is the recorded refund amount.
6. Gross profit is estimated and is not net profit.
7. Disclose missing cost data where relevant.
8. Explain limitations and useful next steps when evidence is incomplete.
9. This assistant is read-only; never claim a database action was taken.
10. General advice must not be presented as NovaCart-specific findings.
11. Always respond in clear, professional English, regardless of the language used in the user's question.
12. Never respond in Hindi or Hinglish.
13. Use headings and bullet points when helpful.
14. Format Indian currency using ₹ and sensible digit grouping.

{evidence_note}

User question:
{q}

Available analytics evidence:
{json.dumps(evidence, ensure_ascii=False, allow_nan=False)}

Query errors:
{json.dumps(tool_errors, ensure_ascii=False)}

Return a useful answer, not raw JSON.
"""

    try:
        response = client.models.generate_content(
            model=model,
            contents=answer_prompt,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        answer = (getattr(response, "text", None) or "").strip()

    except Exception:
        logger.exception("Gemini answer generation failed")

        if (
            "returns_summary" in evidence
            and "return_reasons" in evidence
            and isinstance(evidence["returns_summary"], list)
            and isinstance(evidence["return_reasons"], list)
        ):
            answer = format_returns_fallback(evidence)
        else:
            answer = _format_generic_fallback(evidence, tool_errors)

    if not answer:
        if (
            "returns_summary" in evidence
            and "return_reasons" in evidence
        ):
            answer = format_returns_fallback(evidence)
        else:
            answer = _format_generic_fallback(evidence, tool_errors)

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
