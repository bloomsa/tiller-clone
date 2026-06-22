"""Aggregation queries for the dashboards. Amounts are signed cents in the DB;
these helpers return dollars for display."""
from __future__ import annotations

import sqlite3


def _filters(start, end, account_id) -> tuple[str, list]:
    where = ["1=1"]
    params: list = []
    if start:
        where.append("t.date >= ?"); params.append(start)
    if end:
        where.append("t.date <= ?"); params.append(end)
    if account_id:
        where.append("t.account_id = ?"); params.append(account_id)
    return " AND ".join(where), params


def spending_by_category(conn: sqlite3.Connection, start=None, end=None, account_id=None) -> list[dict]:
    """Outflow totals per category (expenses only; income categories excluded)."""
    where, params = _filters(start, end, account_id)
    rows = conn.execute(
        f"""
        SELECT COALESCE(c.name, 'Uncategorized') AS category,
               c.id AS category_id,
               -SUM(t.amount) AS cents
        FROM txn t
        LEFT JOIN category c ON c.id = t.category_id
        WHERE {where} AND t.amount < 0 AND COALESCE(c.is_income, 0) = 0
        GROUP BY t.category_id
        HAVING cents > 0
        ORDER BY cents DESC
        """,
        tuple(params),
    ).fetchall()
    return [{"category": r["category"], "category_id": r["category_id"],
             "amount": r["cents"] / 100} for r in rows]


def monthly_trends(conn: sqlite3.Connection, start=None, end=None, account_id=None) -> list[dict]:
    """Per-month income, expense (positive magnitude), and net cash flow."""
    where, params = _filters(start, end, account_id)
    rows = conn.execute(
        f"""
        SELECT substr(t.date, 1, 7) AS month,
               SUM(CASE WHEN t.amount > 0 THEN t.amount ELSE 0 END) AS income_cents,
               -SUM(CASE WHEN t.amount < 0 THEN t.amount ELSE 0 END) AS expense_cents,
               SUM(t.amount) AS net_cents
        FROM txn t
        WHERE {where}
        GROUP BY month
        ORDER BY month
        """,
        tuple(params),
    ).fetchall()
    return [
        {
            "month": r["month"],
            "income": (r["income_cents"] or 0) / 100,
            "expense": (r["expense_cents"] or 0) / 100,
            "net": (r["net_cents"] or 0) / 100,
        }
        for r in rows
    ]
