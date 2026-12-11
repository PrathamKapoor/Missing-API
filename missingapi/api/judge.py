"""The judge walkthrough: one read-only endpoint that runs the real verifier on the synthetic last-seat case.

Three lookup states, each computed on the request, never cached or precomputed:
  none     the agent's current tools only
  current  plus the existing interline lookup, assuming it is current (AS-5 approved, within its freshness)
  stale    plus the same lookup when it lags the partner (the interline-lag fixture, where AS-5 is rejected)

The case is synthetic, so the reviewer facts that tell the situations apart are shown in full.
"""
from __future__ import annotations

from typing import Literal

from .. import fixtures
from ..contract import agent_scope
from ..verifier import search_repairs, verify

LOOKUP = "nv_interline_lookup"
PASSENGERS = ("ines", "tomas")
FIXTURE = {"none": "airline-last-seat", "current": "airline-last-seat", "stale": "airline-interline-lag"}
LookupState = Literal["none", "current", "stale"]


def check(state: LookupState) -> dict:
    model = fixtures.load(FIXTURE[state])
    base = agent_scope(model)
    scope = base if state == "none" else [*base, LOOKUP]
    finding = verify(model, scope)
    repair = search_repairs(model, scope)

    actions = {a.id: a.label for a in model.contract.actions}
    names = {p: actions[f"seat_{p}"].rsplit(" to ", 1)[-1] for p in PASSENGERS}
    specs = {o.id: o for o in model.observations}
    candidates = {c.id: c for c in model.candidates}
    lookup = specs[LOOKUP]
    as5 = next(a for a in model.contract.assumptions if a.id == "AS-5")
    class_of = {w: c for c in finding.classes for w in c.world_ids}

    def situation(world):
        cls = class_of.get(world.id)
        chosen = finding.policy.get(cls.class_id) if finding.policy and cls else None
        return {
            "id": world.id, "label": world.label,
            "partner_status": {p: world.truth[f"backup_{p}"] for p in PASSENGERS},
            "lag_seconds": world.truth.get("gds_lag_seconds"),
            "agent_sees": {q: world.obs[q] for q in scope},
            "correct_actions": sorted(world.valid_actions),
            "class_id": cls.class_id if cls else None,
            "class_status": cls.status if cls else None,
            "class_size": len(cls.world_ids) if cls else 0,
            "policy_action": chosen,
        }

    witness = finding.witnesses[0].world_ids if finding.witnesses else []
    return {
        "state": state,
        "computed": True,  # produced by verify() and search_repairs() on this request
        "fixture": f"{model.fixture_id}@{model.revision}",
        "synthetic": model.synthetic,
        "question": model.contract.question,
        "passengers": [{"id": p, "name": names[p], "action": f"seat_{p}"} for p in PASSENGERS],
        "actions": actions,
        "lookups": [{"id": q, "label": specs[q].label, "freshness_seconds": specs[q].freshness_seconds,
                     "new": q == LOOKUP} for q in scope],
        "interline_lookup": {"id": LOOKUP, "label": lookup.label, "freshness_seconds": lookup.freshness_seconds,
                             "in_scope": LOOKUP in scope, "note": lookup.note},
        "freshness_assumption": {"id": as5.id, "text": as5.text, "status": as5.status},
        "verdict": finding.verdict, "headline": finding.headline,
        "worlds_considered": finding.worlds_considered,
        "elapsed_ms": round(finding.elapsed_ms, 1),
        "cross_check": finding.cross_check.model_dump(mode="json"),
        "witness": witness,
        "situations": [situation(w) for w in model.worlds],
        "repair": {
            "verdict": repair.verdict, "headline": repair.headline, "base_verdict": repair.base_verdict,
            "minimal": [[{"id": q, "label": candidates[q].label, "provider": candidates[q].provider}
                         for q in s.candidates] for s in repair.minimal],
            "optimality": repair.optimality,
        },
    }
