"""Verifier interface (contract 1.0.0). Implementation owned by the verifier lane.

verify(model, scope=None, unavailable=()) -> Finding
    scope: query ids whose results the agent may use. None means contract.agent_scope(model): every
    ObservationSpec with in_inventory=True that the investigator role may call. Candidate ids may be
    included. Lookups the role cannot call are reported in Finding.reviewer_only.
search_repairs(model, base_scope=None, unavailable=(), budget=None) -> RepairReport
    Filters candidates by permission and source availability first, then
    compares declared candidate subsets appended to base_scope.
"""
from __future__ import annotations

from typing import Iterable, Optional

from ..contract import Finding, FrozenModel, RepairReport, SearchBudget


from . import core, repair

def verify(model: FrozenModel, scope: Optional[Iterable[str]] = None, unavailable: Iterable[str] = ()) -> Finding:
    return core.verify(model, scope, unavailable)


def search_repairs(
    model: FrozenModel,
    base_scope: Optional[Iterable[str]] = None,
    unavailable: Iterable[str] = (),
    budget: Optional[SearchBudget] = None,
) -> RepairReport:
    return repair.search_repairs(model, base_scope, unavailable, budget)


__all__ = ["verify", "search_repairs"]

