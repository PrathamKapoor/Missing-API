"""Compare a direct reviewer and the checker on fixed synthetic decision tables."""
import argparse
import csv
import json
import os
from pathlib import Path
from time import monotonic

from .agent.providers import DEFAULT_MODEL, GeminiProvider, ProviderError
from .contract import agent_scope, digest
from .fixtures import load
from .import_case import compile_case
from .verifier import verify

GAP, SAFE, HOLD = "INFORMATION_GAP", "SUFFICIENT", "UNKNOWN"
PROMPT = (
    "Review this synthetic decision table. If a required source is unavailable, answer UNKNOWN. "
    "Otherwise group rows with identical observations. If every group has at least one action valid "
    "for all its rows, answer SUFFICIENT. Otherwise answer INFORMATION_GAP. Return only the label.\n"
)


def cases():
    root = Path(__file__).resolve().parents[1] / "examples/release"
    with (root / "situations.csv").open(newline="", encoding="utf-8") as source:
        release = compile_case(json.loads((root / "policy.json").read_text()), csv.DictReader(source))
    for model, key in [(load("airline-last-seat"), "nv_interline_lookup"),
                       (load("refund-reconciliation"), "ledger_settlement_status"),
                       (release, "same_build")]:
        base = [item for item in agent_scope(model) if item != key]
        # A reviewed inventory change, never a new permission.
        spec = next(o for o in model.observations if o.id == key)
        if not model.synthetic or "investigator" not in spec.allowed_roles:
            raise ValueError("Expected a permitted synthetic lookup")
        for state, scope, unavailable, expected in [
            ("absent", base, [], GAP), ("current", base + [key], [], SAFE),
            ("outage", base + [key], [key], HOLD)
        ]:
            yield model, state, scope, unavailable, expected


def table(model, scope, unavailable):
    return {"unavailable": unavailable, "rows": [
        {"observations": {k: w.obs[k] for k in scope if k not in unavailable},
         "valid_actions": w.valid_actions} for w in model.worlds]}


def direct(provider, data):
    answer = provider.generate({"contents": [{"parts": [{"text": PROMPT + json.dumps(data)}]}],
                                "generationConfig": {"temperature": 0}})
    parts = answer["candidates"][0]["content"]["parts"]
    label = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    return label if label in {SAFE, GAP, HOLD} else "INVALID"


def evaluate(provider=None):
    rows = []
    for model, state, scope, unavailable, expected in cases():
        data = table(model, scope, unavailable)
        row = dict(case=model.fixture_id, state=state, expected=expected, input_digest=digest(data))
        start = monotonic()
        row["checker"] = verify(model, scope, unavailable).verdict
        row["checker_ms"] = round((monotonic() - start) * 1000, 2)
        if provider:
            start = monotonic()
            try:
                row["direct"] = direct(provider, data)
            except (ProviderError, KeyError, IndexError, TypeError, AttributeError) as exc:
                row["direct"] = "ERROR"
                row["error_type"] = type(exc).__name__
            row["direct_ms"] = round((monotonic() - start) * 1000, 2)
        rows.append(row)
    if len(rows) != 9:
        raise ValueError("Incomplete comparison")
    scores = {lane: {
        "total": len(rows), "matched": sum(r[lane] == r["expected"] for r in rows),
        "false_sufficient": sum(r[lane] == SAFE and r["expected"] != SAFE for r in rows),
        "correct_holds": sum(r[lane] == r["expected"] == HOLD for r in rows),
        "errors": sum(r[lane] in ("ERROR", "INVALID") for r in rows),
    } for lane in (["checker", "direct"] if provider else ["checker"])}
    return {"synthetic": True, "model": provider.model if provider else None, "scores": scores, "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="send nine synthetic tables to Gemini")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output path")
    provider = None
    if args.live:
        if not os.getenv("GEMINI_API_KEY"):
            parser.error("Live trial needs GEMINI_API_KEY")
        provider = GeminiProvider(os.environ["GEMINI_API_KEY"], os.getenv("MISSINGAPI_MODEL") or DEFAULT_MODEL)
    result = evaluate(provider)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
    print(json.dumps(result["scores"], indent=2))
    return int(any(s["errors"] for s in result["scores"].values()) or result["scores"]["checker"]["matched"] != 9)


if __name__ == "__main__":
    raise SystemExit(main())
