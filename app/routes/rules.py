"""AutoCat rule CRUD + re-run action."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app import categorize
from app.deps import get_db, get_templates

router = APIRouter()


@router.get("/rules", response_class=HTMLResponse)
def rules_page(request: Request, conn=Depends(get_db)):
    rules = conn.execute(
        """
        SELECT r.*, c.name AS category_name
        FROM category_rule r JOIN category c ON c.id = r.target_category_id
        ORDER BY r.priority ASC, r.id ASC
        """
    ).fetchall()
    categories = conn.execute("SELECT * FROM category ORDER BY grp, name").fetchall()
    templates = get_templates(request)
    return templates.TemplateResponse(
        request, "rules.html", {"rules": rules, "categories": categories}
    )


@router.post("/rules")
def create_rule(
    match_type: str = Form("keyword"),
    pattern: str = Form(...),
    target_category_id: int = Form(...),
    priority: int = Form(100),
    conn=Depends(get_db),
):
    conn.execute(
        "INSERT INTO category_rule (match_type, pattern, target_category_id, priority) "
        "VALUES (?, ?, ?, ?)",
        (match_type, pattern.strip(), target_category_id, priority),
    )
    return RedirectResponse("/rules", status_code=303)


@router.post("/rules/{rule_id}/delete")
def delete_rule(rule_id: int, conn=Depends(get_db)):
    conn.execute("DELETE FROM category_rule WHERE id = ?", (rule_id,))
    return RedirectResponse("/rules", status_code=303)


@router.post("/rules/rerun")
def rerun(only_uncategorized: int = Form(1), conn=Depends(get_db)):
    categorize.rerun_rules(conn, only_uncategorized=bool(only_uncategorized))
    return RedirectResponse("/rules", status_code=303)
