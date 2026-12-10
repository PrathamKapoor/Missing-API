"""Evaluate all fixtures/independent/*.json against a private labels.json.

Uses the live API at http://127.0.0.1:8000 if available, otherwise falls back to
`python -m missingapi.replay verify/repairs <file> --json`.
Labels are read locally and never sent to the server.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import httpx

BASE_URL = "http://127.0.0.1:8000/api"
FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "independent"


def _server_up() -> bool:
    try:
        r = httpx.get(f"{BASE_URL}/health", timeout=1.5)
        return r.status_code == 200
    except httpx.HTTPError:
        return False


def _run_via_api(fixture_id: str) -> tuple[str, str]:
    headers = {"X-Principal": "qa-eval", "X-Role": "qa"}
    with httpx.Client(base_url=BASE_URL, timeout=15.0) as c:
        r = c.post(
            "/audits",
            headers=headers,
            json={"fixture_id": fixture_id, "idempotency_key": f"eval-{uuid.uuid4()}"},
        )
        r.raise_for_status()
        aid = r.json()["audit_id"]
        v = c.post(f"/audits/{aid}/verify", headers=headers)
        v.raise_for_status()
        rep = c.post(f"/audits/{aid}/repairs", headers=headers)
        rep.raise_for_status()
        return v.json()["verdict"], rep.json()["verdict"]


def _run_via_replay(path: Path) -> tuple[str, str]:
    v_out = subprocess.check_output(
        [sys.executable, "-m", "missingapi.replay", "verify", str(path), "--json"],
        text=True,
    )
    r_out = subprocess.check_output(
        [sys.executable, "-m", "missingapi.replay", "repairs", str(path), "--json"],
        text=True,
    )
    return json.loads(v_out)["verdict"], json.loads(r_out)["verdict"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate fixtures against labels.")
    parser.add_argument("--labels", required=True, help="Path to labels.json")
    parser.add_argument(
        "--fixtures",
        default=str(FIXTURE_DIR),
        help="Directory of fixture JSON files (default: fixtures/independent)",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Force the replay path even when the server is up",
    )
    args = parser.parse_args()

    fixture_dir = Path(args.fixtures)
    labels: dict[str, Any] = json.loads(Path(args.labels).read_text(encoding="utf-8"))
    use_api = False if args.offline else _server_up()
    mode = "API" if use_api else "replay"
    print(f"Evaluating fixtures in {fixture_dir} via {mode}...")

    unknown_count = 0
    false_sufficiency = 0
    false_insufficiency = 0
    mismatches = 0

    header = f"{'FIXTURE':<36} {'EXP_VERIFY':<16} {'ACT_VERIFY':<16} {'EXP_REPAIR':<20} {'ACT_REPAIR':<20} {'MATCH'}"
    print(header)
    print("-" * len(header))

    for path in sorted(fixture_dir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        fid = data["fixture_id"]
        exp = labels[fid]
        exp_v = exp["verify_verdict"]
        exp_r = exp["repair_verdict"]

        act_v, act_r = _run_via_api(fid) if use_api else _run_via_replay(path)

        if act_v == "UNKNOWN" or act_r == "UNKNOWN":
            unknown_count += 1
        if exp_v != "SUFFICIENT" and act_v == "SUFFICIENT":
            false_sufficiency += 1
        if exp_v == "SUFFICIENT" and act_v != "SUFFICIENT":
            false_insufficiency += 1

        ok = (act_v == exp_v) and (act_r == exp_r)
        if not ok:
            mismatches += 1
        print(f"{fid:<36} {exp_v:<16} {act_v:<16} {exp_r:<20} {act_r:<20} {'OK' if ok else 'FAIL'}")

    print()
    print(f"Summary: mismatches={mismatches}, UNKNOWN={unknown_count}, false_sufficiency={false_sufficiency}, false_insufficiency={false_insufficiency}")
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())
