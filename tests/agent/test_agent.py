from copy import deepcopy
import json

from fastapi.testclient import TestClient
import pytest

from missingapi import fixtures
from test_audit import GOOD, headers, new_audit, post


@pytest.fixture
def app_args(tmp_path, monkeypatch):
    from missingapi.api import create_app

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return create_app, tmp_path


def test_replay_prompts_exclude_restricted_evidence(app_args, monkeypatch):
    from missingapi.agent.providers import ReplayProvider

    create_app, root = app_args
    seen = []
    original = ReplayProvider.turn

    def capture(self, context, history, tools):
        seen.append(json.dumps([context, deepcopy(history), tools]))
        return original(self, context, history, tools)

    monkeypatch.setattr(ReplayProvider, "turn", capture)
    client = TestClient(create_app(root))
    url, _ = new_audit(client)
    result = post(client, url + "/investigate", {"mode": "replay"})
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
        return model

    monkeypatch.setattr(fixtures, "load", disputed)
    calls = []
    original_turn = SimulatedProvider.turn

    def capture(self, context, history, tools):
        calls.append(len(history))
        return original_turn(self, context, history, tools)

    monkeypatch.setattr(SimulatedProvider, "turn", capture)
    url, _ = new_audit(TestClient(create_app(root)))
    paused = post(TestClient(create_app(root)), url + "/investigate", {"mode": "simulated"})
    assert paused["finding"]["verdict"] == "UNKNOWN"
    assert paused["next_action"]["role"] == "partner_steward"
    clarification = paused["clarifications"][0]
    checkpoint_count = len(paused["checkpoints"])
    restarted = TestClient(create_app(root))
    assert post(restarted, url + "/investigate", {"mode": "simulated"})["checkpoints"] == paused["checkpoints"]
    assert len(calls) == checkpoint_count
    answer_url = url + "/clarifications/" + clarification["id"] + "/answer"
    assert restarted.post(answer_url, json={"answer": "Confirmed"}, headers=headers()).status_code == 403
    answered = post(restarted, answer_url, {"answer": answer}, "partner_steward")
    assert answered["next_action"]["role"] == "investigator"
    result = post(restarted, url + "/investigate", {"mode": "simulated"})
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
    client = TestClient(create_app(root))
    url, _ = new_audit(client)
    post(client, url + "/faults", {"source_id": GOOD, "mode": "timeout"}, "qa")
    partial = post(client, url + "/investigate", {"mode": "replay"})
    assert partial["rehearsal"]["after_verdict"] == "UNKNOWN"
    assert any(row["call"]["attempts"] == 3 and row["predicate_output"] == "unknown"
               for row in partial["rehearsal"]["trace"] if row["call"])
    assert partial["checkpoints"][-1]["status"] == "retry"
    client = TestClient(create_app(root))
    unchanged = post(client, url + "/investigate", {"mode": "replay"})
    assert unchanged["checkpoints"] == partial["checkpoints"]
    recovered = post(client, url + "/faults", {"source_id": GOOD, "mode": "recover"}, "qa")
    assert recovered["rehearsal"]["after_verdict"] == "UNKNOWN"
    done = post(client, url + "/investigate", {"mode": "replay"})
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
        prompts.append(json.loads(request.content))
        if len(prompts) == 1:
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{
                "functionCall": {"id": "call-a", "name": "inspect_inventory", "args": {}},
                "thoughtSignature": "test-signature",
            }]}}]})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "Done."}]}}]})

    transport = httpx.Client(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(providers.httpx, "request", transport.request)
    client = TestClient(create_app(root, record_live=True, recordings=root / "recordings"))
    assert client.get("/api/health?mode=live").json()["routes"]["investigator"]["available"]
    url, _ = new_audit(client)
    result = post(client, url + "/investigate", {"mode": "live"})
    assert result["checkpoints"][0]["step"] == "inspect_inventory"
    assert len(prompts) == 2
    assert prompts[1]["contents"][-2]["parts"][0]["thoughtSignature"] == "test-signature"
    assert prompts[1]["contents"][-1]["parts"][0]["functionResponse"]["id"] == "call-a"
    recorded = json.loads((root / "recordings" / "airline-last-seat.json").read_text())
    assert recorded["turns"][0]["name"] == "inspect_inventory"
    assert "offline-test-key" not in json.dumps(prompts)
