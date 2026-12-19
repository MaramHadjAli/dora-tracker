"""DORA Tracker API: records deployments and computes DORA metrics."""
import json
import logging
import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from opentelemetry import trace
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel

DB_PATH = os.getenv("DB_PATH", "dora.db")
API_KEY = os.getenv("API_KEY")  # if set, POST /deployments requires the X-API-Key header


class JsonFormatter(logging.Formatter):  # one JSON object per log line, with the trace id when a span is active
    def format(self, record):
        data = {"ts": self.formatTime(record), "level": record.levelname, "msg": record.getMessage()}
        data.update(getattr(record, "fields", {}))
        ctx = trace.get_current_span().get_span_context()
        if ctx.is_valid:
            data["trace_id"] = format(ctx.trace_id, "032x")
        return json.dumps(data)


log = logging.getLogger("dora")
log.setLevel(logging.INFO)
log.addHandler(logging.StreamHandler())
log.handlers[0].setFormatter(JsonFormatter())

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "path", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency", ["path"])
DEPLOYS = Counter("deployments_total", "Recorded deployments", ["service", "env", "status"])
LEAD = Histogram("deployment_lead_time_seconds", "Commit to deploy time", buckets=(60, 300, 900, 3600, 14400, 86400))

app = FastAPI(title="DORA Tracker", version="1.0.0")

if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):  # tracing is enabled only when a collector is configured
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider(resource=Resource.create({"service.name": "dora-tracker"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app)


class Deployment(BaseModel):
    service: str
    env: str = "prod"
    sha: str
    status: Literal["success", "failed"]
    commit_at: datetime
    deployed_at: datetime | None = None


def utc(d: datetime) -> datetime:
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE IF NOT EXISTS deployments (id INTEGER PRIMARY KEY, service TEXT, env TEXT,"
                " sha TEXT, status TEXT, commit_at TEXT, deployed_at TEXT)")
    return con


def check_key(x_api_key: str | None = Header(None)):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(401, "invalid API key")


@app.middleware("http")
async def observe(request: Request, call_next):
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error", extra={"fields": {"path": request.url.path}})
        response = JSONResponse({"detail": "internal error"}, status_code=500)
    path = getattr(request.scope.get("route"), "path", "unmatched")  # route template keeps labels low-cardinality
    elapsed = time.perf_counter() - start
    REQUESTS.labels(request.method, path, response.status_code).inc()
    LATENCY.labels(path).observe(elapsed)
    log.info("request", extra={"fields": {"method": request.method, "path": request.url.path,
                                          "status": response.status_code, "ms": round(elapsed * 1000, 2)}})
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/deployments", status_code=201, dependencies=[Depends(check_key)])
def add_deployment(d: Deployment):
    deployed = utc(d.deployed_at or datetime.now(timezone.utc))
    commit = utc(d.commit_at)
    if deployed < commit:
        raise HTTPException(422, "deployed_at must be after commit_at")
    with db() as con:
        cur = con.execute("INSERT INTO deployments (service, env, sha, status, commit_at, deployed_at)"
                          " VALUES (?,?,?,?,?,?)",
                          (d.service, d.env, d.sha, d.status, commit.isoformat(), deployed.isoformat()))
    DEPLOYS.labels(d.service, d.env, d.status).inc()
    if d.status == "success":
        LEAD.observe((deployed - commit).total_seconds())
    return {"id": cur.lastrowid}


@app.get("/deployments")
def list_deployments(limit: int = 50):
    rows = db().execute("SELECT * FROM deployments ORDER BY deployed_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


@app.get("/dora")
def dora(days: int = 30, service: str | None = None):
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    rows = db().execute("SELECT * FROM deployments WHERE deployed_at >= ? AND (? IS NULL OR service = ?)"
                        " ORDER BY deployed_at", (since, service, service)).fetchall()
    ok = [r for r in rows if r["status"] == "success"]
    t, avg = datetime.fromisoformat, lambda xs: round(sum(xs) / len(xs), 1) if xs else None
    lead = [(t(r["deployed_at"]) - t(r["commit_at"])).total_seconds() for r in ok]
    restore = []
    for f in (r for r in rows if r["status"] == "failed"):
        fix = next((r for r in ok if (r["service"], r["env"]) == (f["service"], f["env"])
                    and r["deployed_at"] > f["deployed_at"]), None)
        if fix:
            restore.append((t(fix["deployed_at"]) - t(f["deployed_at"])).total_seconds())
    return {"window_days": days, "total": len(rows),
            "deployment_frequency_per_day": round(len(ok) / days, 3),
            "lead_time_seconds": avg(lead),
            "change_failure_rate": round((len(rows) - len(ok)) / len(rows), 3) if rows else None,
            "time_to_restore_seconds": avg(restore)}
