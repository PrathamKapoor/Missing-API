from fastapi.testclient import TestClient

from missingapi.api import create_app


def test_refund_recommendations_require_a_usable_ledger(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        path = "/api/judge/refund"

        hidden = client.get(path).json()
        assert hidden["computed"] and hidden["synthetic"]
        assert hidden["verdict"] == "INFORMATION_GAP"
        assert hidden["recommendations"] == []

        current = client.get(path, params={"evidence": "current"}).json()
        assert current["verdict"] == "SUFFICIENT"
        assert current["cross_check"]["agrees"] is True
        assert {row["settlement"]: row["action"] for row in current["recommendations"]} == {
            "settled": "mark_settled",
            "not_settled": "retry_refund",
        }

        timed_out = client.get(path, params={"evidence": "timeout"}).json()
        assert timed_out["verdict"] == "UNKNOWN"
        assert timed_out["recommendations"] == []
        assert timed_out["fallback"] == "Escalate to payments ops."

        assert client.get(path, params={"evidence": "invented"}).status_code == 422
        assert client.get(path, params={"evidence": "current"}).json() == current


def test_refund_investigation_rechecks_after_source_recovery(tmp_path):
    def headers(role):
        return {"X-Principal": "refund-test", "X-Role": role}

    with TestClient(create_app(tmp_path, inline_worker=True)) as client:
        created = client.post("/api/audits", headers=headers("investigator"), json={
            "fixture_id": "refund-reconciliation", "idempotency_key": "refund-recovery",
        })
        assert created.status_code == 200
        url = "/api/audits/" + created.json()["audit_id"]

        def drill(mode):
            fault = client.post(url + "/faults", headers=headers("qa"), json={
                "source_id": "ledger_settlement_status", "mode": mode,
            })
            assert fault.status_code == 200
            run = client.post(url + "/investigate", headers=headers("investigator"), json={"mode": "simulated"})
            assert run.status_code == 202
            audit = client.get(url, headers=headers("service_owner")).json()
            report = client.get(url + "/report", headers=headers("service_owner")).json()
            assert audit["mode"] == "simulated"
            return audit, report

        paused, report = drill("timeout")
        assert paused["run"]["status"] == "paused"
        assert paused["finding"]["verdict"] == "UNKNOWN"
        assert report["decision"] == "Hold the decision until the missing evidence is restored. Escalate to payments ops."
        assert "Recover the unavailable source" in report["next_owner_action"]

        finished, report = drill("recover")
        assert finished["run"]["status"] == "finished"
        assert finished["finding"]["verdict"] == "SUFFICIENT"
        assert finished["run"]["started_at"] == paused["run"]["started_at"]
        assert report["verdict"] == "Existing lookups are sufficient"
