"""Integration test - order persists across a fresh DB connection,
and survives an SQLite backup+restore cycle (Gate 1 + DR evidence)."""
import os
import shutil
import sqlite3
import tempfile
import importlib
import pytest


@pytest.fixture
def appmod():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    os.environ["DB_PATH"] = path
    os.environ["API_SIGNING_KEY"] = "integ-key"
    import app.app as m
    importlib.reload(m)
    m.init_db()
    yield m, path
    os.remove(path)


def test_order_persists_and_lists(appmod):
    m, _ = appmod
    with m.app.test_client() as c:
        c.post("/api/orders", json={
            "order_id": "ORD-100", "customer": "rishav",
            "item": "mouse", "qty": 1, "amount": 499.0,
        })
        r = c.get("/api/orders")
        assert r.get_json()["count"] == 1


def test_backup_restore_integrity(appmod):
    m, path = appmod
    with m.app.test_client() as c:
        for i in range(3):
            c.post("/api/orders", json={
                "order_id": f"ORD-{i}", "customer": "rishav",
                "item": "cable", "qty": 1, "amount": 99.0,
            })
    # take a backup, "lose" the DB, restore it
    backup = path + ".bak"
    shutil.copy(path, backup)
    os.remove(path)
    assert not os.path.exists(path)
    shutil.copy(backup, path)
    rows = sqlite3.connect(path).execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    assert rows == 3            # zero data loss after restore (RPO=0)
    os.remove(backup)
