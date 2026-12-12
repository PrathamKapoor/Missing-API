import pytest
from fastapi.testclient import TestClient

from api import index


def test_vercel_rewrite_preserves_parameters_and_isolates_browser_sessions(tmp_path, monkeypatch):
    monkeypatch.setattr(index, "SESSION_ROOT", tmp_path)
    headers = {"X-Principal": "deploy-check", "X-Role": "investigator"}
    with TestClient(index.app, base_url="https://testserver", headers=headers) as browser:
        reply = browser.get("/api/index", params={"_route": "judge/check", "lookup": "current"})
        assert reply.status_code == 200
        assert reply.json()["verdict"] == "SUFFICIENT"
        assert reply.headers["cache-control"] == "private, no-store"

        refund = browser.get("/api/index", params={"_route": "judge/refund", "evidence": "timeout"})
        assert refund.status_code == 200
        assert refund.json()["verdict"] == "UNKNOWN"

        audit = browser.get("/api/index", params={"_route": "audits"}).json()[0]
        route = "audits/" + audit["audit_id"]
        with TestClient(index.app, base_url="https://testserver", headers=headers) as another:
            assert another.get("/api/index", params={"_route": route}).status_code == 404

        investigation = browser.post("/api/index", params={"_route": route + "/investigate"},
                                     json={"mode": "replay"})
        assert investigation.status_code == 202
        reloaded = browser.get("/api/index", params={"_route": route}).json()
        assert reloaded["run"]["status"] == "paused"


def test_hosted_demo_refuses_live_calls_before_model_probe(tmp_path, monkeypatch):
    from missingapi.agent.providers import GeminiProvider

    monkeypatch.setattr(index, "SESSION_ROOT", tmp_path)
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    monkeypatch.setattr(GeminiProvider, "probe", lambda self: pytest.fail("Unexpected model probe"))
    headers = {"X-Principal": "demo", "X-Role": "investigator"}
    with TestClient(index.app, base_url="https://testserver", headers=headers) as browser:
        assert browser.get("/api/health?mode=live").status_code == 403
        audit = browser.get("/api/audits").json()[0]
        path = f"/api/audits/{audit['audit_id']}/investigate"
        assert browser.post(path, json={"mode": "live"}).status_code == 403
        assert browser.post(path, json={"mode": "replay"}).status_code == 202
