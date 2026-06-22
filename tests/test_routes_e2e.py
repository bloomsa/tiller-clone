"""End-to-end HTTP tests through the FastAPI app against a temp DB."""
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db as dbmod

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def client(monkeypatch):
    tmp = Path(tempfile.mktemp(suffix=".db"))
    monkeypatch.setattr(dbmod, "DB_PATH", tmp)
    from app.main import app
    with TestClient(app) as c:   # lifespan runs migrations + seed
        yield c
    for suffix in ("", "-wal", "-shm"):
        Path(str(tmp) + suffix).unlink(missing_ok=True)


def test_full_flow(client):
    # Dashboard renders with no data.
    assert client.get("/").status_code == 200

    # Create an account.
    r = client.post("/accounts", data={"name": "Checking", "type": "checking"},
                    follow_redirects=False)
    assert r.status_code == 303
    account_id = client.app  # noqa  (fetch id below)
    aid = 1

    # Preview an import.
    csv_bytes = (FIXTURES / "bank_a_jan.csv").read_bytes()
    r = client.post(
        "/import/preview",
        data={"account_id": aid, "bank_key": "generic_signed"},
        files={"file": ("bank_a_jan.csv", csv_bytes, "text/csv")},
    )
    assert r.status_code == 200
    assert "8 new" in r.text

    # Extract the commit token from the preview HTML and confirm.
    import re
    token = re.search(r'name="token" value="(\w+)"', r.text).group(1)
    r = client.post("/import/commit", data={"token": token}, follow_redirects=False)
    assert r.status_code == 303

    # Transactions page now lists rows.
    r = client.get("/transactions")
    assert r.status_code == 200
    assert "WHOLE FOODS" in r.text

    # Dashboard APIs return data.
    spend = client.get("/api/spending-by-category").json()
    assert any(row["category"] == "Groceries" for row in spend)
    trends = client.get("/api/monthly-trends").json()
    assert any(t["month"] == "2026-01" for t in trends)

    # Re-import the same file -> all dupes, no new rows.
    r = client.post(
        "/import/preview",
        data={"account_id": aid, "bank_key": "generic_signed"},
        files={"file": ("bank_a_jan.csv", csv_bytes, "text/csv")},
    )
    assert "8 duplicates" in r.text

    # Rules page + re-run.
    assert client.get("/rules").status_code == 200
    assert client.post("/rules/rerun", data={"only_uncategorized": "1"},
                       follow_redirects=False).status_code == 303
