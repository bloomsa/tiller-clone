"""Dashboard page + JSON data endpoints for Chart.js."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app import analytics
from app.deps import get_db, get_templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, conn=Depends(get_db)):
    accounts = conn.execute("SELECT * FROM account ORDER BY name").fetchall()
    has_data = conn.execute("SELECT 1 FROM txn LIMIT 1").fetchone() is not None
    templates = get_templates(request)
    return templates.TemplateResponse(
        request, "dashboard.html", {"accounts": accounts, "has_data": has_data}
    )


@router.get("/api/spending-by-category")
def api_spending(start: str | None = None, end: str | None = None,
                 account_id: int | None = None, conn=Depends(get_db)):
    return analytics.spending_by_category(conn, start, end, account_id)


@router.get("/api/monthly-trends")
def api_trends(start: str | None = None, end: str | None = None,
               account_id: int | None = None, conn=Depends(get_db)):
    return analytics.monthly_trends(conn, start, end, account_id)
