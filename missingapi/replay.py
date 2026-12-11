"""Replay a decision or compare the substantive results of a saved bundle."""
import argparse
import sys
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from .contract import Finding, FrozenModel, RepairReport, agent_scope, canonical_json
from .fixtures import load_path
from .verifier import search_repairs, verify


class Bundle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: FrozenModel
    scope: list[str] | None
    unavailable: list[str]
    finding: Finding
    repair: RepairReport | None


def finding_fields(f):
    return dict(verdict=f.verdict, model_digest=f.model_digest, policy=f.policy,
                scope=sorted(f.scope), unavailable=sorted(f.unavailable), reviewer_only=sorted(f.reviewer_only),
                classes=sorted((canonical_json(c.observation), sorted(c.world_ids),
                                sorted(c.common_actions)) for c in f.classes),
                witnesses=sorted(sorted(w.world_ids) for w in f.witnesses),
                infeasible=sorted(w.world_id for w in f.infeasible))


def repair_fields(r):
    return dict(verdict=r.verdict, model_digest=r.model_digest, min_cost=r.min_cost, base_scope=sorted(r.base_scope),
                optimality=r.optimality, minimal=sorted(sorted(s.candidates) for s in r.minimal))


def check(bundle):
    pairs = [("finding", finding_fields(bundle.finding), finding_fields(
        verify(bundle.model, bundle.scope, bundle.unavailable)))]
    if bundle.repair is not None:
        actual = search_repairs(bundle.model, bundle.scope, bundle.unavailable, bundle.repair.search.budget)
        pairs.append(("repair", repair_fields(bundle.repair), repair_fields(actual)))
    ok = True
    print("Artifact  Result   Fields")
    for name, saved, actual in pairs:
        changed = [k for k in saved if saved[k] != actual[k]]
        print(name, "mismatch" if changed else "match", ", ".join(changed), sep="    ")
        ok &= not changed
    return int(not ok)


def main(argv=None):
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("verify", "repairs", "check", "bundle"):
        sub = commands.add_parser(name)
        sub.add_argument("path", type=Path)
        if name in ("verify", "repairs"):
            sub.add_argument("--json", action="store_true")
        if name == "bundle":
            sub.add_argument("--out", type=Path, required=True,
                             help="where to write the bundle: the fixture's finding and cheapest repairs, frozen")
        if name == "verify":
            sub.add_argument("--scope")
            sub.add_argument("--unavailable", default="")
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            return check(Bundle.model_validate_json(args.path.read_bytes()))
        model = load_path(args.path)
        if args.command == "bundle":
            scope = agent_scope(model)
            bundle = Bundle(model=model, scope=scope, unavailable=[], finding=verify(model, scope),
                            repair=search_repairs(model, scope))
            args.out.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")
            print(f"Wrote {args.out}: {bundle.finding.verdict}, {bundle.repair.verdict}")
            return 0
        if args.command == "verify":
            scope = None if args.scope is None else list(filter(None, args.scope.split(",")))
            result = verify(model, scope, filter(None, args.unavailable.split(",")))
        else:
            result = search_repairs(model)
        if args.json:
            print(result.model_dump_json(indent=2))
        else:
            print(result.verdict, result.headline)
            if isinstance(result, Finding) and result.reviewer_only:
                print("Reviewer what-if: the investigator role cannot call " + ", ".join(result.reviewer_only)
                      + ". This is not what the agent can see.")
            if isinstance(result, RepairReport):
                for s in result.minimal:
                    print(", ".join(s.candidates), s.cost, result.optimality)
        return 0
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
