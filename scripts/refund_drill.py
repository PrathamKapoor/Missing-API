"""Run the synthetic refund failure drill against a running local Missing API server."""

import argparse
import json
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import httpx


def call(client, method, path, role="investigator", **kwargs):
    response = client.request(method, path, headers={
        "X-Principal": "refund-drill",
        "X-Role": role,
    }, **kwargs)
    response.raise_for_status()
    return response.json()


def wait_for_run(client, path):
    deadline = monotonic() + 90
    while monotonic() < deadline:
        audit = call(client, "GET", path, "service_owner")
        if audit["run"]["status"] != "running":
            return audit
        sleep(0.25)
    raise TimeoutError("The refund investigation did not pause or finish within 90 seconds.")


def run(client, mode):
    audit = call(client, "POST", "/api/audits", json={
        "fixture_id": "refund-reconciliation",
        "idempotency_key": "refund-drill-" + uuid4().hex,
    })
    path = "/api/audits/" + audit["audit_id"]
    phases = []
    for fault, expected in (("timeout", "UNKNOWN"), ("recover", "SUFFICIENT")):
        call(client, "POST", path + "/faults", "qa", json={
            "source_id": "ledger_settlement_status", "mode": fault,
        })
        started = monotonic()
        call(client, "POST", path + "/investigate", json={"mode": mode})
        audit = wait_for_run(client, path)
        finding = audit.get("finding") or {}
        report = call(client, "GET", path + "/report", "service_owner")
        phases.append({
            "fault": fault,
            "mode": audit["mode"],
            "run": audit["run"],
            "verdict": finding.get("verdict"),
            "expected": expected,
            "seconds": round(monotonic() - started, 3),
            "tool_calls": [event for event in audit["timeline"] if event["kind"].startswith("tool:")],
            "context_sizes": [e for e in audit["timeline"] if e["kind"] == "provider:context"],
            "report": report,
        })
        if audit["mode"] != mode or finding.get("verdict") != expected or audit["run"]["status"] == "failed":
            break
    resumed = (len(phases) == 2
               and phases[0]["run"]["status"] == "paused"
               and phases[1]["run"]["status"] == "finished"
               and phases[0]["run"]["started_at"] == phases[1]["run"]["started_at"])
    return {"fixture": "refund-reconciliation", "synthetic": True, "requested_mode": mode,
            "passed": resumed and all(p["mode"] == mode and p["verdict"] == p["expected"] for p in phases),
            "phases": phases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--mode", choices=("simulated", "live"), default="simulated")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with httpx.Client(base_url=f"http://127.0.0.1:{args.port}", timeout=95, trust_env=False) as client:
        evidence = run(client, args.mode)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(evidence, output, indent=2, ensure_ascii=False)
        output.write("\n")
    for phase in evidence["phases"]:
        print(phase["fault"], phase["mode"], phase["verdict"], phase["run"]["status"], phase["seconds"])
    print(args.output)
    return 0 if evidence["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
