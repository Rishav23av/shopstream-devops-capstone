# ShopStream — End-to-End DevOps Automation Platform

**ENSP461 — DevOps & Automation Capstone**
**Student:** Rishav · **Roll:** 2301730245 · **Program:** B.Tech CSE (AI & ML), Section D
**Domain:** *ShopStream — E-Commerce Order & Inventory Microservice*

An end-to-end DevOps platform around a small Flask microservice: automated
test gates, a hardened container, security scanning, Vault-managed secrets,
Infrastructure-as-Code, a Kubernetes canary rollout with automatic rollback,
full observability, structured logging, and disaster recovery.

---

## 1. Architecture (the pipeline)

```
  git push (main)
        │
        ▼
 ┌─────────────────────────────────────────────────────────────┐
 │  CI/CD  (Jenkinsfile  /  .github/workflows/ci-cd.yml)        │
 │                                                               │
 │  Gate 1  pytest unit + integration   → JUnit XML             │
 │  Gate 2  hardened non-root Docker build                      │
 │  Gate 3  Trivy IaC + container vulnerability scan            │
 │  Gate 4  HashiCorp Vault KV v2 secret sync (zero plaintext)  │
 │  Deploy  kubectl apply → stable (v1.0.0) + canary (v1.1.0)   │
 │  Gate 5  SLO verify → AUTO-ROLLBACK on error-budget breach   │
 └─────────────────────────────────────────────────────────────┘
        │
        ▼
 Infra:   Terraform  +  idempotent Ansible
 Runtime: Kubernetes (Minikube, ns "capstone") — HPA, NetworkPolicy,
          liveness/readiness probes, weighted stable/canary routing
 GitOps:  reconciler self-heals drift from the Git source of truth
 Observe: Prometheus /metrics + SLO alerts + Grafana dashboard
 Logs:    structured JSON → Logstash pipeline
 DR:      online SQLite backup, SHA-256 verified restore, failover (RPO=0)
```

## 2. Environment

Ubuntu 24.04 LTS (WSL2) · Docker · Kubernetes (Minikube) · Terraform · Ansible ·
Prometheus · Grafana · HashiCorp Vault · Trivy · Python 3.12 / Flask.

## 3. Repository layout

| Path | Purpose |
|------|---------|
| `app/` | Flask order & inventory microservice (SQLite, HMAC-signed orders, `/metrics`) |
| `tests/` | `test_unit.py`, `test_integration.py` (incl. backup/restore DR check) |
| `Dockerfile`, `docker-compose.yml` | Hardened non-root image; local app + Prometheus + Grafana |
| `Jenkinsfile`, `.github/workflows/ci-cd.yml` | Jenkins (full) and GitHub Actions (CI subset) |
| `infra/terraform/` | IaC — network + data volume |
| `infra/ansible/` | Idempotent host provisioning |
| `k8s/` | namespace, config, secret, stable+canary deployments, service, HPA, NetworkPolicy |
| `monitoring/` | `prometheus.yml`, `alerts.yml` (SLO), `grafana-dashboard.json` |
| `logging/` | `logstash.conf`, `sample-logs.jsonl` |
| `security/` | `vault-policy.hcl` (least-privilege), `sync_vault_secret.sh` |
| `ops/` | `gitops_reconciler.sh`, `canary_rollout.sh` (SLO verify + rollback) |
| `dr/` | `backup.sh`, `failover_restore.sh` |
| `docs/logs/`, `docs/screenshots/` | Captured run logs and screenshots |

## 4. The 8 capstone capabilities (maps to the lab)

1. **Automated test gates** — `pytest` unit + integration block the pipeline on failure.
2. **Containerization & DevSecOps** — non-root image + Trivy scan of IaC and image.
3. **Infrastructure as Code** — Terraform + idempotent Ansible.
4. **Secret management** — Vault KV v2, least-privilege policy, synced at deploy; no plaintext in Git.
5. **Kubernetes deployment** — stable + canary, probes, HPA, NetworkPolicy.
6. **Canary + auto-rollback** — weighted routing, error budget (20%), automatic rollback.
7. **Observability & logging** — Prometheus metrics, SLO alerts, Grafana, JSON logs → Logstash.
8. **Disaster recovery** — verified SQLite backup, restore, failover, RPO=0 with measured RTO.

## 5. Quick execution

```bash
# --- tests (Gate 1) ---
python3 -m venv .venv && .venv/bin/pip install -r app/requirements.txt pytest
PYTHONPATH=. .venv/bin/pytest tests/ -v --junitxml=docs/logs/junit.xml

# --- run locally ---
PYTHONPATH=. .venv/bin/python app/app.py        # http://127.0.0.1:5000
# or the full stack with monitoring:
docker compose up --build

# --- build both versions (Gate 2) ---
docker build --build-arg APP_VERSION=1.0.0 -t shopstream-app:1.0.0 .
docker build --build-arg APP_VERSION=1.1.0 -t shopstream-app:1.1.0 .

# --- security (Gate 3) ---
trivy config k8s/
trivy image --severity HIGH,CRITICAL --ignore-unfixed shopstream-app:1.1.0

# --- infra ---
(cd infra/terraform && terraform init && terraform apply -auto-approve)
ansible-playbook -i infra/ansible/inventory.ini infra/ansible/site.yml

# --- kubernetes + canary ---
minikube start -p capstone && minikube profile capstone
minikube -p capstone addons enable metrics-server
minikube -p capstone image load shopstream-app:1.0.0
minikube -p capstone image load shopstream-app:1.1.0
bash security/sync_vault_secret.sh
kubectl apply -f k8s/
bash ops/gitops_reconciler.sh
bash ops/canary_rollout.sh --verify

# --- disaster recovery ---
DB_PATH=/tmp/shopstream.db bash dr/backup.sh
DB_PATH=/tmp/shopstream.db bash dr/failover_restore.sh
```

## 6. API

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | service info + signing-key fingerprint + uptime |
| GET | `/health` | liveness (`{"status":"UP"}`) |
| GET | `/ready` | readiness (checks DB) |
| GET | `/metrics` | Prometheus metrics |
| GET | `/api/orders` | list all orders |
| POST | `/api/orders` | create an order (HMAC-SHA256 signed) |

```bash
curl -s localhost:5000/api/orders -H 'Content-Type: application/json' \
  -d '{"order_id":"ORD-1","customer":"rishav","item":"keyboard","qty":2,"amount":1999}'
```

---

*Built for the ENSP461 DevOps & Automation capstone. All run logs under `docs/logs/`.*
