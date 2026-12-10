"""Typed HTTP views for the audit workbench."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from ..contract import (
    CandidateEligibility, CandidateQuery, ClassFinding, DecisionContract, Finding, ObservationSpec,
    OperationMode, RepairReport, Role, VerifyVerdict, Witness,
)

State = Literal["draft", "awaiting_domain_review", "frozen", "investigating", "verified",
                "rehearsed", "awaiting_release_approval", "released", "withdrawn", "closed_no_repair"]


class ClassFindingView(ClassFinding):
    world_count: int


class WitnessView(Witness):
    witness_size: int


class FindingView(Finding):
    classes: list[ClassFindingView]
    witnesses: list[WitnessView]


class InventoryItem(ObservationSpec):
    usable: bool
    unusable_reason: str | None


class CandidateItem(CandidateQuery):
    eligibility: CandidateEligibility | None


class ContractDraft(BaseModel):
    candidate_ids: list[str]
    request_schema: dict
    response_schema: dict
    as_of_semantics: str
    unknown_semantics: str
    failure_semantics: str
    purpose: Literal["rebooking"] = "rebooking"
    owner: str
    owner_role: Role


class PredicateCall(BaseModel):
    candidate_id: str
    passenger_ref: str
    status: Literal["confirmed", "unconfirmed", "unknown", "yes", "no"]
    source_revision: str
    observed_at: datetime
    expires_at: datetime
    attempts: int
    reason: str | None


class RehearsalTrace(BaseModel):
    world_id: str
    candidate_id: str
    passenger_ref: str | None = None
    predicate_output: str | None = None
    expected: str | None = None
    ok: bool
    note: str | None = None
    call: PredicateCall | None = None


class RehearsalFailure(BaseModel):
    candidate_id: str | None = None
    detail: str


class Rehearsal(BaseModel):
    schema_version: str = "1.0.0"
    candidate_ids: list[str]
    before_verdict: VerifyVerdict
    after_verdict: VerifyVerdict
    trace: list[RehearsalTrace]
    failures: list[RehearsalFailure]
    passed: bool
    contract_draft: ContractDraft


class Proposal(BaseModel):
    status: Literal["none", "proposed", "withdrawn", "approved", "denied", "released"]
    candidate_ids: list[str]
    reason: str
    contract_draft: ContractDraft | None = None


class Approval(BaseModel):
    principal: str
    role: Role
    decision: Literal["approve", "deny"]
    bundle_digest: str
    at: datetime
    valid: bool
    invalid_reason: str | None


class Receipt(BaseModel):
    receipt_id: str
    change_request_id: str
    at: datetime
    bundle_digest: str


class SupersededReceipt(Receipt):
    status: Literal["superseded"]
    reason: str


class Clarification(BaseModel):
    id: str
    question: str
    asked_by: str
    addressed_to_role: Role
    assumption_id: str | None = None
    options: list[str] = []
    status: Literal["open", "answered"]
    answer: str | None
    at: datetime


class RunView(BaseModel):
    status: Literal["idle", "running", "paused", "finished", "failed"]
    started_at: datetime | None = None
    step: str | None = None
    error: str | None = None


class Checkpoint(BaseModel):
    step: str
    status: Literal["accepted", "retry", "failed"]
    input_digest: str
    attempt: int
    status_code: int | None = None
    output_ref: str
    at: datetime


class TimelineItem(BaseModel):
    seq: int
    at: datetime
    kind: str
    actor: str
    summary: str
    detail: dict
    mode: OperationMode


class NextAction(BaseModel):
    id: str
    label: str
    role: Role
    hint: str


class AuditView(BaseModel):
    audit_id: str
    fixture_id: str
    title: str
    summary: str
    synthetic: bool
    mode: OperationMode
    mode_detail: str
    state: State
    revision: int
    bundle_digest: str
    contract: DecisionContract
    inventory: list[InventoryItem]
    candidates: list[CandidateItem]
    finding: FindingView | None
    repair: RepairReport | None
    repair_bundle_digest: str | None = None
    proposal: Proposal
    rehearsal: Rehearsal | None
    approvals: list[Approval]
    release: Receipt | None
    superseded_release: SupersededReceipt | None = None
    faults: dict[str, Literal["timeout", "ok"]]
    unavailable: list[str]
    clarifications: list[Clarification]
    checkpoints: list[Checkpoint]
    run: RunView
    timeline: list[TimelineItem]
    next_action: NextAction
