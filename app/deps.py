"""Shared FastAPI dependencies and helpers."""
from __future__ import annotations

from typing import Iterator

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app import db


def get_db() -> Iterator:
    """Yield a DB connection, committing on success (FastAPI dependency)."""
    conn = db.connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_templates(request: Request) -> Jinja2Templates:
    return request.app.state.templates
