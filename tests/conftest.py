import tempfile
from pathlib import Path

import pytest

from app import db, migrations, seed


@pytest.fixture
def conn():
    path = Path(tempfile.mktemp(suffix=".db"))
    c = db.connect(path)
    migrations.migrate(c)
    seed.seed_defaults(c)
    yield c
    c.close()
    path.unlink(missing_ok=True)
    Path(str(path) + "-wal").unlink(missing_ok=True)
    Path(str(path) + "-shm").unlink(missing_ok=True)


@pytest.fixture
def account_id(conn):
    return conn.execute(
        "INSERT INTO account (name, type) VALUES ('Test Checking', 'checking')"
    ).lastrowid
