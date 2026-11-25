#!/usr/bin/env python3
"""
ShopStream - E-Commerce Order & Inventory Microservice (ENSP461 Capstone)
Student: Rishav (2301730245)

A small but production-shaped Flask service:
  - persists orders to SQLite
  - signs every order with HMAC-SHA256 (integrity)
  - exposes health / readiness / Prometheus metrics
  - supports fault injection (FAULT_RATE) so the stable and canary
    versions behave differently during a weighted rollout
"""
import os
import time
import json
import hmac
import hashlib
import sqlite3
import uuid
from flask import Flask, request, jsonify, g, Response

# ---------------------------------------------------------------- config
APP_VERSION    = os.environ.get("APP_VERSION", "1.0.0")
DEPLOY_SLOT    = os.environ.get("DEPLOY_SLOT", "stable")
DB_PATH        = os.environ.get("DB_PATH", "/tmp/shopstream.db")
FAULT_RATE     = float(os.environ.get("FAULT_RATE", "0.0"))   # 0.0 .. 1.0
API_SIGNING_KEY = os.environ.get("API_SIGNING_KEY", "dev-local-placeholder-key")
PORT           = int(os.environ.get("PORT", "5000"))

START_TIME = time.time()
app = Flask(__name__)

# ---------------------------------------------------------------- metrics
METRICS = {
    "requests_total": 0,
    "errors_total": 0,
    "request_duration_sum": 0.0,
}

# ---------------------------------------------------------------- db
def get_db():
    db = getattr(g, "_db", None)
    if db is None:
        db = g._db = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db


def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS orders (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id   TEXT UNIQUE NOT NULL,
            customer   TEXT NOT NULL,
            item       TEXT NOT NULL,
            qty        INTEGER NOT NULL,
            amount     REAL NOT NULL,
            currency   TEXT NOT NULL DEFAULT 'INR',
            signature  TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    con.commit()
    con.close()


@app.teardown_appcontext
def close_db(exc):
    db = getattr(g, "_db", None)
    if db is not None:
        db.close()


# ---------------------------------------------------------------- helpers
def sign(order_id, customer, amount, currency):
    msg = f"{order_id}:{customer}:{amount}:{currency}".encode()
    return hmac.new(API_SIGNING_KEY.encode(), msg, hashlib.sha256).hexdigest()


def key_fingerprint():
    return hashlib.sha256(API_SIGNING_KEY.encode()).hexdigest()[:16]


def log_line(path, status, trace_id):
    print(json.dumps({
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "level": "info" if status < 500 else "error",
        "service": "shopstream",
        "version": APP_VERSION,
        "slot": DEPLOY_SLOT,
        "path": path,
        "status": status,
        "trace_id": trace_id,
    }), flush=True)


# ---------------------------------------------------------------- request hooks
@app.before_request
def _start_timer():
    g._t0 = time.time()
    g._trace = uuid.uuid4().hex[:12]


@app.after_request
def _after(resp):
    dur = time.time() - getattr(g, "_t0", time.time())
    METRICS["requests_total"] += 1
    METRICS["request_duration_sum"] += dur
    if resp.status_code >= 500:
        METRICS["errors_total"] += 1
    resp.headers["X-App-Version"] = APP_VERSION
    resp.headers["X-Deploy-Slot"] = DEPLOY_SLOT
    resp.headers["X-Trace-Id"] = getattr(g, "_trace", "-")
    log_line(request.path, resp.status_code, getattr(g, "_trace", "-"))
    return resp


# ---------------------------------------------------------------- routes
@app.route("/")
def root():
    return jsonify({
        "service": "ShopStream - E-Commerce Order & Inventory Microservice",
        "version": APP_VERSION,
        "slot": DEPLOY_SLOT,
        "secret_fingerprint": key_fingerprint(),
        "uptime_seconds": round(time.time() - START_TIME, 1),
    })


@app.route("/health")
def health():
    return jsonify({"status": "UP", "version": APP_VERSION, "slot": DEPLOY_SLOT})


@app.route("/ready")
def ready():
    try:
        get_db().execute("SELECT COUNT(*) FROM orders").fetchone()
        return jsonify({"status": "READY"}), 200
    except Exception as e:
        return jsonify({"status": "NOT_READY", "error": str(e)}), 503


@app.route("/metrics")
def metrics():
    lbl = f'version="{APP_VERSION}",slot="{DEPLOY_SLOT}"'
    try:
        records = get_db().execute("SELECT COUNT(*) AS c FROM orders").fetchone()["c"]
    except Exception:
        records = 0
    body = (
        "# HELP shopstream_http_requests_total Total HTTP requests\n"
        "# TYPE shopstream_http_requests_total counter\n"
        f'shopstream_http_requests_total{{{lbl}}} {METRICS["requests_total"]}\n'
        "# HELP shopstream_http_errors_total Total 5xx responses\n"
        "# TYPE shopstream_http_errors_total counter\n"
        f'shopstream_http_errors_total{{{lbl}}} {METRICS["errors_total"]}\n'
        "# HELP shopstream_http_request_duration_seconds_sum Summed request duration\n"
        "# TYPE shopstream_http_request_duration_seconds_sum counter\n"
        f'shopstream_http_request_duration_seconds_sum{{{lbl}}} {METRICS["request_duration_sum"]:.6f}\n'
        "# HELP shopstream_records_total Orders currently stored\n"
        "# TYPE shopstream_records_total gauge\n"
        f'shopstream_records_total{{{lbl}}} {records}\n'
    )
    return Response(body, mimetype="text/plain")


@app.route("/api/orders", methods=["GET", "POST"])
def orders():
    # fault injection for canary testing (never on probe paths)
    if FAULT_RATE > 0 and uuid.uuid4().int % 100 < int(FAULT_RATE * 100):
        return jsonify({"error": "injected fault (canary)"}), 500

    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        order_id = data.get("order_id")
        customer = data.get("customer")
        item     = data.get("item")
        qty      = data.get("qty")
        amount   = data.get("amount")
        currency = data.get("currency", "INR")

        if not order_id or not customer or not item:
            return jsonify({"error": "order_id, customer and item are required"}), 400
        try:
            qty = int(qty)
            amount = float(amount)
        except (TypeError, ValueError):
            return jsonify({"error": "qty must be int and amount must be numeric"}), 400

        signature = sign(order_id, customer, amount, currency)
        db = get_db()
        db.execute(
            "INSERT OR REPLACE INTO orders "
            "(order_id, customer, item, qty, amount, currency, signature, created_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (order_id, customer, item, qty, amount, currency, signature,
             time.strftime("%Y-%m-%dT%H:%M:%S")),
        )
        db.commit()
        return jsonify({
            "status": "created",
            "order_id": order_id,
            "signature": signature[:16] + "...",
        }), 201

    rows = get_db().execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    return jsonify({"count": len(rows), "orders": [dict(r) for r in rows]})


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=PORT)
