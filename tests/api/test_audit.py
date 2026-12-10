from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep

from fastapi.testclient import TestClient
import pytest


GOOD = "cq_backup_confirmed"
PROXY = "cq_any_booking"
LOOKUP = "nv_interline_lookup"


def headers(role="investigator"):
    return {"X-Principal": role + "-test", "X-Role": role}


@pytest.fixture
def client(tmp_path, monkeypatch):
    from missingapi.api import create_app

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return TestClient(create_app(tmp_path))


def new_audit(client, key="test"):
    response = client.post("/api/audits", headers=headers(), json={
        "fixture_id": "airline-last-seat", "idempotency_key": key,
    })
    assert response.status_code in {200, 201}, response.text
    data = response.json()
    return "/api/audits/" + data["audit_id"], data


def post(client, path, data=None, role="investigator"):
    response = client.post(path, json=data, headers=headers(role))
    assert response.status_code == 200, response.text
    return response.json()


def start_investigation(client, url, mode="simulated"):
    response = client.post(url + "/investigate", json={"mode": mode}, headers=headers())
    assert response.status_code == 202, response.text
    return response.json()


def wait_for_run(client, url):
    deadline = monotonic() + 10
    while monotonic() < deadline:
        response = client.get(url, headers=headers())
        assert response.status_code == 200, response.text
        view = response.json()
        if view["run"]["status"] != "running":
            return view
        sleep(0.01)
    pytest.fail("Investigation did not finish or pause")


def investigate(client, url, mode="simulated"):
    start_investigation(client, url, mode)
    return wait_for_run(client, url)


def confirm_mapping(client, url, mode="simulated"):
    view = investigate(client, url, mode)
    assert view["run"]["status"] == "paused"
    question = next(c for c in view["clarifications"] if c["status"] == "open")
    assert question["assumption_id"] == "AS-4"
    return post(client, url + "/clarifications/" + question["id"] + "/answer",
                {"answer": "Confirmed"}, "partner_steward")


def approve(client, url, bundle_digest, role):
    return post(client, url + "/approvals", {"decision": "approve", "bundle_digest": bundle_digest, "note": ""}, role)


def lookup(client, url, revision):
    return post(client, url + "/inventory",
                {"expected_revision": revision, "observation_id": LOOKUP, "in_inventory": True}, "service_owner")


def test_create_is_idempotent(client):
    assert new_audit(client)[0] == new_audit(client)[0]
    assert len(client.get("/api/audits", headers=headers()).json()) == 1


def test_role_and_candidate_validation(client):
    url, audit = new_audit(client)
    assert client.get(url).status_code == 401
    assert client.get(url + "/evidence", headers=headers()).status_code == 403
    evidence = client.get(url + "/evidence", headers=headers("qa")).json()
    assert evidence["worlds"][0]["truth"]
    checked = post(client, url + "/verify")
    assert checked["witnesses"] and not checked["witnesses"][0]["valid_actions"]
    for role in ("investigator", "qa"):
        history = client.get(url + "/findings", headers=headers(role)).json()
        witness = history[0]["witnesses"][0]
        assert bool(witness["world_ids"]) is (role == "qa")
        assert bool(witness["valid_actions"]) is (role == "qa")
    assert client.post(url + "/approvals", headers=headers(), json={
        "decision": "approve", "bundle_digest": audit["bundle_digest"], "note": "",
    }).status_code == 403
    assert client.post(url + "/candidates", headers=headers(), json={"candidate_ids": ["invented"]}).status_code == 422


def test_lookup_withdraws_and_invalidates(client):
    url, _ = new_audit(client)
    confirm_mapping(client, url)
    staged = post(client, url + "/candidates", {"candidate_ids": [GOOD]})
    rehearsal = post(client, url + "/rehearsals", {"candidate_ids": [GOOD]})
    assert rehearsal["passed"]
    current = client.get(url, headers=headers()).json()
    approve(client, url, current["bundle_digest"], "service_owner")
    updated = lookup(client, url, staged["revision"])
    assert updated["state"] == "withdrawn"
    assert updated["finding"]["verdict"] == "SUFFICIENT"
    assert updated["proposal"]["status"] == "withdrawn"
    assert updated["approvals"][0]["valid"] is False
    assert updated["approvals"][0]["invalid_reason"]
    assert client.post(url + "/approvals", headers=headers("partner_steward"), json={
        "decision": "approve", "bundle_digest": current["bundle_digest"], "note": "",
    }).status_code == 409


