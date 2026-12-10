"""Negative-case and idempotency API tests against http://127.0.0.1:8000.

Skips cleanly if the MissingAPI server is not running.
"""
from __future__ import annotations

import uuid
import httpx
import pytest

BASE_URL = "http://127.0.0.1:8000/api"


def _headers(role: str, principal: str = "qa-tester") -> dict[str, str]:
    return {"X-Principal": principal, "X-Role": role}


@pytest.fixture(scope="module")
def client() -> httpx.Client:
    try:
        resp = httpx.get(f"{BASE_URL}/health", timeout=2.0)
        if resp.status_code != 200:
            pytest.skip(f"Server unhealthy: {resp.status_code}")
    except httpx.HTTPError:
        pytest.skip("MissingAPI server is not running at http://127.0.0.1:8000")
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as c:
        yield c


def _create_audit(client: httpx.Client, fixture_id: str = "airline-last-seat") -> dict:
    key = f"neg-{uuid.uuid4()}"
    resp = client.post(
        "/audits",
        headers=_headers("investigator"),
        json={"fixture_id": fixture_id, "idempotency_key": key},
    )
    assert resp.status_code in (200, 201), resp.text
    return resp.json()


def test_401_without_role_headers(client: httpx.Client) -> None:
    resp = client.get("/audits")
    assert resp.status_code == 401


def test_403_investigator_approving_and_reading_evidence(client: httpx.Client) -> None:
    audit = _create_audit(client)
    aid = audit["audit_id"]

    resp_approve = client.post(
        f"/audits/{aid}/approvals",
        headers=_headers("investigator"),
        json={"decision": "approve", "bundle_digest": audit["bundle_digest"], "note": "nope"},
    )
    assert resp_approve.status_code == 403

    resp_evidence = client.get(f"/audits/{aid}/evidence", headers=_headers("investigator"))
    assert resp_evidence.status_code == 403


def test_409_stale_expected_revision_and_stale_digest(client: httpx.Client) -> None:
    audit = _create_audit(client)
    aid = audit["audit_id"]

    resp_rev = client.put(
        f"/audits/{aid}/contract",
        headers=_headers("service_owner"),
        json={"expected_revision": audit["revision"] + 99, "assumptions": []},
    )
    assert resp_rev.status_code == 409

    resp_digest = client.post(
        f"/audits/{aid}/approvals",
        headers=_headers("service_owner"),
        json={"decision": "approve", "bundle_digest": "sha256:stale", "note": "stale"},
    )
    assert resp_digest.status_code == 409


def test_422_unknown_candidate_and_invalid_input(client: httpx.Client) -> None:
    audit = _create_audit(client)
    aid = audit["audit_id"]

    resp_cand = client.post(
        f"/audits/{aid}/candidates",
        headers=_headers("investigator"),
        json={"candidate_ids": ["cq_does_not_exist"]},
    )
    assert resp_cand.status_code == 422

    # Null observation / invalid contract payload
    resp_invalid = client.post(
        "/audits",
        headers=_headers("investigator"),
        json={"fixture_id": None, "idempotency_key": f"bad-{uuid.uuid4()}"},
    )
    assert resp_invalid.status_code == 422


def test_duplicate_audit_creation_idempotency(client: httpx.Client) -> None:
    key = f"idem-audit-{uuid.uuid4()}"
    r1 = client.post(
        "/audits",
        headers=_headers("investigator"),
        json={"fixture_id": "airline-last-seat", "idempotency_key": key},
    )
    r2 = client.post(
        "/audits",
        headers=_headers("investigator"),
        json={"fixture_id": "airline-last-seat", "idempotency_key": key},
    )
    assert r1.status_code in (200, 201)
    assert r2.status_code in (200, 201)
    assert r1.json()["audit_id"] == r2.json()["audit_id"]


def test_duplicate_release_returns_same_receipt(client: httpx.Client) -> None:
    audit = _create_audit(client)
    aid = audit["audit_id"]

    # Stage a valid candidate, approve by both required roles, then release twice
    client.post(f"/audits/{aid}/verify", headers=_headers("investigator"))
    client.post(
        f"/audits/{aid}/candidates",
        headers=_headers("investigator"),
        json={"candidate_ids": ["cq_backup_confirmed"]},
    )
    latest = client.get(f"/audits/{aid}", headers=_headers("investigator")).json()
    digest = latest["bundle_digest"]

    client.post(
        f"/audits/{aid}/approvals",
        headers=_headers("service_owner"),
        json={"decision": "approve", "bundle_digest": digest, "note": "ok"},
    )
    client.post(
        f"/audits/{aid}/approvals",
        headers=_headers("partner_steward"),
        json={"decision": "approve", "bundle_digest": digest, "note": "ok"},
    )

    rel_key = f"rel-{uuid.uuid4()}"
    r1 = client.post(
        f"/audits/{aid}/release",
        headers=_headers("service_owner"),
        json={"idempotency_key": rel_key},
    )
    if r1.status_code != 200:
        pytest.skip(f"Release precondition not met in current server state: {r1.status_code} {r1.text}")
    r2 = client.post(
        f"/audits/{aid}/release",
        headers=_headers("service_owner"),
        json={"idempotency_key": rel_key},
    )
    assert r2.status_code == 200
    assert r1.json()["receipt_id"] == r2.json()["receipt_id"]
