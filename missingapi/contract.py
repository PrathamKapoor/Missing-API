"""Shared contract between the verifier, the audit service and the workbench.

Schema version 1.0.0. Every artifact the service writes carries this version.

Semantics that every module must respect
----------------------------------------
* A frozen model is a finite, nonempty set of admissible worlds. Each world
  lists ``obs``: the value every catalogued query (existing lookups *and*
  candidate queries) would return in that world, and ``valid_actions``: the
  policy-compliant successful actions, taken from the reviewed oracle.
* Observation values are JSON values (string, number, bool, or a flat object
  of those). ``null`` is never a legal observation. The string ``"unknown"`` is
  a legitimate observed value: it is what an agent would see, and it is
  compared like any other value. Nothing may silently map ``"unknown"`` to a
  concrete answer.
* A world that lacks a value for an in-scope query makes the model incomplete
  for that scope. The verdict is then ``UNKNOWN`` for that scope.
* Runtime unavailability (timeout, expired cache, denied call) is passed to
  the verifier as ``unavailable``. Any unavailable in-scope query yields
  ``UNKNOWN``. Unavailability never becomes a value.
* Worlds are grouped by the complete tuple of in-scope observations, compared
  by canonical JSON. World identifiers, record order, ``truth`` and
  ``valid_actions`` are never features.
* ``truth`` holds restricted reference facts for the reviewer's evidence view.
  It is excluded from every agent-facing projection.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = "1.0.0"

Scalar = Union[str, int, float, bool]
ObsValue = Union[Scalar, dict[str, Scalar]]

VerifyVerdict = Literal["SUFFICIENT", "INFORMATION_GAP", "TASK_INFEASIBLE", "UNKNOWN"]
RepairVerdict = Literal["NOT_NEEDED", "REPAIR_FOUND", "NO_PERMITTED_REPAIR", "UNKNOWN"]
OperationMode = Literal["live", "replay", "simulated"]
Role = Literal["investigator", "service_owner", "partner_steward", "qa", "evaluator"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --------------------------------------------------------------------------- inputs


class ActionSpec(_Strict):
    id: str
    label: str


class PolicySpan(_Strict):
    id: str
    text: str
    kind: Literal["rule", "fallback", "definition"] = "rule"


class Assumption(_Strict):
    id: str
    text: str
    status: Literal["approved", "unresolved", "rejected"]
    owner_role: Role = "service_owner"


class DecisionContract(_Strict):
    contract_id: str
    revision: str
    title: str
    question: str  # the consequential decision, phrased for a non-engineer
    objective: str
    deadline: str
    owner: str
    actions: list[ActionSpec]
    fallback: str
    policy: list[PolicySpan]
    assumptions: list[Assumption] = []
    success_criteria: Literal["approved", "ambiguous"] = "approved"


class ObservationSpec(_Strict):
    """An existing, authorized read-only lookup or allowed clarification."""

    id: str
    label: str
    tool: str
    source: str
    provider: str
    kind: Literal["lookup", "clarification", "derived_join"] = "lookup"
    purpose: str
    allowed_roles: list[Role] = ["investigator"]
    status_vocabulary: Optional[list[str]] = None
    freshness_seconds: Optional[int] = None
    in_inventory: bool = True  # False: exists but has not been enumerated yet
    enumerated: bool = True  # False: interpretation unknown, cannot be used
    disputed: bool = False  # True: owner disputes semantics; needs clarification
    note: str = ""


class Cost(_Strict):
    scalar: Optional[float] = Field(default=None, ge=0)  # owner-declared; None = not comparable
    fields_disclosed: int = Field(default=0, ge=0)
    latency_ms: int = Field(default=0, ge=0)
    burden: str = ""


class CandidateQuery(_Strict):
    """A proposed provider-side predicate. Proposals never grant authority."""

    id: str
    label: str
    provider: str
    source: str
    derivation: str
    output_type: str
    status_vocabulary: Optional[list[str]] = None
    permitted: bool  # set by the data owner's policy, never by the proposer
    permission_reason: str = ""
    source_available: bool = True
    encodes_answer: bool = False  # returns the decision itself: always rejected
    derivable_from_existing: list[str] = []  # ergonomic only, not a reason for a new API
    cost: Cost
    owner_role: Role = "partner_steward"
    validity_seconds: Optional[int] = None


class AdmissibilityRule(_Strict):
    """Checked against ``world.truth``. Inadmissible worlds are rejected."""

    id: str
    text: str
    field: str
    op: Literal["eq", "ne", "in", "not_in", "count_eq"]
    value: Any
    # for count_eq: ``field`` is a prefix; counts truth keys with that prefix whose value equals ``match``
    match: Optional[Scalar] = None


class World(_Strict):
    id: str
    label: str
    truth: dict[str, Any]
    obs: dict[str, ObsValue]
    valid_actions: list[str]

    @field_validator("obs")
    @classmethod
    def _no_null(cls, v: dict[str, Any]) -> dict[str, Any]:
        for k, val in v.items():
            if val is None:
                raise ValueError(f"observation {k!r} is null; use the string 'unknown'")
            if isinstance(val, dict) and any(x is None for x in val.values()):
                raise ValueError(f"observation {k!r} contains null; use 'unknown'")
        return v


class SearchBudget(_Strict):
    max_candidates: int = 12
    max_subsets: int = 4096
    max_seconds: float = 5.0


class FrozenModel(_Strict):
    schema_version: str = SCHEMA_VERSION
    fixture_id: str
    revision: str
    synthetic: bool = True
    title: str
    summary: str
    contract: DecisionContract
    observations: list[ObservationSpec]
    candidates: list[CandidateQuery]
    catalog_complete: bool = True
    admissibility: list[AdmissibilityRule] = []
    worlds: list[World]
    budget: SearchBudget = SearchBudget()

    @model_validator(mode="after")
    def _actions_are_declared(self) -> "FrozenModel":
        # The verifier and the Z3 cross-check both trust valid_actions; an action the contract does not declare
        # would let them agree on a policy nobody approved. Reject it before either runs.
        ids = [a.id for a in self.contract.actions]
        duplicates = sorted({a for a in ids if ids.count(a) > 1})
        if duplicates:
            raise ValueError(f"the decision contract declares these actions more than once: {', '.join(duplicates)}")
        # Lookups and candidate queries share one id space (both can appear in a scope); worlds need distinct ids.
        for kind, found in (("lookup or candidate query", [o.id for o in self.observations] + [c.id for c in self.candidates]),
                            ("world", [w.id for w in self.worlds])):
            repeated = sorted({i for i in found if found.count(i) > 1})
            if repeated:
                raise ValueError(f"these {kind} ids are used more than once: {', '.join(repeated)}")
        declared = set(ids)
        for world in self.worlds:
            undeclared = sorted(set(world.valid_actions) - declared)
            if undeclared:
                raise ValueError(f"world {world.id!r} lists actions outside the decision contract: "
                                 f"{', '.join(undeclared)} (declared: {', '.join(sorted(declared))})")
        return self


AGENT_ROLE: Role = "investigator"


def agent_scope(model: FrozenModel, role: Role = AGENT_ROLE) -> list[str]:
    """The lookups the agent may use: inventoried and permitted to its role. Verification, repair search, the
    service and offline bundles all default to this, so they cannot disagree about what the agent can see."""
    return sorted(o.id for o in model.observations if o.in_inventory and role in o.allowed_roles)


def reviewer_only(model: FrozenModel, scope, role: Role = AGENT_ROLE) -> list[str]:
    """Ids in an explicit scope the agent could not use: lookups its role may not call, and candidate queries the
    data owner has not permitted. A scope with any of them is a reviewer's what-if, not the agent's view."""
    specs = {o.id: o for o in model.observations}
    candidates = {c.id: c for c in model.candidates}
    return sorted(k for k in set(scope) if (k in specs and role not in specs[k].allowed_roles)
                  or (k in candidates and not candidates[k].permitted))


# --------------------------------------------------------------------------- outputs


class UnknownItem(_Strict):
    scope: list[str]  # query ids, world ids or "contract"
    reason: Literal[
        "empty_domain",
        "ambiguous_objective",
        "unenumerated_source",
        "disputed_semantics",
        "unavailable_evidence",
        "incomplete_model",
        "inadmissible_world",
        "solver_disagreement",
        "budget_exhausted",
    ]
    detail: str
    clarification_request: Optional[str] = None


class ClassFinding(_Strict):
    class_id: str
    observation: dict[str, ObsValue]
    world_ids: list[str]
    common_actions: list[str]
    status: Literal["covered", "gap"]


class Witness(_Strict):
    world_ids: list[str]
    observation: dict[str, ObsValue]
    valid_actions: dict[str, list[str]]
    minimality: Literal["inclusion_minimal", "not_verified"]
    deletions_checked: int


class InfeasibleWorld(_Strict):
    world_id: str
    reason: str


class CrossCheck(_Strict):
    engine: Literal["z3", "unavailable"]
    result: Literal["sat", "unsat", "unknown", "error", "skipped"]
    agrees: Optional[bool]
    detail: str = ""


class Finding(_Strict):
    schema_version: str = SCHEMA_VERSION
    model_digest: str
    fixture_id: str
    revision: str
    scope: list[str]
    unavailable: list[str] = []
    verdict: VerifyVerdict
    headline: str
    unknowns: list[UnknownItem] = []
    infeasible: list[InfeasibleWorld] = []
    classes: list[ClassFinding] = []
    witnesses: list[Witness] = []
    policy: Optional[dict[str, str]] = None  # class_id -> action, when SUFFICIENT on the feasible subset
    cross_check: CrossCheck
    worlds_considered: int
    elapsed_ms: float
    # Lookups in an explicit scope that the agent's role cannot call. Nonempty means this is a reviewer's what-if,
    # not what the agent can see; the headline says so.
    reviewer_only: list[str] = []


class CandidateEligibility(_Strict):
    candidate_id: str
    eligible: bool
    rejection: Optional[
        Literal["forbidden", "source_unavailable", "encodes_answer", "derivable_from_existing", "over_budget"]
    ] = None
    reason: str = ""


class SubsetResult(_Strict):
    candidates: list[str]
    cost: Optional[float]
    sufficient: bool
    cross_check_agrees: Optional[bool] = None


class SearchStats(_Strict):
    eligible_candidates: int
    subsets_total: int
    subsets_evaluated: int
    complete: bool
    elapsed_ms: float
    budget: SearchBudget


class RepairReport(_Strict):
    schema_version: str = SCHEMA_VERSION
    model_digest: str
    base_scope: list[str]
    base_verdict: VerifyVerdict
    verdict: RepairVerdict
    headline: str
    eligibility: list[CandidateEligibility]
    minimal: list[SubsetResult]  # every tied lowest-cost sufficient subset
    min_cost: Optional[float]
    optimality: Literal["verified", "unresolved", "not_applicable"]
    sufficient_found: list[SubsetResult]  # every verified-sufficient subset evaluated
    pareto: list[SubsetResult] = []  # when scalar costs are absent
    forbidden_would_suffice: list[list[str]] = []
    catalog_complete: bool
    search: SearchStats
    unknowns: list[UnknownItem] = []


# --------------------------------------------------------------------------- helpers


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value: Any) -> str:
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def agent_view(model: FrozenModel) -> dict[str, Any]:
    """Projection that an investigator may see. No truth, no oracle, no world ids."""
    return {
        "fixture_id": model.fixture_id,
        "revision": model.revision,
        "contract": model.contract.model_dump(mode="json"),
        "observations": [o.model_dump(mode="json") for o in model.observations if o.in_inventory],
        "candidate_catalog": [
            {k: v for k, v in c.model_dump(mode="json").items()}
            for c in model.candidates
        ],
    }
