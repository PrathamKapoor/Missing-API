from copy import deepcopy
import json
from pathlib import Path
from threading import Event

from fastapi.testclient import TestClient
import pytest

from missingapi import fixtures
from test_audit import GOOD, confirm_mapping, headers, investigate, new_audit, post, start_investigation, wait_for_run


@pytest.fixture
def app_args(tmp_path, monkeypatch):
    from missingapi.api import create_app

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return create_app, tmp_path


def recorded_fixture(root):
    path = root / "recordings"
    path.mkdir()
    original = Path("recordings/scripted/airline-last-seat.json")
    script = json.loads(original.read_text(encoding="utf-8"))
    script["provenance"] = {"source": "live", "provider": "gemini", "model": "test-model",
                            "recorded_at": "2026-12-11T10:00:00Z", "audit_fixture_revision": "r1"}
    script["turns"].insert(4, {"name": "ask_clarification", "args": {
        "question": "Confirm AS-4", "role": "partner_steward", "assumption_id": "AS-4",
    }})
    (path / "airline-last-seat.json").write_text(json.dumps(script), encoding="utf-8")
    return path


def test_replay_prompts_exclude_restricted_evidence(app_args, monkeypatch):
    from missingapi.agent.providers import ReplayProvider

    create_app, root = app_args
    seen = []
    original = ReplayProvider.turn

    def capture(self, context, history, tools):
        seen.append(json.dumps([context, deepcopy(history), tools]))
        return original(self, context, history, tools)

    monkeypatch.setattr(ReplayProvider, "turn", capture)
    client = TestClient(create_app(root, recordings=recorded_fixture(root)))
    url, _ = new_audit(client)
    confirm_mapping(client, url, "replay")
    result = investigate(client, url, "replay")
    assert result["state"] == "awaiting_release_approval"
    worlds = fixtures.load("airline-last-seat").worlds
    forbidden = ["truth", "valid_actions", "world_ids", "partner_records", "evaluator"]
    forbidden.extend(value for world in worlds for value in (world.id, world.label))
    assert len(seen) > 3
    assert all(item not in prompt for item in forbidden for prompt in seen)
    assert all(entry["mode"] == "replay" for entry in result["timeline"] if entry["kind"] != "created")


@pytest.mark.parametrize("answer", ["Confirmed", "I cannot confirm the source semantics."])
def test_disputed_source_pauses_and_restart_resumes(app_args, monkeypatch, answer):
    from missingapi.agent.providers import SimulatedProvider

    create_app, root = app_args
    original_load = fixtures.load

    def disputed(fixture_id):
        model = original_load(fixture_id)
        next(o for o in model.observations if o.id == "nv_pnr_status").disputed = True
        next(a for a in model.contract.assumptions if a.id == "AS-4").status = "approved"
        return model

    monkeypatch.setattr(fixtures, "load", disputed)
    calls = []
    original_turn = SimulatedProvider.turn

    def capture(self, context, history, tools):
        calls.append(len(history))
        return original_turn(self, context, history, tools)

    monkeypatch.setattr(SimulatedProvider, "turn", capture)
    url, _ = new_audit(TestClient(create_app(root)))
    paused = investigate(TestClient(create_app(root)), url)
    assert paused["finding"]["verdict"] == "UNKNOWN"
    assert paused["next_action"]["role"] == "partner_steward"
    clarification = paused["clarifications"][0]
    checkpoint_count = len(paused["checkpoints"])
    restarted = TestClient(create_app(root))
    assert investigate(restarted, url)["checkpoints"] == paused["checkpoints"]
    assert len(calls) == checkpoint_count
    answer_url = url + "/clarifications/" + clarification["id"] + "/answer"
    assert restarted.post(answer_url, json={"answer": "Confirmed"}, headers=headers()).status_code == 403
    answered = post(restarted, answer_url, {"answer": answer}, "partner_steward")
    assert answered["next_action"]["role"] == "investigator"
    result = investigate(restarted, url)
    if answer == "Confirmed":
        assert result["state"] == "awaiting_release_approval"
    else:
        assert result["state"] == "investigating"
        assert result["finding"]["verdict"] == "UNKNOWN"
        affected = next(o for o in result["inventory"] if o["id"] == "nv_pnr_status")
        assert not affected["usable"]
    assert result["checkpoints"][:checkpoint_count] == paused["checkpoints"]
    assert calls == list(range(len(calls)))


