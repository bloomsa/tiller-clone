from pathlib import Path

from app import analytics
from app.importer import service

FIXTURES = Path(__file__).parent / "fixtures"


def _import_file(conn, account_id, name):
    content = (FIXTURES / name).read_bytes()
    preview = service.prepare(conn, content, "generic_signed", account_id, name)
    service.commit(conn, preview)
    return preview


def test_fixture_overlap_dedups_and_flags(conn, account_id):
    _import_file(conn, account_id, "bank_a_jan.csv")
    preview = _import_file(conn, account_id, "bank_a_jan_feb_overlap.csv")
    # Trader Joe's + PG&E are byte-identical -> exact dupes (skipped).
    # Amazon shares date+amount but its order code differs -> near-dupe (flagged, kept).
    assert preview.dupe_count == 2
    assert preview.near_dupe_count == 1
    assert preview.new_count == 5  # the 5 non-overlapping February rows
    # 8 from January + (5 new + 1 flagged Amazon) inserted from the second file.
    total = conn.execute("SELECT COUNT(*) AS n FROM txn").fetchone()["n"]
    assert total == 8 + 6
    flagged = conn.execute("SELECT COUNT(*) AS n FROM txn WHERE is_duplicate_flag=1").fetchone()["n"]
    assert flagged == 1


def test_spending_by_category_excludes_income(conn, account_id):
    _import_file(conn, account_id, "bank_a_jan.csv")
    spend = analytics.spending_by_category(conn)
    cats = {row["category"] for row in spend}
    assert "Income" not in cats          # payroll is income, excluded from spending
    assert "Groceries" in cats
    # All spending amounts are positive magnitudes.
    assert all(row["amount"] > 0 for row in spend)


def test_monthly_trends_income_and_expense(conn, account_id):
    _import_file(conn, account_id, "bank_a_jan.csv")
    trends = {t["month"]: t for t in analytics.monthly_trends(conn)}
    assert "2026-01" in trends
    jan = trends["2026-01"]
    assert jan["income"] == 3200.00
    assert jan["expense"] > 0
    assert round(jan["net"], 2) == round(jan["income"] - jan["expense"], 2)
