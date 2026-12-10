"""Verifier interface (contract 1.0.0). Implementation owned by the verifier lane.

verify(model, scope=None, unavailable=()) -> Finding
    scope: query ids whose results the agent may use. None means every
    ObservationSpec with in_inventory=True. Candidate ids may be included.
search_repairs(model, base_scope=None, unavailable=(), budget=None) -> RepairReport
    Filters candidates by permission and source availability first, then
    compares declared candidate subsets appended to base_scope.
"""
from __future__ import annotations

from typing import Iterable, Optional

from ..contract import Finding, FrozenModel, RepairReport, SearchBudget


def verify(model: FrozenModel, scope: Optional[Iterable[str]] = None, unavailable: Iterable[str] = ()) -> Finding:
    raise NotImplementedError("verifier lane has not landed yet")


def search_repairs(
    model: FrozenModel,
    base_scope: Optional[Iterable[str]] = None,
    unavailable: Iterable[str] = (),
    budget: Optional[SearchBudget] = None,
) -> RepairReport:
    raise NotImplementedError("verifier lane has not landed yet")


__all__ = ["verify", "search_repairs"]