def test_timeout_unknown_and_recovery_resume(app_args):
    create_app, root = app_args
    recordings = recorded_fixture(root)
    client = TestClient(create_app(root, recordings=recordings))
    url, _ = new_audit(client)
    confirm_mapping(client, url, "replay")
    post(client, url + "/faults", {"source_id": GOOD, "mode": "timeout"}, "qa")
    partial = investigate(client, url, "replay")
    assert partial["rehearsal"]["after_verdict"] == "UNKNOWN"
    assert any(row["call"]["attempts"] == 3 and row["predicate_output"] == "unknown"
               for row in partial["rehearsal"]["trace"] if row["call"])
    assert partial["checkpoints"][-1]["status"] == "retry"
    client = TestClient(create_app(root, recordings=recordings))
    unchanged = investigate(client, url, "replay")
    assert unchanged["checkpoints"] == partial["checkpoints"]
    recovered = post(client, url + "/faults", {"source_id": GOOD, "mode": "recover"}, "qa")
    assert recovered["rehearsal"]["after_verdict"] == "UNKNOWN"
    done = investigate(client, url, "replay")
    assert done["state"] == "awaiting_release_approval"
    assert done["rehearsal"]["after_verdict"] == "SUFFICIENT"
    assert any(cp["step"] == "rehearse" and cp["attempt"] == 2 for cp in done["checkpoints"])

