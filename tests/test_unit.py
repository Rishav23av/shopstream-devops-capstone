"""Unit tests - exercise the service's logic in isolation (Gate 1)."""
import os
import tempfile
import importlib
import pytest


@pytest.fixture
def client():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    os.environ["DB_PATH"] = path
    os.environ["API_SIGNING_KEY"] = "unit-test-key"
    import app.app as appmod
    importlib.reload(appmod)
    appmod.init_db()
    appmod.app.config["TESTING"] = True
    with appmod.app.test_client() as c:
        yield c
    os.remove(path)


def test_health_is_up(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json()["status"] == "UP"


def test_ready_ok(client):
    r = client.get("/ready")
    assert r.status_code == 200


def test_root_has_version(client):
    r = client.get("/")
    body = r.get_json()
    assert "version" in body and "secret_fingerprint" in body


def test_metrics_exposes_counters(client):
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "shopstream_http_requests_total" in r.get_data(as_text=True)


def test_create_order_ok(client):
    r = client.post("/api/orders", json={
        "order_id": "ORD-1", "customer": "rishav",
        "item": "keyboard", "qty": 2, "amount": 1999.0,
    })
    assert r.status_code == 201
    assert r.get_json()["status"] == "created"


def test_create_order_validation(client):
    r = client.post("/api/orders", json={"order_id": "ORD-2"})
    assert r.status_code == 400


def test_signature_is_deterministic(client):
    import app.app as appmod
    s1 = appmod.sign("ORD-9", "rishav", 100.0, "INR")
    s2 = appmod.sign("ORD-9", "rishav", 100.0, "INR")
    assert s1 == s2 and len(s1) == 64
