from app import categorize
from app.importer import service

SIGNED_CSV = (
    "Date,Description,Amount\n"
    "2026-01-15,WHOLE FOODS #123,-52.30\n"
    "2026-01-16,PAYROLL ACME INC,2000.00\n"
    "2026-01-17,STARBUCKS REF#888,-5.75\n"
)


def _import(conn, account_id, content, bank_key="generic_signed", filename="f.csv"):
    preview = service.prepare(conn, content, bank_key, account_id, filename)
    service.commit(conn, preview)
    return preview


def _txn_count(conn):
    return conn.execute("SELECT COUNT(*) AS n FROM txn").fetchone()["n"]


def test_basic_import_inserts_rows_and_autocats(conn, account_id):
    preview = _import(conn, account_id, SIGNED_CSV)
    assert preview.new_count == 3
    assert _txn_count(conn) == 3
    # Whole Foods -> Groceries, Payroll -> Income via seeded rules.
    groceries = conn.execute("SELECT id FROM category WHERE name='Groceries'").fetchone()["id"]
    wf = conn.execute("SELECT category_id FROM txn WHERE description LIKE 'WHOLE FOODS%'").fetchone()
    assert wf["category_id"] == groceries


def test_reimport_same_file_is_idempotent(conn, account_id):
    _import(conn, account_id, SIGNED_CSV)
    assert _txn_count(conn) == 3
    preview2 = _import(conn, account_id, SIGNED_CSV)
    assert preview2.dupe_count == 3
    assert preview2.new_count == 0
    assert _txn_count(conn) == 3  # no new rows


def test_overlapping_range_only_inserts_new(conn, account_id):
    _import(conn, account_id, SIGNED_CSV)
    overlapping = (
        "Date,Description,Amount\n"
        "2026-01-17,STARBUCKS REF#888,-5.75\n"      # dupe (same fp despite ref noise)
        "2026-01-18,TRADER JOES #44,-31.00\n"        # new
    )
    preview = _import(conn, account_id, overlapping)
    assert preview.dupe_count == 1
    assert preview.new_count == 1
    assert _txn_count(conn) == 4


def test_near_duplicate_is_flagged_not_dropped(conn, account_id):
    _import(conn, account_id, "Date,Description,Amount\n2026-01-15,COFFEE SHOP,-5.00\n")
    # Same account/date/amount but a genuinely different merchant description.
    near = "Date,Description,Amount\n2026-01-15,BOOK STORE,-5.00\n"
    preview = _import(conn, account_id, near)
    assert preview.near_dupe_count == 1
    assert _txn_count(conn) == 2  # inserted, not dropped
    flagged = conn.execute("SELECT COUNT(*) AS n FROM txn WHERE is_duplicate_flag=1").fetchone()["n"]
    assert flagged == 1


def test_undo_batch_removes_its_transactions(conn, account_id):
    preview = service.prepare(conn, SIGNED_CSV, "generic_signed", account_id, "f.csv")
    batch_id = service.commit(conn, preview)
    assert _txn_count(conn) == 3
    service.undo_batch(conn, batch_id)
    assert _txn_count(conn) == 0


def test_rerun_rules_respects_manual_stickiness(conn, account_id):
    _import(conn, account_id, SIGNED_CSV)
    shopping = conn.execute("SELECT id FROM category WHERE name='Shopping'").fetchone()["id"]
    # Manually move Whole Foods to Shopping and mark it sticky.
    conn.execute(
        "UPDATE txn SET category_id=?, manually_categorized=1 WHERE description LIKE 'WHOLE FOODS%'",
        (shopping,),
    )
    conn.commit()
    categorize.rerun_rules(conn, only_uncategorized=False)
    wf = conn.execute("SELECT category_id FROM txn WHERE description LIKE 'WHOLE FOODS%'").fetchone()
    assert wf["category_id"] == shopping  # not reverted to Groceries
