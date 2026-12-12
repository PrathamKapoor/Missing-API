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
    deadline = monotonic() + 30  # liveness check only; warm runs finish in under 4 s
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


def test_offline_resume_normalizes_legacy_live_mode(tmp_path, monkeypatch):
    from missingapi.api import create_app, routes

    app = create_app(tmp_path, inline_worker=True, offline_only=True)
    client = TestClient(app)
    url, audit = new_audit(client)
    store = app.state.store
    with store.transaction(write=True) as conn:
        data = store.read(conn, audit["audit_id"])
        data["run_control"] = {"status": "failed", "requested": "live"}
        store.save(conn, data)

    select = routes.select_route

    def offline_select(fixture_id, requested, **kwargs):
        assert requested != "live"
        assert not kwargs["live_enabled"]
        return select(fixture_id, requested, **kwargs)

    monkeypatch.setattr(routes, "select_route", offline_select)
    response = client.post(url + "/investigate", headers=headers())
    assert response.status_code == 202
    assert response.json()["mode"] == "replay"
    reloaded = client.get(url, headers=headers()).json()
    assert reloaded["run"]["status"] == "paused"
    assert reloaded["mode"] == "replay"


def test_stale_lookup_stays_insufficient_on_store_reload(tmp_path):
    from missingapi.api import create_app

    browser = TestClient(create_app(tmp_path))
    current_url, current = new_audit(browser)
    current = lookup(browser, current_url, current["revision"])
    assert current["finding"]["verdict"] == "SUFFICIENT"

    stale = post(browser, "/api/audits", {"fixture_id": "airline-interline-lag", "idempotency_key": "lag"})
    stale_url = "/api/audits/" + stale["audit_id"]
    stale = lookup(browser, stale_url, stale["revision"])
    assert stale["finding"]["verdict"] == "INFORMATION_GAP"

    reloaded = TestClient(create_app(tmp_path))
    assert reloaded.get(current_url, headers=headers()).json()["finding"]["verdict"] == "SUFFICIENT"
    assert reloaded.get(stale_url, headers=headers("service_owner")).json()["finding"] == stale["finding"]
    assert post(reloaded, stale_url + "/verify")["verdict"] == "INFORMATION_GAP"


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
    view = client.get(url, headers=headers()).json()
    assert view["rehearsal"] == result
    assert not view["proposal"]["candidate_ids"]


def test_proxy_rehearsal_refusal_preserves_a_staged_passing_rehearsal(client):
    url, _ = new_audit(client)
    confirm_mapping(client, url)
    passed = post(client, url + "/rehearsals", {"candidate_ids": [GOOD]})
    assert passed["passed"]
    response = client.post(url + "/rehearsals", headers=headers(), json={"candidate_ids": [PROXY]})
    assert response.status_code == 409
    assert "waitlisted" in response.json()["detail"]
    current = client.get(url, headers=headers()).json()
    assert current["proposal"]["candidate_ids"] == [GOOD]
    assert current["rehearsal"] == passed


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

def test_investigator_findings_keep_counts_without_revealing_worlds(client):
    url, _ = new_audit(client)
    checked = post(client, url + "/verify")
    review = client.get(url, headers=headers("qa")).json()["finding"]
    audit = client.get(url, headers=headers()).json()
    history = client.get(url + "/findings", headers=headers()).json()
    for finding in (checked, audit["finding"], history[-1]):
        assert [item["world_count"] for item in finding["classes"]] == [
            len(item["world_ids"]) for item in review["classes"]
        ]
        assert finding["witnesses"][0]["witness_size"] == len(review["witnesses"][0]["world_ids"])
        assert all(not item["world_ids"] for item in finding["classes"] + finding["witnesses"])
        assert all(not item["valid_actions"] for item in finding["witnesses"])
        assert all(world_id not in str(finding) for item in review["classes"] for world_id in item["world_ids"])


def test_named_lookup_withdraws_the_proposal(client):
    url, _ = new_audit(client)
    confirm_mapping(client, url)
    staged = post(client, url + "/candidates", {"candidate_ids": [GOOD]})
    updated = lookup(client, url, staged["revision"])
    label = next(item["label"] for item in updated["inventory"] if item["id"] == LOOKUP)
    assert label in updated["proposal"]["reason"]
    assert label in next(entry["summary"] for entry in updated["timeline"] if entry["kind"] == "withdrawn")
    assert label in client.get(url + "/report", headers=headers()).json()["decision"]


def test_waitlist_proxy_cannot_be_staged(client):
    url, _ = new_audit(client)
    response = client.post(url + "/candidates", headers=headers(), json={"candidate_ids": [PROXY]})
    assert response.status_code == 409
    assert "waitlisted" in response.json()["detail"].lower()
    audit = client.get(url, headers=headers()).json()
    assert not audit["proposal"]["candidate_ids"]
    assert any("waitlisted" in entry["summary"].lower() for entry in audit["timeline"])


