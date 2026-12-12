"""Run the verifier on the synthetic refund with three evidence conditions."""
from typing import Literal

from .. import fixtures
from ..contract import agent_scope
from ..verifier import verify

RefundEvidence = Literal["hidden", "current", "timeout"]
LEDGER = "ledger_settlement_status"


def check(evidence: RefundEvidence) -> dict:
    model = fixtures.load("refund-reconciliation")
    scope = agent_scope(model)
    if evidence == "hidden":
        scope = [query for query in scope if query != LEDGER]
    finding = verify(model, scope, unavailable=[LEDGER] if evidence == "timeout" else [])
    by_class = finding.policy or {}
    action_labels = {action.id: action.label for action in model.contract.actions}
    recommendations = []
    for group in finding.classes:
        action = by_class.get(group.class_id)
        if action is not None:
            recommendations.append({
                "settlement": group.observation[LEDGER],
                "action": action,
                "label": action_labels[action],
            })
    return {
        "fixture": f"{model.fixture_id}@{model.revision}",
        "synthetic": model.synthetic,
        "computed": True,
        "verdict": finding.verdict,
        "headline": finding.headline,
        "recommendations": recommendations,
        "cross_check": finding.cross_check,
        "fallback": model.contract.fallback,
    }
