"""The repair card's "before -> after" transition must match what the verifier actually says.

web/src/repairOutcome.ts reads only SubsetResult.sufficient / cross_check_agrees, the report's model digest and the
current availability. These cases pin the service semantics that reading depends on.
"""
from fastapi.testclient import TestClient
import pytest

from missingapi.contract import FrozenModel
from missingapi.verifier import verify

from test_audit import GOOD, LOOKUP, confirm_mapping, headers, new_audit, post


@pytest.fixture
def client(tmp_path, monkeypatch):
    from missingapi.api import create_app

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return TestClient(create_app(tmp_path))


def frozen_model(client, url):
    response = client.get(url + "/bundle", headers=headers("service_owner"))
    assert response.status_code == 200, response.text
    return FrozenModel.model_validate(response.json()["model"])


def test_sufficient_minimal_repair_verifies_as_sufficient_for_the_same_digest(client):
    url, _ = new_audit(client)
    confirm_mapping(client, url)
    repair = post(client, url + "/repairs")
    view = client.get(url, headers=headers()).json()
    assert repair["model_digest"] == view["finding"]["model_digest"]
    assert repair["base_verdict"] == "INFORMATION_GAP"
    assert repair["minimal"], "the airline case has a permitted repair"
    model = frozen_model(client, url)
    for subset in repair["minimal"]:
        assert subset["sufficient"] is True
        assert subset["cross_check_agrees"] is not False
        after = verify(model, scope=[*repair["base_scope"], *subset["candidates"]])
        assert after.verdict == "SUFFICIENT"


def test_cheapest_is_only_claimed_after_a_complete_search(client):
    url, _ = new_audit(client)
    confirm_mapping(client, url)
    repair = post(client, url + "/repairs")
    if repair["optimality"] == "verified":
        assert repair["search"]["complete"] is True
    costs = {s["cost"] for s in repair["minimal"]}
    assert len(costs) == 1, "every subset reported as minimal shares the lowest cost"


def test_a_timed_out_source_never_yields_a_sufficient_repair_that_needs_it(client):
    url, _ = new_audit(client)
    confirm_mapping(client, url)
    post(client, url + "/faults", {"source_id": GOOD, "mode": "timeout"}, "qa")
    repair = post(client, url + "/repairs")
    view = client.get(url, headers=headers()).json()
    assert GOOD in view["unavailable"]
    for subset in repair["minimal"] + repair["sufficient_found"]:
        assert GOOD not in subset["candidates"]
    assert repair["verdict"] in {"UNKNOWN", "NO_PERMITTED_REPAIR"}


def test_lagging_interline_lookup_does_not_withdraw_the_proposal(client):
    response = client.post("/api/audits", headers=headers(), json={
        "fixture_id": "airline-interline-lag", "idempotency_key": "lag",
    })
    assert response.status_code in {200, 201}, response.text
    view = response.json()
    url = "/api/audits/" + view["audit_id"]
    post(client, url + "/verify")
    current = client.get(url, headers=headers()).json()
    updated = post(client, url + "/inventory",
                   {"expected_revision": current["revision"], "observation_id": LOOKUP, "in_inventory": True}, "service_owner")
    assert updated["proposal"]["status"] != "withdrawn"
    assert updated["finding"]["verdict"] != "SUFFICIENT"
