# DORA Tracker

A tiny FastAPI service (< 150 lines) that **records deployments and computes the four DORA metrics**
(deployment frequency, lead time for changes, change failure rate, time to restore).
Its own CI/CD pipeline reports every deployment to it, so the project measures its own DevOps performance.

```
GitHub Actions ??????POST /deployments????????? FastAPI ??????/metrics????????? Prometheus ????????? Grafana (dashboard as code)
                                         ????????? OpenTelemetry traces ????????? Jaeger
                                         ????????? structured JSON logs (with trace_id)
Docker image ??? Docker Hub ??? Kubernetes (kind): 2+ replicas, probes, HPA
```

## API

| Method | Path | Description |
|---|---|---|
| POST | `/deployments` | Record a deployment (`X-API-Key` header required if `API_KEY` is set) |
| GET | `/deployments?limit=50` | Latest deployments |
| GET | `/dora?days=30&service=name` | DORA metrics over a window |
| GET | `/health` | Liveness/readiness |
| GET | `/metrics` | Prometheus metrics |
| GET | `/docs` | Swagger UI |

```bash
curl -X POST localhost:8000/deployments -H 'content-type: application/json' -d '{
  "service": "shop", "env": "prod", "sha": "abc123", "status": "success",
  "commit_at": "2026-12-20T09:00:00Z", "deployed_at": "2026-12-20T09:25:00Z"}'
curl "localhost:8000/dora?days=7"
```

`status` is `success` or `failed`. A failed deployment is "restored" at the next successful deployment of the same service and environment.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest -q && ruff check .
uvicorn app.main:app --reload                             # http://localhost:8000/docs
```

## Docker and the observability stack

```bash
docker compose up --build -d
```

| Service | URL |
|---|---|
| API | http://localhost:8000/docs |
| Prometheus | http://localhost:9090 |
| Grafana (admin / admin) | http://localhost:3000 ??? dashboard **DORA Tracker** is provisioned from `observability/` |
| Jaeger (traces) | http://localhost:16686 ??? service `dora-tracker` |

Observability: metrics (`http_requests_total`, `http_request_duration_seconds`, `deployments_total`,
`deployment_lead_time_seconds`), JSON logs on stdout (one object per request, includes `trace_id`), and
OpenTelemetry traces exported to Jaeger when `OTEL_EXPORTER_OTLP_ENDPOINT` is set.

## Kubernetes (kind)

```bash
kind create cluster --name dora --config k8s/kind-config.yaml
docker build -t dora-tracker:local .
kind load docker-image dora-tracker:local --name dora
kubectl apply -f k8s/namespace.yaml -f k8s/deployment.yaml -f k8s/service.yaml
kubectl -n dora rollout status deployment/dora-tracker
curl localhost:18080/health                                 # NodePort mapped to host port 18080
```

Autoscaling and resilience demos:

```bash
bash scripts/install-metrics-server.sh && kubectl apply -f k8s/hpa.yaml
k6 run k6/load.js                                          # watch: kubectl -n dora get hpa -w
bash scripts/chaos.sh                                      # kills pods while probing /health
```

Published image: `docker pull <dockerhub-user>/dora-tracker:latest`.

> **Known limitation:** state is a SQLite file in an `emptyDir`, so each replica has its own data.
> This is fine for a demo; for real use, swap `db()` for PostgreSQL (shared state) ??? see the report.

## CI/CD (`.github/workflows/ci.yml`)

| Job | What it does |
|---|---|
| `test` | `ruff` lint + `pytest` |
| `sast` | **Bandit** static analysis (fails on medium+) and **Gitleaks** secret scan |
| `build` | Builds the Docker image once and shares it as an artifact |
| `image-scan` | **Trivy** scan of the image (fails on fixable HIGH/CRITICAL) |
| `dast` | Runs the container and attacks it with **OWASP ZAP baseline**; HTML report as artifact |
| `deploy-kind` | Creates an ephemeral **kind** cluster, deploys the manifests, runs a smoke test |
| `publish` | Pushes the image to Docker Hub (main only) |
| `record-deployment` | Reports the result to a running DORA Tracker (optional) |

Repository settings to add: secrets `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`; optional variable `DORA_URL`
and secret `DORA_API_KEY` to enable the self-reporting step.
