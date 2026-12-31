# DORA Tracker - DevOps project report

Maram HADJ ALI · ENICarthage · Dec 31, 2026 · Repository: https://github.com/MaramHadjAli/dora-tracker · Docker image: maramhadjali19/dora-tracker

DORA Tracker is a 148-line FastAPI service that records deployments and computes the four DORA metrics. The project’s own CI/CD pipeline reports each deployment to it, so the tool measures the delivery process that builds it.

## 1. Project and architecture

- **API:** FastAPI and SQLite in 148 lines: `POST` and `GET /deployments`, `GET /dora`, `/health`, `/metrics`; 7 pytest tests.
- **DORA metrics:** deployment frequency, lead time, change failure rate and time to restore (a failed deployment is restored at the next success of the same service and environment).

## 2. GitHub workflow and peer review

19 labelled issues, one branch and one pull request per task.

- **Review received (PR #21, Ons):** approved with five suggestions. I applied four (healthcheck on `127.0.0.1`, non-root user setup, recursive `.dockerignore`, Grafana credentials from environment variables) and declined `depends_on: service_healthy`, with a reply on the PR.
- **Review given (PR #8, `OnsChebel/task-api`):** I ran her code and found that a whitespace-only title returns 201 and that a `PUT` without `done` resets it to False. I posted five line comments and a summary, each with the reason and a fix.

## 3. CI/CD and security

The GitHub Actions pipeline (`.github/workflows/ci.yml`) runs on every pull request and on `main`. The run on `main` after the last merge succeeded in 4 minutes 16 seconds, including the Docker Hub publish job.

- **Lint and tests:** ruff clean, 7 tests passed.
- **SAST and secrets:** Bandit found 0 issues in 118 lines; Gitleaks passed.
- **Image scan:** Trivy first failed the build with 3 HIGH CVEs in Starlette 0.41.3, a FastAPI dependency. I upgraded the stack (FastAPI 0.170.8, Starlette 1.11.2), re-ran the tests, and the scan passed.
- **DAST:** OWASP ZAP baseline reported 0 failures, 1 warning (cacheable 404 pages) and 67 passed rules. The root path returns 404, so ZAP’s spider reached only 3 URLs.
- **Deployment:** the built image is deployed to an ephemeral kind cluster and smoke-tested (`/health`, `POST /deployments`, `/dora`), then published to Docker Hub from `main`.
- **Hardening:** non-root container (UID 10001), read-only root filesystem in Kubernetes, API key from an environment variable.

## 4. Observability

- **Metrics:** Prometheus scrapes `/metrics` every 5 s (target UP): request count and duration, `deployments_total`, `deployment_lead_time_seconds`.
- **Logs and traces:** JSON logs carry a `trace_id`; OpenTelemetry sends spans to Jaeger, which shows `dora-tracker` with 9 operations and 5-span `POST /deployments` traces.
- **Dashboard as code:** Grafana is provisioned from `observability/`. Three test deployments gave lead time 1050 s, failure rate 0.333 and time to restore 1800 s, as expected.

## 5. Docker, Compose and Kubernetes

- **Docker and Compose:** slim non-root image with a healthcheck (reported healthy); one command starts the API, Prometheus, Grafana and Jaeger.
- **Kubernetes (kind):** 2 replicas with probes, a security context and a NodePort service. Both pods reached `1/1 Running`, `/health` answered and a test deployment returned `{"id":1}`. The HPA, k6 test and chaos script are written but not executed.
- **Problems solved:** host port 8080 is reserved on Windows (moved to 18080, PR #23); kind needed cgroup v2.

## 6. Limitations and improvements

- SQLite in each pod gives different `/dora` data per replica. Improvement: PostgreSQL.
- ZAP covered only 3 URLs. Improvement: point ZAP at the OpenAPI schema.
- HPA, load test and chaos script not executed. Improvement: run them on the kind cluster.