def test_approval_rechecks_search_after_proposal_changes_the_digest(client, monkeypatch):
    from missingapi import verifier

    url, _ = new_audit(client)
    clarified = confirm_mapping(client, url)
    post(client, url + "/repairs")
    staged = post(client, url + "/candidates", {"candidate_ids": [GOOD]})
    assert staged["bundle_digest"] != clarified["bundle_digest"]
    assert post(client, url + "/rehearsals", {"candidate_ids": [GOOD]})["passed"]
    original = verifier.search_repairs

    def inconclusive(*args, **kwargs):
        result = original(*args, **kwargs)
        return result.model_copy(update={"optimality": "unresolved"})

    monkeypatch.setattr(verifier, "search_repairs", inconclusive)
    response = client.post(url + "/approvals", headers=headers("service_owner"), json={
        "decision": "approve", "bundle_digest": staged["bundle_digest"], "note": "",
    })
    assert response.status_code == 409
    assert "minimal" in response.json()["detail"].lower()
    audit = client.get(url, headers=headers()).json()
    assert audit["state"] == "rehearsed"
    assert audit["repair"]["optimality"] == "unresolved"
    assert audit["approvals"] == []
    assert any(entry["summary"] == response.json()["detail"] for entry in audit["timeline"])


def test_withdrawal_supersedes_a_released_receipt(client):
    url, _ = new_audit(client)
    confirm_mapping(client, url)
    ready = investigate(client, url)
    for role in ("service_owner", "partner_steward"):
        approve(client, url, ready["bundle_digest"], role)
    receipt = post(client, url + "/release", {"idempotency_key": "release"}, "service_owner")
    updated = lookup(client, url, ready["revision"])
    assert updated["release"] is None
    assert updated["superseded_release"]["change_request_id"] == receipt["change_request_id"]
    assert updated["superseded_release"]["status"] == "superseded"
    reason = updated["superseded_release"]["reason"]
    assert "must not be acted on" in reason
    assert all(not item["valid"] and reason in item["invalid_reason"] for item in updated["approvals"])
    report = client.get(url + "/report", headers=headers()).json()
    assert receipt["change_request_id"] in report["decision"]
    assert "superseded" in report["decision"]
    assert "must not be acted on" in report["decision"]
    repeat = post(client, url + "/release", {"idempotency_key": "release"}, "service_owner")
    assert repeat["status"] == "superseded"
    assert repeat["receipt_id"] == receipt["receipt_id"]
    assert client.post(url + "/release", headers=headers("service_owner"),
                       json={"idempotency_key": "another"}).status_code == 409

@pytest.mark.parametrize("tie", [False, True])
def test_approval_requires_exact_minimal_set_and_accepts_ties(client, monkeypatch, tie):
    from missingapi import fixtures

    load = fixtures.load

    def without_waitlisted_cases(fixture_id):
        model = load(fixture_id)
        model.worlds = model.worlds[:2]
        if tie:
            candidates = {candidate.id: candidate for candidate in model.candidates}
            candidates[PROXY].cost.scalar = candidates[GOOD].cost.scalar
        return model

    monkeypatch.setattr(fixtures, "load", without_waitlisted_cases)
    url, _ = new_audit(client)
    confirm_mapping(client, url)
    staged = post(client, url + "/candidates", {"candidate_ids": [GOOD]})
    assert post(client, url + "/rehearsals", {"candidate_ids": [GOOD]})["passed"]
    response = client.post(url + "/approvals", headers=headers("service_owner"), json={
        "decision": "approve", "bundle_digest": staged["bundle_digest"], "note": "",
    })
    view = client.get(url, headers=headers()).json()
    minimal = {tuple(item["candidates"]) for item in view["repair"]["minimal"]}
    assert (PROXY,) in minimal
    if tie:
        assert (GOOD,) in minimal
        assert response.status_code == 200
        assert view["state"] == "awaiting_release_approval"
    else:
        assert (GOOD,) not in minimal
        assert response.status_code == 409
        assert view["state"] == "rehearsed"

def test_unverified_legacy_bundle_loses_its_release_action(client, monkeypatch):
    from missingapi import verifier

    url, initial = new_audit(client)
    confirm_mapping(client, url)
    ready = investigate(client, url)
    for role in ("service_owner", "partner_steward"):
        approve(client, url, ready["bundle_digest"], role)

    # Simulate a saved approval from before search results were bound to the bundle.
    store = client.app.state.store
    with store.transaction(write=True) as conn:
        data = store.read(conn, initial["audit_id"])
        data.pop("repair_bundle_digest")
        store.save(conn, data)

    original = verifier.search_repairs

    def inconclusive(*args, **kwargs):
        return original(*args, **kwargs).model_copy(update={"optimality": "unresolved"})

    monkeypatch.setattr(verifier, "search_repairs", inconclusive)
    response = client.post(url + "/release", headers=headers("service_owner"), json={"idempotency_key": "old"})
    assert response.status_code == 409
    changed = client.get(url, headers=headers()).json()
    assert changed["state"] == "investigating"
    assert changed["next_action"]["id"] != "release"
    assert changed["repair_bundle_digest"] == ready["bundle_digest"]
    assert all(not approval["valid"] for approval in changed["approvals"])
