"""Transactions list with filters + manual recategorization."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.deps import get_db, get_templates

router = APIRouter()


@router.get("/transactions", response_class=HTMLResponse)
def list_transactions(
    request: Request,
    start: str | None = None,
    end: str | None = None,
    account_id: int | None = None,
    category_id: int | None = None,
    review: int = 0,
    conn=Depends(get_db),
):
    where = ["1=1"]
    params: list = []
    if start:
        where.append("t.date >= ?"); params.append(start)
    if end:
        where.append("t.date <= ?"); params.append(end)
    if account_id:
        where.append("t.account_id = ?"); params.append(account_id)
    if category_id:
        where.append("t.category_id = ?"); params.append(category_id)
    if review:
        where.append("t.is_duplicate_flag = 1")

    rows = conn.execute(
        f"""
        SELECT t.*, a.name AS account_name, c.name AS category_name
        FROM txn t
        JOIN account a ON a.id = t.account_id
        LEFT JOIN category c ON c.id = t.category_id
        WHERE {' AND '.join(where)}
        ORDER BY t.date DESC, t.id DESC
        LIMIT 1000
        """,
        tuple(params),
    ).fetchall()

    accounts = conn.execute("SELECT * FROM account ORDER BY name").fetchall()
    categories = conn.execute("SELECT * FROM category ORDER BY grp, name").fetchall()
    templates = get_templates(request)
    return templates.TemplateResponse(
        request,
        "transactions.html",
        {
            "rows": rows,
            "accounts": accounts,
            "categories": categories,
            "filters": {
                "start": start or "", "end": end or "",
                "account_id": account_id, "category_id": category_id, "review": review,
            },
        },
    )


@router.post("/transactions/{txn_id}/categorize")
def recategorize(
    txn_id: int,
    category_id: int = Form(...),
    redirect: str = Form("/transactions"),
    conn=Depends(get_db),
):
    # Manual assignment is sticky against future rule re-runs.
    conn.execute(
        "UPDATE txn SET category_id = ?, manually_categorized = 1 WHERE id = ?",
        (category_id, txn_id),
    )
    return RedirectResponse(redirect, status_code=303)
