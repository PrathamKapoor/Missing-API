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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missingapi.contract import digest  # noqa: E402
from missingapi.fixtures import load_path  # noqa: E402

BASE_URL = "http://127.0.0.1:8000/api"
FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "independent"


def _server_up() -> bool:
    try:
        r = httpx.get(f"{BASE_URL}/health", timeout=1.5)
        return r.status_code == 200
    except httpx.HTTPError:
        return False


class ModelMismatch(Exception):
    """The server holds a different model under this fixture id than the file being evaluated."""


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [k for k, _ in pairs]
    repeated = sorted({k for k in keys if keys.count(k) > 1})
    if repeated:
        raise ValueError("label file repeats these keys: " + ", ".join(repeated))
    return dict(pairs)


def _run_via_api(fixture_id: str, path: Path) -> tuple[str, str]:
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
        local = digest(load_path(path))
        if v.json()["model_digest"] != local:
            raise ModelMismatch(f"{fixture_id}: the server's model {v.json()['model_digest'][:19]} is not {path.name} ({local[:19]})")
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
    try:
        raw: dict[str, Any] = json.loads(Path(args.labels).read_text(encoding="utf-8"), object_pairs_hook=_no_duplicate_keys)
    except ValueError as exc:
        print(f"Refusing to evaluate: {exc}", file=sys.stderr)
        return 2
    # A key is a comment ("_note") only when it starts with "_" and holds plain text; anything else is a label.
    labels = {k: v for k, v in raw.items() if not (k.startswith("_") and not isinstance(v, dict))}
    paths = sorted(fixture_dir.glob("*.json"))
    ids: dict[str, list[Path]] = {}
    for path in paths:
        ids.setdefault(json.loads(path.read_text(encoding="utf-8"))["fixture_id"], []).append(path)
    duplicates = sorted(fid for fid, found in ids.items() if len(found) > 1)
    missing = sorted(labels.keys() - ids.keys())  # labelled, but no fixture to run
    extra = sorted(ids.keys() - labels.keys())  # a fixture nobody labelled
    problems = []
    if not paths:
        problems.append(f"no fixture files in {fixture_dir}")
    if not labels:
        problems.append(f"no labels in {args.labels}")
    if duplicates:
        problems.append("fixture ids used by more than one file: " + ", ".join(duplicates))
    if missing:
        problems.append("labels without a fixture: " + ", ".join(missing))
    if extra:
        problems.append("fixtures without a label: " + ", ".join(extra))
    if problems:
        print(f"Refusing to evaluate {len(paths)} fixture file(s) against {len(labels)} label(s):", file=sys.stderr)
        for problem in problems:
            print("  " + problem, file=sys.stderr)
        return 2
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

    evaluated = 0
    for fid, (path,) in sorted(ids.items()):
        exp = labels[fid]
        exp_v = exp["verify_verdict"]
        exp_r = exp["repair_verdict"]

        try:
            act_v, act_r = _run_via_api(fid, path) if use_api else _run_via_replay(path)
        except ModelMismatch as exc:
            print(f"Refusing to evaluate: {exc}", file=sys.stderr)
            return 2

        if act_v == "UNKNOWN" or act_r == "UNKNOWN":
            unknown_count += 1
        if exp_v != "SUFFICIENT" and act_v == "SUFFICIENT":
            false_sufficiency += 1
        if exp_v == "SUFFICIENT" and act_v != "SUFFICIENT":
            false_insufficiency += 1

        evaluated += 1
        ok = (act_v == exp_v) and (act_r == exp_r)
        if not ok:
            mismatches += 1
        print(f"{fid:<36} {exp_v:<16} {act_v:<16} {exp_r:<20} {act_r:<20} {'OK' if ok else 'FAIL'}")

    print()
    print(f"Evaluated {evaluated} of {len(labels)} labelled fixtures.")
    print(f"Summary: mismatches={mismatches}/{evaluated}, UNKNOWN={unknown_count}, false_sufficiency={false_sufficiency}, false_insufficiency={false_insufficiency}")
    return 1 if mismatches or evaluated != len(labels) else 0


if __name__ == "__main__":
    raise SystemExit(main())
