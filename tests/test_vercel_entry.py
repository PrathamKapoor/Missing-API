import pytest
from fastapi.testclient import TestClient

from api import index


def test_public_reads_do_not_provision_session_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(index, "SESSION_ROOT", tmp_path)
    with TestClient(index.app, base_url="https://testserver") as browser:
        for url in ("/api/health", "/api/index?_route=judge/check&lookup=stale", "/api/judge/refund"):
            reply = browser.get(url)
            assert reply.status_code == 200
            assert reply.headers["cache-control"] == "private, no-store"
            assert "set-cookie" not in reply.headers
        assert reply.json()["verdict"] == "INFORMATION_GAP"
    assert not list(tmp_path.iterdir())


def test_hosted_session_retention_evicts_the_least_recently_used_store(tmp_path, monkeypatch):
    monkeypatch.setattr(index, "SESSION_ROOT", tmp_path)
    monkeypatch.setattr(index, "MAX_SESSIONS", 2, raising=False)
    headers = {"X-Principal": "demo", "X-Role": "investigator"}
    with TestClient(index.app, base_url="https://testserver", headers=headers) as browser:
        def visit(cookie=None):
            browser.cookies.clear()
            if cookie:
                browser.cookies.set("mapi_demo", cookie, domain="testserver.local", path="/")
            response = browser.get("/api/audits")
            assert response.status_code == 200
            return browser.cookies["mapi_demo"], response.json()[0]["audit_id"]

        first, audit = visit()
        second, _ = visit()
        assert visit(first) == (first, audit)
        third, _ = visit()
        assert {folder.name for folder in tmp_path.iterdir()} == {first, third}
        replacement, _ = visit(second)
        assert replacement != second
        assert len(list(tmp_path.iterdir())) == 2


def test_invalid_route_response_is_private():
    with TestClient(index.app) as browser:
        response = browser.get("/api/index", params={"_route": "invalid route"})
        assert response.status_code == 404
        assert response.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize(("role", "status"), [(None, 401), ("invalid", 403)])
def test_rejected_roles_do_not_provision_session_storage(tmp_path, monkeypatch, role, status):
    monkeypatch.setattr(index, "SESSION_ROOT", tmp_path)
    headers = {"X-Principal": "demo"}
    if role:
        headers["X-Role"] = role
    with TestClient(index.app, base_url="https://testserver", headers=headers) as browser:
        reply = browser.post("/api/demo/reset")
        assert reply.status_code == status
        assert "set-cookie" not in reply.headers
    assert not list(tmp_path.iterdir())


def test_vercel_rewrite_preserves_parameters_and_isolates_browser_sessions(tmp_path, monkeypatch):
    monkeypatch.setattr(index, "SESSION_ROOT", tmp_path)
    headers = {"X-Principal": "deploy-check", "X-Role": "investigator"}
    with TestClient(index.app, base_url="https://testserver", headers=headers) as browser:
        reply = browser.get("/api/index", params={"_route": "judge/check", "lookup": "current"})
        assert reply.status_code == 200
        assert reply.json()["verdict"] == "SUFFICIENT"
        assert reply.headers["cache-control"] == "private, no-store"

        stale = browser.get("/api/index", params={"_route": "judge/check", "lookup": "stale"})
        assert stale.json()["verdict"] == "INFORMATION_GAP"
        assert stale.json()["freshness_assumption"]["status"] == "rejected"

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
    monkeypatch.setenv("MISSINGAPI_LIVE", "1")
    monkeypatch.setattr(GeminiProvider, "probe", lambda self: pytest.fail("Unexpected model probe"))
    headers = {"X-Principal": "demo", "X-Role": "investigator"}
    with TestClient(index.app, base_url="https://testserver", headers=headers) as browser:
        assert browser.get("/api/health?mode=live").status_code == 403
        assert browser.get("/api/health").json()["routes"]["investigator"]["mode"] == "replay"
        audit = browser.get("/api/audits").json()[0]
        path = f"/api/audits/{audit['audit_id']}/investigate"
        assert browser.post(path, json={"mode": "live"}).status_code == 403
        assert browser.post(path, json={"mode": "replay"}).status_code == 202


def test_hosted_requirements_match_the_package_dependencies():
    import tomllib
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    declared = set(tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"])
    hosted = {line.strip() for line in (root / "requirements.txt").read_text(encoding="utf-8").splitlines()
              if line.strip() and not line.startswith("#")}
    assert hosted == declared