def test_proxy_fails_on_waitlist(client):
    url, _ = new_audit(client)
    result = post(client, url + "/rehearsals", {"candidate_ids": [PROXY]})
    assert result["after_verdict"] == "INFORMATION_GAP"
    assert result["passed"] is False
    assert any("waitlist" in failure["detail"].lower() for failure in result["failures"])


def test_duplicate_release_uses_one_change_request(client):
    url, _ = new_audit(client)
    confirm_mapping(client, url)
    audit = investigate(client, url)
    assert audit["state"] == "awaiting_release_approval"
    approve(client, url, audit["bundle_digest"], "service_owner")
    assert client.post(url + "/release", headers=headers("service_owner"),
                       json={"idempotency_key": "receipt"}).status_code == 409
    approve(client, url, audit["bundle_digest"], "partner_steward")
    def release(key):
        return post(client, url + "/release", {"idempotency_key": key}, "service_owner")

    with ThreadPoolExecutor(max_workers=3) as executor:
        first, duplicate, another = executor.map(release, ["receipt", "receipt", "another"])
    assert first == duplicate == another
    assert release("another") == first
    fault = client.post(url + "/faults", headers=headers("qa"), json={"source_id": GOOD, "mode": "timeout"})
    assert fault.status_code == 409
    current = client.get(url, headers=headers()).json()
    assert current["state"] == "released"
    assert current["release"] == first

def test_bundle_uses_current_availability_after_recovery(client):
    url, _ = new_audit(client)
    observation = "nv_pnr_status"
    post(client, url + "/faults", {"source_id": observation, "mode": "timeout"}, "qa")
    assert post(client, url + "/verify")["verdict"] == "UNKNOWN"
    post(client, url + "/faults", {"source_id": observation, "mode": "recover"}, "qa")
    response = client.get(url + "/bundle", headers=headers("service_owner"))
    assert response.status_code == 200
    bundle = response.json()
    assert bundle["unavailable"] == bundle["finding"]["unavailable"] == [GOOD]
    assert bundle["finding"]["verdict"] == "INFORMATION_GAP"
    confirm_mapping(client, url)
    assert post(client, url + "/rehearsals", {"candidate_ids": [GOOD]})["passed"]
    current = client.get(url, headers=headers()).json()
    assert current["finding"]["verdict"] == "INFORMATION_GAP"


def test_denial_requires_a_new_rehearsal_and_fresh_approvals(client):
    url, _ = new_audit(client)
    confirm_mapping(client, url)
    audit = investigate(client, url)
    approve(client, url, audit["bundle_digest"], "service_owner")
    denied = post(client, url + "/approvals", {
        "decision": "deny", "bundle_digest": audit["bundle_digest"], "note": "Review purpose scope.",
    }, "partner_steward")
    assert denied["proposal"]["status"] == "denied"
    assert not denied["approvals"][0]["valid"]
    assert client.post(url + "/release", json={"idempotency_key": "denied"},
                       headers=headers("service_owner")).status_code == 409
    assert post(client, url + "/rehearsals", {"candidate_ids": [GOOD]})["passed"]
    current = client.get(url, headers=headers()).json()
    assert current["proposal"]["status"] == "proposed"

def test_script_without_provenance_is_simulated(tmp_path, monkeypatch):
    from missingapi.api import create_app

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    recording = tmp_path / "airline-last-seat.json"
    recording.write_text('{"mode":"live","turns":[{"name":"inspect_inventory"}]}', encoding="utf-8")
    client = TestClient(create_app(tmp_path / "data", recordings=tmp_path))
    for path in ("/api/health", "/api/health?mode=replay"):
        route = client.get(path).json()["routes"]["investigator"]
        assert route["mode"] == "simulated"
        assert route["detail"] == "Scripted planner (no model)"


def test_report_uses_sentences_and_audit_filename(client):
    url, audit = new_audit(client)
    post(client, url + "/verify")
    report = client.get(url + "/report", headers=headers()).json()
    assert report["verdict"] == "Information gap"
    assert "same" in report["blocker"]
    assert "4 reviewed situations" in report["proof_scope"]
    assert "Investigator" in report["next_owner_action"]
    assert report["replay_command"] == f"python -m missingapi.replay check missingapi-{audit['audit_id']}-bundle.json"
