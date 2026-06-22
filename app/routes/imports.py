"""CSV import routes: upload -> preview -> confirm, plus account creation + undo."""
from __future__ import annotations

import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse

from app import db as dbmod
from app.deps import get_db, get_templates
from app.importer import service
from app.importer.mappings import load_mappings
from app.importer.parser import ParseError

router = APIRouter()

UPLOAD_DIR = Path(__file__).resolve().parents[2] / "data" / "uploads"


def _cat_names(conn) -> dict[int, str]:
    return {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM category").fetchall()}


@router.get("/import", response_class=HTMLResponse)
def import_page(request: Request, conn=Depends(get_db)):
    templates = get_templates(request)
    accounts = conn.execute("SELECT * FROM account ORDER BY name").fetchall()
    batches = conn.execute(
        "SELECT * FROM import_batch ORDER BY id DESC LIMIT 10"
    ).fetchall()
    return templates.TemplateResponse(
        request,
        "import.html",
        {"accounts": accounts, "mappings": load_mappings(), "batches": batches},
    )


@router.post("/accounts")
def create_account(
    name: str = Form(...),
    type: str = Form("checking"),
    institution: str = Form(""),
    conn=Depends(get_db),
):
    conn.execute(
        "INSERT OR IGNORE INTO account (name, type, institution) VALUES (?, ?, ?)",
        (name.strip(), type, institution.strip() or None),
    )
    return RedirectResponse("/import", status_code=303)


@router.post("/import/preview", response_class=HTMLResponse)
async def preview_import(
    request: Request,
    account_id: int = Form(...),
    bank_key: str = Form(...),
    file: UploadFile = File(...),
    conn=Depends(get_db),
):
    content = await file.read()
    templates = get_templates(request)

    # Parse first so a bad file/format doesn't leave a stashed upload behind and
    # surfaces a clear message instead of a 500.
    try:
        preview = service.prepare(
            conn, content, bank_key, account_id, file.filename or "upload.csv"
        )
    except ParseError as e:
        accounts = conn.execute("SELECT * FROM account ORDER BY name").fetchall()
        batches = conn.execute(
            "SELECT * FROM import_batch ORDER BY id DESC LIMIT 10"
        ).fetchall()
        return templates.TemplateResponse(
            request,
            "import.html",
            {
                "accounts": accounts,
                "mappings": load_mappings(),
                "batches": batches,
                "error": str(e),
            },
            status_code=400,
        )

    # Stash the upload so /import/commit can re-parse the exact same bytes.
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    (UPLOAD_DIR / f"{token}.csv").write_bytes(content)
    (UPLOAD_DIR / f"{token}.json").write_text(
        json.dumps(
            {"account_id": account_id, "bank_key": bank_key, "filename": file.filename}
        )
    )

    return templates.TemplateResponse(
        request,
        "import_preview.html",
        {"preview": preview, "token": token, "cat_names": _cat_names(conn)},
    )


@router.post("/import/commit")
def commit_import(token: str = Form(...), conn=Depends(get_db)):
    meta_path = UPLOAD_DIR / f"{token}.json"
    csv_path = UPLOAD_DIR / f"{token}.csv"
    if not meta_path.exists() or not csv_path.exists():
        return RedirectResponse("/import", status_code=303)

    meta = json.loads(meta_path.read_text())
    content = csv_path.read_bytes()
    preview = service.prepare(
        conn, content, meta["bank_key"], meta["account_id"], meta["filename"]
    )
    service.commit(conn, preview)

    # Clean up the stashed upload.
    csv_path.unlink(missing_ok=True)
    meta_path.unlink(missing_ok=True)
    return RedirectResponse("/transactions", status_code=303)


@router.post("/import/{batch_id}/undo")
def undo_import(batch_id: int, conn=Depends(get_db)):
    service.undo_batch(conn, batch_id)
    return RedirectResponse("/import", status_code=303)