def test_gemini_model_discovery_and_tool_turn_use_offline_transport(app_args, monkeypatch):
    import httpx
    from missingapi.agent import providers

    create_app, root = app_args
    monkeypatch.setenv("GEMINI_API_KEY", "offline-test-key")
    monkeypatch.setenv("MISSINGAPI_MODEL", "models/test-model")
    prompts = []
    backoffs = []
    probes = []
    monkeypatch.setattr(providers, "sleep", backoffs.append)

    def respond(request):
        assert request.headers["x-goog-api-key"] == "offline-test-key"
        if request.method == "GET":
            assert request.url.path == "/v1beta/models"
            if "pageToken" not in request.url.params:
                return httpx.Response(200, json={"nextPageToken": "page2"})
            return httpx.Response(200, json={"models": [{
                "name": "models/test-model", "supportedGenerationMethods": ["generateContent"],
            }]})
        assert request.url.path == "/v1beta/models/test-model:generateContent"
        body = json.loads(request.content)
        assert request.extensions["timeout"]["read"] == 60
        assert body["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "low"}
        if "tools" not in body:
            probes.append(body)
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "OK"}]}}]})
        prompts.append(body)
        if len(prompts) == 1:
            return httpx.Response(503, json={"error": {"message": "high demand"}})
        if len(prompts) == 2:
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [
                {"text": "I will inspect the inventory."},
                {"functionCall": {"id": "call-a", "name": "inspect_inventory", "args": {}},
                 "thoughtSignature": "test-signature"},
            ]}}]})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "Done."}]}}]})

    transport = httpx.Client(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(providers.httpx, "request", transport.request)
    client = TestClient(create_app(root, record_live=True, recordings=root / "recordings"))
    assert client.get("/api/health?mode=live").json()["routes"]["investigator"]["available"]
    url, _ = new_audit(client)
    result = investigate(client, url, "live")
    assert result["run"]["status"] == "finished"
    assert any(c["step"] == "inspect_inventory" for c in result["checkpoints"])
    attempts = [c for c in result["checkpoints"] if c["step"] == "provider:generateContent"]
    assert [(c["attempt"], c["status_code"]) for c in attempts] == [(1, 503), (2, 200), (1, 200)]
    assert len(probes) == 1
    assert backoffs == [2]
    assert len(prompts) == 3
    assert prompts[2]["contents"][-2]["parts"][-1]["thoughtSignature"] == "test-signature"
    assert prompts[2]["contents"][-1]["parts"][0]["functionResponse"]["id"] == "call-a"
    context_events = [entry["detail"] for entry in result["timeline"] if entry["kind"] == "provider:context"]
    sizes = [len(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode())
             for body in prompts[1:]]
    assert context_events == [
        {"before_bytes": size, "after_bytes": size, "limit_bytes": 65536, "omitted_pairs": 0} for size in sizes
    ]
    recorded = json.loads((root / "recordings" / "airline-last-seat.json").read_text())
    assert recorded["turns"][0]["name"] == "inspect_inventory"
    assert recorded["turns"][0]["text"] == "I will inspect the inventory."
    assert recorded["provenance"]["model"] == "test-model"
    assert recorded["provenance"]["source"] == "live"
    assert recorded["provenance"]["recorded_at"]
    assert recorded["provenance"]["audit_fixture_revision"] == "r1"
    assert recorded["final_text"] == "Done."
    assert "offline-test-key" not in json.dumps(result)
    assert "offline-test-key" not in json.dumps(prompts)


def test_context_overflow_fails_run_without_generating(app_args, monkeypatch):
    from missingapi.agent.providers import GeminiProvider, SimulatedProvider

    create_app, root = app_args
    provider = GeminiProvider("fake", "test")
    sent = []
    monkeypatch.setattr(provider, "generate", lambda request: sent.append(request) or {})

    def overflow(_, context, history, tools):
        return provider.turn({**context, "large_policy": "x" * 70000}, history, tools)

    monkeypatch.setattr(SimulatedProvider, "turn", overflow)
    client = TestClient(create_app(root))
    url, _ = new_audit(client)
    result = investigate(client, url)
    assert sent == []
    assert result["run"]["status"] == "failed"
    assert result["run"]["error"] == "Required investigation context exceeds 65536 bytes. Narrow the case for review."
    assert result["timeline"][-1]["kind"] == "investigation_failed"


def test_investigation_returns_accepted_and_deduplicates_inflight_posts(app_args, monkeypatch):
    from missingapi.agent.providers import SimulatedProvider

    create_app, root = app_args
    entered, release = Event(), Event()
    calls = []
    original = SimulatedProvider.turn

    def block(self, context, history, tools):
        calls.append(len(history))
        if not history:
            entered.set()
            assert release.wait(5)
        return original(self, context, history, tools)

    monkeypatch.setattr(SimulatedProvider, "turn", block)
    client = TestClient(create_app(root))
    url, _ = new_audit(client)
    try:
        first = start_investigation(client, url)
        assert first["run"]["status"] == "running"
        assert entered.wait(3)
        duplicate = start_investigation(client, url)
        assert duplicate["run"]["status"] == "running"
        assert duplicate["run"]["started_at"] == first["run"]["started_at"]
        assert calls == [0]
    finally:
        release.set()
    result = wait_for_run(client, url)
    assert result["run"]["status"] == "paused"
    assert calls.count(0) == 1


def test_restart_marks_running_run_paused_and_resumes_from_checkpoint(app_args, monkeypatch):
    from missingapi.agent.providers import SimulatedProvider

    create_app, root = app_args
    entered, release = Event(), Event()
    calls = []
    original = SimulatedProvider.turn

    def block_second_turn(self, context, history, tools):
        calls.append(len(history))
        if len(history) == 1 and not entered.is_set():
            entered.set()
            assert release.wait(5)
        return original(self, context, history, tools)

    monkeypatch.setattr(SimulatedProvider, "turn", block_second_turn)
    client = TestClient(create_app(root))
    url, _ = new_audit(client)
    try:
        start_investigation(client, url)
        assert entered.wait(3)
        restarted = TestClient(create_app(root))
        paused = restarted.get(url, headers=headers()).json()
        assert paused["run"]["status"] == "paused"
        assert [c["step"] for c in paused["checkpoints"]] == ["inspect_inventory"]
        result = investigate(restarted, url)
        assert result["run"]["status"] == "paused"
        assert result["clarifications"][0]["assumption_id"] == "AS-4"
        assert result["checkpoints"][0] == paused["checkpoints"][0]
        assert calls.count(0) == 1
    finally:
        release.set()

@pytest.mark.parametrize(("answer", "status", "final_state"), [
    ("Confirmed", "approved", "awaiting_release_approval"),
    ("Not confirmed", "rejected", "closed_no_repair"),
])
def test_partner_assumption_changes_repair_eligibility(app_args, answer, status, final_state):
    create_app, root = app_args
    client = TestClient(create_app(root))
    url, initial = new_audit(client)
    paused = investigate(client, url)
    assert paused["run"]["status"] == "paused"
    assert paused["proposal"]["status"] == "none"
    blocked = client.post(url + "/candidates", headers=headers(), json={"candidate_ids": [GOOD]})
    assert blocked.status_code == 409
    assert "AS-4" in blocked.json()["detail"]
    assert paused["checkpoints"][-1]["step"] == "ask_clarification"
    question = paused["clarifications"][-1]
    assert question["options"] == ["Confirmed", "Not confirmed"]
    assert question["assumption_id"] == "AS-4"
    assert question["addressed_to_role"] == "partner_steward"
    refreshed = post(client, url + "/clarifications/" + question["id"] + "/answer",
                     {"answer": answer}, "partner_steward")
    assumption = next(a for a in refreshed["contract"]["assumptions"] if a["id"] == "AS-4")
    assert assumption["status"] == status
    assert refreshed["contract"]["revision"] != initial["contract"]["revision"]
    final = investigate(client, url)
    assert final["state"] == final_state
    assert final["checkpoints"][:len(paused["checkpoints"])] == paused["checkpoints"]
    eligibility = next(e for e in final["repair"]["eligibility"] if e["candidate_id"] == GOOD)
    assert eligibility["eligible"] == (status == "approved")
    if status == "rejected":
        assert eligibility["rejection"] == "source_unavailable"
        assert eligibility["reason"] == "Partner did not confirm the status mapping (AS-4)"
    entries = {entry["kind"]: entry for entry in final["timeline"]}
    assert "tool_checkpoint" not in entries
    assert entries["tool:inspect_inventory"]["actor"] == "Investigator (Simulated, no model)"
    assert "4 lookups" in entries["tool:inspect_inventory"]["summary"]
    assert entries["tool:read_policy"]["summary"].startswith("POL-2: ")
    assert entries["tool:search_repairs"]["detail"]["output"]["headline"] == final["repair"]["headline"]


def test_gemini_404_probe_marks_listed_model_unavailable(app_args, monkeypatch):
    import httpx
    from missingapi.agent import providers

    create_app, root = app_args
    monkeypatch.setenv("GEMINI_API_KEY", "offline-test-key")
    monkeypatch.delenv("MISSINGAPI_MODEL", raising=False)
    requests = []

    def respond(request):
        requests.append(request.url.path)
        if request.method == "GET":
            return httpx.Response(200, json={"models": [{
                "name": "models/gemini-3.5-flash-lite", "supportedGenerationMethods": ["generateContent"],
            }]})
        return httpx.Response(404, json={"error": {"message": "unavailable"}})

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        monkeypatch.setattr(providers.httpx, "request", transport.request)
        client = TestClient(create_app(root))
        for _ in range(2):
            live = client.get("/api/health?mode=live").json()["routes"]["investigator"]
            assert live["model"] == "gemini-3.5-flash-lite"
            assert live["available"] is False
            assert "404" in live["detail"]
        url, _ = new_audit(client)
        audit = investigate(client, url, "live")
        assert audit["run"]["status"] == "failed"
        assert "HTTP 404" in audit["run"]["error"]
    assert requests == ["/v1beta/models", "/v1beta/models/gemini-3.5-flash-lite:generateContent"]

def test_replay_branches_to_script_when_reviewer_rejects_recorded_mapping(app_args):
    create_app, root = app_args
    client = TestClient(create_app(root, recordings=recorded_fixture(root)))
    url, _ = new_audit(client)
    paused = investigate(client, url, "replay")
    assert paused["mode"] == "replay"
    question = paused["clarifications"][0]
    post(client, url + "/clarifications/" + question["id"] + "/answer",
         {"answer": "Not confirmed"}, "partner_steward")
    result = investigate(client, url, "replay")
    assert result["mode"] == "simulated"
    assert result["state"] == "closed_no_repair"
    assert result["repair"]["verdict"] == "NO_PERMITTED_REPAIR"
    assert any(entry["kind"] == "replay_diverged" for entry in result["timeline"])

def test_live_recording_gets_a_service_repair_search_before_approval(app_args):
    create_app, root = app_args
    client = TestClient(create_app(root))
    url, _ = new_audit(client)
    confirm_mapping(client, url, "replay")
    audit = investigate(client, url, "replay")
    assert audit["state"] == "awaiting_release_approval"
    assert audit["proposal"]["candidate_ids"] == [GOOD]
    assert [item["candidates"] for item in audit["repair"]["minimal"]] == [[GOOD]]
    assert not any(entry["kind"] == "tool:search_repairs" for entry in audit["timeline"])
    service_steps = [entry for entry in audit["timeline"] if entry["kind"] == "service:search_repairs"]
    assert len(service_steps) == 1
    assert service_steps[0]["actor"] == "Audit service"
    assert service_steps[0]["detail"]["bundle_digest"] == audit["bundle_digest"]
