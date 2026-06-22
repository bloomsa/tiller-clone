"""FastAPI app entrypoint: runs migrations on startup and mounts routes."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import db, migrations, seed
from app.routes import dashboard, imports, rules, transactions

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def _format_cents(cents: int | None) -> str:
    if cents is None:
        return ""
    return f"${cents / 100:,.2f}"


templates.env.filters["cents"] = _format_cents


@asynccontextmanager
async def lifespan(app: FastAPI):
    with db.get_conn() as conn:
        migrations.migrate(conn)
        seed.seed_defaults(conn)
    yield


app = FastAPI(title="Tiller Clone", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

# Routers attach their own templates via app.state.
app.state.templates = templates
app.include_router(dashboard.router)
app.include_router(imports.router)
app.include_router(transactions.router)
app.include_router(rules.router)
