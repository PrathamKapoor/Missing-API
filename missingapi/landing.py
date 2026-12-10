"""Project the last-seat fixtures into the small, read-only sample the landing page shows.

The landing page never calls the audit service, so it cannot touch an active audit. It reads
web/src/landing/lastSeatCase.json, which this module writes:

    python -m missingapi.landing --write

tests/test_landing_projection.py fails when the file drifts from the fixtures or the verifier.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .fixtures import load
from .verifier import search_repairs, verify

OUTPUT = Path(__file__).resolve().parents[1] / "web" / "src" / "landing" / "lastSeatCase.json"
LOOKUP = "nv_interline_lookup"
PASSENGERS = ("ines", "tomas")


def _scope(model):
    return [o.id for o in model.observations if o.in_inventory]


def project() -> dict:
    model = load("airline-last-seat")
    lag = load("airline-interline-lag")
    scope = _scope(model)
    worlds = {w.id: w for w in model.worlds}
    actions = {a.id: a.label for a in model.contract.actions}
    names = {p: a.label.rsplit(" to ", 1)[-1] for p in PASSENGERS for aid, a in
             ((a.id, a) for a in model.contract.actions) if aid == f"seat_{p}"}

    visible = []
    for obs in model.observations:
        if obs.id not in scope:
            continue
        values = {json.dumps(worlds[f"w-{p}-backup"].obs[obs.id], sort_keys=True) for p in PASSENGERS}
        if len(values) != 1:
            raise ValueError(f"{obs.id} differs between the two backup situations")
        visible.append({"id": obs.id, "label": obs.label, "value": worlds["w-ines-backup"].obs[obs.id]})

    situations = []
    for p in PASSENGERS:
        w = worlds[f"w-{p}-backup"]
        (action,) = w.valid_actions
        situations.append({
            "id": w.id, "backup_holder": p, "label": w.label,
            "backup": {q: w.truth[f"backup_{q}"] for q in PASSENGERS},
            "correct_action": action, "correct_action_label": actions[action],
            "interline_lookup": w.obs[LOOKUP],
        })

    base = verify(model, scope)
    with_lookup = verify(model, scope + [LOOKUP])
    lagging = verify(lag, _scope(lag) + [LOOKUP])
    lag_world = next(w for w in lag.worlds if w.id not in worlds)
    repair = search_repairs(model, scope)
    lookup = next(o for o in model.observations if o.id == LOOKUP)
    as5 = next(a for a in model.contract.assumptions if a.id == "AS-5")
    return {
        "source": {"fixture": f"{model.fixture_id}@{model.revision}", "lag_fixture": f"{lag.fixture_id}@{lag.revision}",
                   "synthetic": model.synthetic,
                   "regenerate": "python -m missingapi.landing --write"},
        "question": model.contract.question,
        "passengers": [{"id": p, "name": names[p]} for p in PASSENGERS],
        "visible": visible,
        "situations": situations,
        "verdicts": {
            "agent_tools": base.verdict, "agent_tools_headline": base.headline,
            "with_interline_lookup": with_lookup.verdict,
            "with_lagging_lookup": lagging.verdict, "with_lagging_lookup_headline": lagging.headline,
        },
        "repair": {"verdict": repair.verdict, "optimality": repair.optimality, "min_cost": repair.min_cost,
                   "minimal": [s.candidates for s in repair.minimal]},
        "interline_lookup": {"id": LOOKUP, "label": lookup.label, "freshness_seconds": lookup.freshness_seconds},
        "lag_example": {"id": lag_world.id, "label": lag_world.label,
                        "lookup_shows": lag_world.obs[LOOKUP],
                        "backup": {q: lag_world.truth[f"backup_{q}"] for q in PASSENGERS}},
        "as5": {"id": as5.id, "text": as5.text, "owner_role": as5.owner_role},
    }


def render() -> str:
    return json.dumps(project(), indent=2, ensure_ascii=False) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help=f"write {OUTPUT.relative_to(OUTPUT.parents[3])}")
    args = parser.parse_args()
    if args.write:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(render(), encoding="utf-8", newline="\n")
    else:
        print(render(), end="")


if __name__ == "__main__":
    main()
