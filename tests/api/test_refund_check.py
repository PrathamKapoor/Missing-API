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
