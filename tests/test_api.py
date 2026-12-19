import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("app.main.DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr("app.main.API_KEY", None)
    from app.main import app

    return TestClient(app)


def deploy(client, status, commit_at, deployed_at, service="shop"):
    return client.post("/deployments", json={"service": service, "sha": "abc123", "status": status,
                                             "commit_at": commit_at, "deployed_at": deployed_at})


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_create_and_list(client):
    r = deploy(client, "success", "2026-12-01T10:00:00Z", "2026-12-01T10:30:00Z")
    assert r.status_code == 201
    assert len(client.get("/deployments").json()) == 1


def test_rejects_invalid_status_and_time_travel(client):
    assert deploy(client, "weird", "2026-12-01T10:00:00Z", "2026-12-01T11:00:00Z").status_code == 422
    assert deploy(client, "success", "2026-12-01T12:00:00Z", "2026-12-01T11:00:00Z").status_code == 422


def test_dora_metrics(client):
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    iso = lambda m: (now - timedelta(minutes=m)).isoformat()  # noqa: E731
    deploy(client, "success", iso(200), iso(180))  # lead time 20 min
    deploy(client, "failed", iso(150), iso(120))  # failure, restored 60 min later
    deploy(client, "success", iso(100), iso(60))  # lead time 40 min
    m = client.get("/dora?days=1").json()
    assert m["total"] == 3
    assert m["change_failure_rate"] == pytest.approx(0.333, abs=0.001)
    assert m["lead_time_seconds"] == pytest.approx(1800)
    assert m["time_to_restore_seconds"] == pytest.approx(3600)
    assert m["deployment_frequency_per_day"] == 2


def test_dora_empty(client):
    m = client.get("/dora").json()
    assert m["total"] == 0 and m["change_failure_rate"] is None


def test_metrics_endpoint(client):
    client.get("/health")
    body = client.get("/metrics").text
    assert 'http_requests_total{method="GET",path="/health",status="200"}' in body
    assert "http_request_duration_seconds_bucket" in body


def test_api_key_enforced(client, monkeypatch):
    monkeypatch.setattr("app.main.API_KEY", "secret")
    payload = {"service": "s", "sha": "a", "status": "success", "commit_at": "2026-12-01T10:00:00Z"}
    assert client.post("/deployments", json=payload).status_code == 401
    assert client.post("/deployments", json=payload, headers={"X-API-Key": "secret"}).status_code == 201
