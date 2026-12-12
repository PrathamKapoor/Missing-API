import httpx
import pytest
from fastapi.testclient import TestClient

from api import index


@pytest.fixture
def store(monkeypatch):
    objects = {}
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "vercel_blob_rw_Demo_example")
    monkeypatch.setenv("VERCEL_ENV", "production")

    async def send(self, req, **kwargs):
        assert req.headers["authorization"] == "Bearer vercel_blob_rw_Demo_example"
        if req.method == "GET":
            if req.url.host == "vercel.com":
                return httpx.Response(200, json={"etag": objects[req.url.params["url"]][1]}, request=req)
            assert req.url.host == "demo.private.blob.vercel-storage.com"
            assert req.url.params["cache"] == "0"
            value = objects.get(req.url.path[1:])
            if value is None:
                return httpx.Response(404, request=req)
            return httpx.Response(200, content=value[0], headers={"etag": f'W/"{value[1]}"'}, request=req)
        key = req.url.params["pathname"]
        assert req.headers["x-vercel-blob-access"] == "private"
        if req.headers.get("x-if-match") != objects.get(key, (None, None))[1]:
            return httpx.Response(412, request=req)
        objects[key] = (req.content, str(hash(req.content)))
        return httpx.Response(200, json={}, request=req)

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    return objects


def visit(sid, path, body=None, role="investigator"):
    # Instantiate a different adapter and temporary workspace for every call.
    with TestClient(index.DemoSessions(index.app), base_url="https://testserver") as browser:
        if sid:
            browser.cookies.set("mapi_demo", sid, domain="testserver.local", path="/")
        return browser.request("GET" if body is None else "POST", path, json=body,
                               headers={"X-Principal": "test", "X-Role": role})


def test_switch_instances_at_every_step(store):
    first = visit(None, "/api/audits")
    sid = first.cookies["mapi_demo"]
    path = "/api/audits/" + first.json()[0]["audit_id"]
    assert visit(None, path).status_code == 404
    assert visit(sid, path + "/investigate", {"mode": "replay"}).status_code == 202
    audit = visit(sid, path).json()
    assert audit["run"]["status"] == "paused"
    question = audit["clarifications"][0]["id"]
    answer = path + "/clarifications/" + question + "/answer"
    assert visit(sid, answer, {"answer": "Confirmed"}, "partner_steward").status_code == 200
    assert visit(sid, path + "/investigate", {"mode": "replay"}).status_code == 202
    final = visit(sid, path).json()
    assert final["run"]["status"] == "finished"
    assert final["audit_id"] == audit["audit_id"]
    assert len(store) == 2


def test_unavailable_store_does_not_seed_replacement(store, monkeypatch):
    first = visit(None, "/api/audits")
    sid = first.cookies["mapi_demo"]
    key = next(iter(store))
    store[key] = (b"invalid", "tag")
    error = visit(sid, "/api/audits")
    assert error.status_code == 503 and "set-cookie" not in error.headers
    monkeypatch.delenv("BLOB_READ_WRITE_TOKEN")
    assert visit(sid, "/api/audits").status_code == 503


def test_stale_write_rejected_before_success(store, monkeypatch):
    first = visit(None, "/api/audits")
    sid = first.cookies["mapi_demo"]
    key = next(iter(store))
    real = index.session_app

    def concurrent_change(home):
        store[key] = (b"concurrent version", "newer")
        return real(home)

    monkeypatch.setattr(index, "session_app", concurrent_change)
    error = visit(sid, "/api/demo/reset", {})
    assert error.status_code == 409
    assert "set-cookie" not in error.headers
    assert store[key][1] == "newer"
