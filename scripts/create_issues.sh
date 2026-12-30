#!/usr/bin/env bash
# Creates the project board backlog as GitHub issues. Run once, from the repo folder, after `gh auth login`.
set -euo pipefail
issue() { gh issue create --title "$1" --body "$2" --label "$3" >/dev/null && echo "created: $1"; }

gh label create backend   --color 1d76db --force >/dev/null
gh label create devops    --color 0e8a16 --force >/dev/null
gh label create security  --color d93f0b --force >/dev/null
gh label create observability --color fbca04 --force >/dev/null
gh label create docs      --color 5319e7 --force >/dev/null

issue "API: record deployments and compute DORA metrics" "POST /deployments, GET /deployments, GET /dora, validation, < 150 lines. Acceptance: pytest green." backend
issue "Tests: pytest for endpoints, DORA maths and API key" "Cover happy path, validation errors, empty data, auth." backend
issue "Docker: Dockerfile (non-root, healthcheck) and docker-compose" "Image runs as UID 10001, HEALTHCHECK, compose runs the full stack." devops
issue "CI: lint + test workflow on every PR" "GitHub Actions: ruff + pytest on push and pull_request." devops
issue "Observability: Prometheus metrics endpoint" "Request count, latency histogram, deployment counters, lead-time histogram." observability
issue "Observability: structured JSON logs" "One JSON line per request and per error, with trace_id." observability
issue "Observability: OpenTelemetry tracing to Jaeger" "Auto-instrument FastAPI, export OTLP/HTTP, view traces in Jaeger." observability
issue "Observability: Grafana dashboard as code" "Provision datasource + DORA dashboard from files." observability
issue "Security: SAST with Bandit and secret scan with Gitleaks" "Fail the pipeline on medium+ findings; keep the report as artifact." security
issue "Security: Trivy image scan" "Fail on fixable HIGH/CRITICAL vulnerabilities." security
issue "Security: DAST with OWASP ZAP baseline" "Run against the running container; keep the HTML report." security
issue "Kubernetes: manifests (Deployment, Service, probes, securityContext)" "Run on kind, 2 replicas, resource limits, non-root, read-only FS." devops
issue "Kubernetes: HPA + k6 load test" "Show autoscaling under load." devops
issue "CI/CD: ephemeral kind deploy + smoke test in the pipeline" "Deploy the built image to kind inside GitHub Actions." devops
issue "CI/CD: publish image to Docker Hub" "Push latest + short SHA on main." devops
issue "Dogfooding: pipeline reports each deployment to DORA Tracker" "scripts/record-deployment.sh called from the workflow." devops
issue "Chaos demo: kill pods while probing" "scripts/chaos.sh, document the result." devops
issue "Docs: README (setup, local run, Docker, API examples)" "Complete and tested instructions." docs
issue "Docs: final report (1-2 pages) and presentation (10 min)" "Architecture, tools, observability, security, Kubernetes, lessons learned." docs
