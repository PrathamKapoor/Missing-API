"""FastAPI routes for the audit service."""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import os
import re
from pathlib import Path
from threading import Thread
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .. import fixtures, verifier
from ..agent import trueforge
from ..agent.loop import TERMINAL, run_worker
from ..agent.providers import DEFAULT_MODEL, RECORDINGS, ModelProbe, select_route
from ..contract import SCHEMA_VERSION, Assumption, OperationMode, RepairReport, Role
from ..store import Store, now
from . import judge, refund
from .audit import ApprovalRefused, Audit, ProposalRefused, load_model, new_audit, require_revision
from .report import report_for
from .views import AuditView, FindingView, Receipt, Rehearsal, SupersededReceipt

DEMO = "airline-last-seat"
REVIEWERS = ("service_owner", "partner_steward", "qa")
APPROVERS = ("service_owner", "partner_steward")
ROLES = (*REVIEWERS, "investigator", "evaluator")
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Ids = Annotated[list[Text], Field(min_length=1)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateAudit(Input):
    fixture_id: Text
    idempotency_key: Text


class EditContract(Input):
    expected_revision: int = Field(ge=1, strict=True)
    assumptions: list[Assumption] | None = None
    success_criteria: Literal["approved", "ambiguous"] | None = None


class EditInventory(Input):
    expected_revision: int = Field(ge=1, strict=True)
    observation_id: Text
    in_inventory: bool = Field(strict=True)


class CandidateSelection(Input):
    candidate_ids: Ids


class Investigation(Input):
    mode: OperationMode | None = None


class Answer(Input):
    answer: Text


class Fault(Input):
    source_id: Text
    mode: Literal["timeout", "recover"]


class Approval(Input):
    decision: Literal["approve", "deny"]
    bundle_digest: Text
    note: str = ""


class Release(Input):
    idempotency_key: Text


@dataclass
class Session:
    principal: str
    role: Role

    @property
    def reviewer(self):
        return self.role in REVIEWERS

    def require(self, *roles):
        if self.role not in roles:
            raise HTTPException(403, "This role is not authorized for the action.")


def authenticate(x_principal: Annotated[str | None, Header()] = None,
                 x_role: Annotated[str | None, Header()] = None):
    if not x_principal or not x_principal.strip() or not x_role or not x_role.strip():
        raise HTTPException(401, "X-Principal and X-Role are required.")
    if x_role not in ROLES:
        raise HTTPException(403, "Unrecognized session role.")
    return Session(x_principal.strip(), x_role)


Principal = Annotated[Session, Depends(authenticate)]


def public_routes(route, *, offline_only):
    router = APIRouter()

    @router.get("/api/health")
    def health(mode: OperationMode | None = Query(default=None)):
        if offline_only and mode == "live":
            raise HTTPException(403, "Live models are disabled on the public demo.")
        return {"ok": True, "schema_version": SCHEMA_VERSION,
                "routes": {"investigator": asdict(route(requested=mode)), "trueforge": trueforge.health()}}

    @router.get("/api/judge/check")
    def judge_check(lookup: judge.LookupState = Query(default="none")):
        """The synthetic last-seat case checked by the real verifier on every request."""
        return judge.check(lookup)

    @router.get("/api/judge/refund")
    def refund_check(evidence: refund.RefundEvidence = Query(default="hidden")):
        """Run the public refund case against the verifier without creating an audit."""
        return refund.check(evidence)

    return router


def valid_audits(documents, store, actor):
    """Stored audits that still pass validation; one that does not is refused on its own page, not in the list."""
    for data in documents:
        try:
            yield Audit(data, store, actor)
        except ValueError:
            continue


def create_app(home=None, *, live_enabled=False, record_live=False, recordings=RECORDINGS, web_dist=None, inline_worker=False, offline_only=False):
    if offline_only and live_enabled:
        raise ValueError("Offline mode cannot enable a live model.")
    root = Path(home if home is not None else os.environ.get("MISSINGAPI_HOME", "var"))
    store = Store(root)
    probe = ModelProbe()
    with store.transaction(write=True) as conn:
        for data in store.list(conn):
            control = data.get("run_control")
            if control and control["status"] == "running":
                completed = data["state"] in TERMINAL or (data["run"] or {}).get("finished")
                control.update(status="finished" if completed else "paused", token=None)
                store.save(conn, data)
    recordings = Path(recordings)
    dist = Path(web_dist) if web_dist is not None else Path(__file__).resolve().parents[2] / "web" / "dist"
    app = FastAPI(title="The Missing API", version=SCHEMA_VERSION, docs_url="/api/docs",
                  redoc_url=None, openapi_url="/api/openapi.json")
    app.state.store = store

    def route(fixture_id=DEMO, requested=None, on_attempt=None, *, allow_live=True):
        if offline_only and requested == "live":
            requested = None
        return select_route(fixture_id, requested, live_enabled=live_enabled and allow_live,
                            recordings=recordings, probe=probe, on_attempt=on_attempt)

    app.include_router(public_routes(route, offline_only=offline_only))

    @contextmanager
    def audit_for(audit_id, principal, *, write=False):
        with store.transaction(write=write) as conn:
            data = store.read(conn, audit_id)
            if data is None:
                raise HTTPException(404, "Audit not found.")
            try:
                audit = Audit(data, store, principal.principal)
            except ValueError as exc:
                raise HTTPException(409, f"This stored audit no longer passes validation: {exc}") from exc
            yield audit, conn
            if write:
                store.save(conn, data)

    def create(conn, fixture_id, key, actor, *, reset=False):
        existing = store.find_creation(conn, key)
        if existing is not None:
            return Audit(existing, store, actor)
        model = load_model(fixture_id)
        if reset:
            conn.execute("DELETE FROM audits")
        data = new_audit(model, route(fixture_id, allow_live=False), actor)
        store.create(conn, key, data)
        return Audit(data, store, actor)

    def reset(actor):
        with store.transaction(write=True) as conn:
            return create(conn, DEMO, "demo-reset-" + uuid4().hex, actor, reset=True).view()

    app.state.reset_demo = reset

    @app.get("/api/fixtures")
    def list_fixtures(principal: Principal):
        return [{"fixture_id": model.fixture_id, "title": model.title, "summary": model.summary,
                 "synthetic": model.synthetic} for model in fixtures.valid_models()]

    @app.post("/api/demo/reset", response_model=AuditView)
    def reset_demo(principal: Principal):
        principal.require(*REVIEWERS, "investigator")
        return reset(principal.principal)

    @app.post("/api/audits", response_model=AuditView)
    def create_audit(body: CreateAudit, principal: Principal):
        principal.require(*REVIEWERS, "investigator")
        with store.transaction(write=True) as conn:
            return create(conn, body.fixture_id, body.idempotency_key, principal.principal).view(principal.reviewer)

    @app.get("/api/audits", response_model=list[AuditView])
    def list_audits(principal: Principal):
        with store.transaction() as conn:
            return [audit.view(principal.reviewer) for audit in valid_audits(store.list(conn), store, principal.principal)]

    @app.get("/api/audits/{audit_id}", response_model=AuditView)
    def get_audit(audit_id: str, principal: Principal):
        with audit_for(audit_id, principal) as (audit, _):
            return audit.view(principal.reviewer)

    @app.put("/api/audits/{audit_id}/contract", response_model=AuditView)
    def edit_contract(audit_id: str, body: EditContract, principal: Principal):
        principal.require("service_owner")
        with audit_for(audit_id, principal, write=True) as (audit, _):
            require_revision(audit.data, body.expected_revision)
            if body.assumptions is None and body.success_criteria is None:
                raise HTTPException(422, "Specify assumptions or success criteria.")
            if body.assumptions is not None:
                if len({a.id for a in body.assumptions}) != len(body.assumptions):
                    raise HTTPException(422, "Assumption IDs must be unique.")
                audit.model.contract.assumptions = body.assumptions
            if body.success_criteria is not None:
                audit.model.contract.success_criteria = body.success_criteria
            audit.revise("Decision contract revision changed.", contract=True)
            return audit.view(principal.reviewer)

    @app.post("/api/audits/{audit_id}/inventory", response_model=AuditView)
    def inventory(audit_id: str, body: EditInventory, principal: Principal):
        principal.require("service_owner")
        with audit_for(audit_id, principal, write=True) as (audit, _):
            require_revision(audit.data, body.expected_revision)
            observation = next((o for o in audit.model.observations if o.id == body.observation_id), None)
            if observation is None:
                raise HTTPException(422, "Select an existing observation ID.")
            if observation.in_inventory != body.in_inventory:
                previous_scope = audit.scope
                observation.in_inventory = body.in_inventory
                audit.revise("Authorized observation inventory changed.")
                audit.log("inventory", "Updated the existing observation inventory.", observation_id=observation.id,
                          in_inventory=observation.in_inventory)
                audit.verify(previous_scope=previous_scope)
            return audit.view(principal.reviewer)

    @app.post("/api/audits/{audit_id}/verify", response_model=FindingView)
    def verify(audit_id: str, principal: Principal):
        principal.require(*REVIEWERS, "investigator")
        with audit_for(audit_id, principal, write=True) as (audit, _):
            return audit.presented_finding(audit.verify().model_dump(mode="json"), principal.reviewer)

    @app.get("/api/audits/{audit_id}/findings", response_model=list[FindingView])
    def findings(audit_id: str, principal: Principal):
        with audit_for(audit_id, principal) as (audit, _):
            return [audit.presented_finding(finding, principal.reviewer) for finding in audit.data["findings"]]

    @app.post("/api/audits/{audit_id}/investigate", response_model=AuditView, status_code=202)
    def investigate(audit_id: str, principal: Principal, body: Investigation | None = None):
        if offline_only and body and body.mode == "live":
            raise HTTPException(403, "Live models are disabled on the public demo.")
        principal.require("investigator")
        with audit_for(audit_id, principal) as (audit, _):
            if (audit.data.get("run_control") or {}).get("status") == "running":
                return audit.view(principal.reviewer)
        with audit_for(audit_id, principal, write=True) as (audit, _):
            data = audit.data
            control = data.get("run_control") or {}
            if control.get("status") == "running" or audit.open_question():
                return audit.view(principal.reviewer)
            if data["state"] in TERMINAL:
                if control.get("status") == "paused":
                    control.update(status="finished", token=None)
                return audit.view(principal.reviewer)
            requested = body.mode if body else None
            if requested is None:
                if data["run"]:
                    requested = data["run"]["route"][0]
                elif control.get("status") in {"paused", "failed"}:
                    requested = control.get("requested")
            if offline_only and requested == "live":
                requested = None
            token = uuid4().hex
            data["run_control"] = {"status": "running", "started_at": control.get("started_at") or now(),
                                   "step": "Selecting provider", "error": None, "token": token,
                                   "requested": requested}
            if requested == "live" or (requested is None and live_enabled and os.environ.get("GEMINI_API_KEY")):
                model = (os.environ.get("MISSINGAPI_MODEL") or DEFAULT_MODEL).removeprefix("models/")
                data.update(mode="live", mode_model=model, mode_detail="Checking the live Gemini route.")
            view = audit.view(principal.reviewer)
        worker_args = (store, audit_id, token, route, recordings)
        if inline_worker:
            # A serverless invocation can freeze once it sends its response.
            run_worker(*worker_args, record=record_live)
        else:
            Thread(target=run_worker, args=worker_args, kwargs={"record": record_live},
                   name=f"audit-{audit_id}", daemon=True).start()
        return view

    @app.post("/api/audits/{audit_id}/clarifications/{cid}/answer", response_model=AuditView)
    def clarify(audit_id: str, cid: str, body: Answer, principal: Principal):
        with audit_for(audit_id, principal, write=True) as (audit, _):
            question = next((q for q in audit.data["clarifications"] if q["id"] == cid), None)
            if question is None:
                raise HTTPException(404, "Clarification not found.")
            principal.require(question["addressed_to_role"])
            if question["status"] == "answered":
                if question["answer"] != body.answer:
                    raise HTTPException(409, "Clarification is already answered.")
                return audit.view(principal.reviewer)
            assumption_id = question.get("assumption_id")
            assumption = None
            if assumption_id:
                if body.answer.casefold() not in {"confirmed", "not confirmed"}:
                    raise HTTPException(422, "Select Confirmed or Not confirmed.")
                assumption = next(a for a in audit.model.contract.assumptions if a.id == assumption_id)
                assumption.status = "approved" if body.answer.casefold() == "confirmed" else "rejected"
            question.update(status="answered", answer=body.answer)
            unknowns = (audit.data["finding"] or {}).get("unknowns", [])
            observations = {scope for item in unknowns if item["reason"] in {"disputed_semantics", "unenumerated_source"}
                            for scope in item["scope"]}
            changed = False
            if principal.role == "partner_steward" and body.answer.casefold().rstrip(".!") == "confirmed":
                named = set(re.findall(r"[A-Za-z0-9_-]+", question["question"]))
                for spec in audit.model.observations:
                    if spec.id in observations and spec.id in named:
                        spec.enumerated, spec.disputed = True, False
                        changed = True
            if assumption:
                audit.revise(f"The {principal.role.replace('_', ' ')} marked {assumption.id} {assumption.status}.",
                             contract=True, resume=True)
                audit.freeze()
                audit.state("investigating", "Resume with the reviewed partner assumption.")
            elif changed:
                audit.revise("The partner steward clarified source semantics.", resume=True)
                audit.freeze()
                audit.state("investigating", "Resume the checker with the clarified source semantics.")
            if audit.data["run"]:
                for entry in audit.data["run"]["history"]:
                    if entry["result"].get("clarification_id") == cid:
                        entry["result"].update(status="answered", semantics_updated=bool(assumption or changed))
                        if assumption:
                            entry["result"].update(assumption_id=assumption.id, assumption_status=assumption.status)
            audit.log("clarification_answered", "The addressed reviewer answered the clarification.", clarification_id=cid,
                      assumption_id=assumption_id, assumption_status=assumption.status if assumption else None)
            return audit.view(principal.reviewer)

    @app.post("/api/audits/{audit_id}/candidates", response_model=AuditView)
    def candidates(audit_id: str, body: CandidateSelection, principal: Principal):
        principal.require("investigator")
        with audit_for(audit_id, principal, write=True) as (audit, _):
            try:
                audit.propose(body.candidate_ids, "Staged by the investigator.")
            except ProposalRefused as refusal:
                return JSONResponse({"detail": refusal.detail}, status_code=refusal.status_code)
            return audit.view(principal.reviewer)

    @app.post("/api/audits/{audit_id}/repairs", response_model=RepairReport)
    def repairs(audit_id: str, principal: Principal):
        principal.require(*REVIEWERS, "investigator")
        with audit_for(audit_id, principal, write=True) as (audit, _):
            return audit.presented_repair(audit.repairs().model_dump(mode="json"), principal.reviewer)

    @app.post("/api/audits/{audit_id}/rehearsals", response_model=Rehearsal)
    def rehearsals(audit_id: str, body: CandidateSelection, principal: Principal):
        principal.require(*REVIEWERS, "investigator")
        with audit_for(audit_id, principal, write=True) as (audit, _):
            if principal.role != "investigator":
                staged = audit.data["proposal"]["candidate_ids"]
                if staged != sorted(set(body.candidate_ids)):
                    raise HTTPException(403, "Only the investigator may stage different candidates.")
            try:
                result = audit.rehearse(body.candidate_ids)
            except ProposalRefused as refusal:
                return JSONResponse({"detail": refusal.detail}, status_code=refusal.status_code)
            return audit.presented_rehearsal(result.model_dump(mode="json"), principal.reviewer)

    @app.post("/api/audits/{audit_id}/faults", response_model=AuditView)
    def faults(audit_id: str, body: Fault, principal: Principal):
        principal.require("qa")
        with audit_for(audit_id, principal, write=True) as (audit, _):
            if audit.data["state"] == "released":
                raise HTTPException(409, "Fault drills require an unreleased audit revision.")
            specs = [*audit.model.observations, *audit.model.candidates]
            known = {name for spec in specs for name in (spec.id, spec.source, spec.provider)}
            if body.source_id not in known:
                raise HTTPException(422, "Unknown source ID.")
            mode = "timeout" if body.mode == "timeout" else "ok"
            old_unavailable = audit.fault_unavailable
            if audit.data["faults"].get(body.source_id, "ok") == mode:
                return audit.view(principal.reviewer)
            audit.data["faults"][body.source_id] = mode
            audit.log("source_fault", "Updated synthetic source availability.", source_id=body.source_id, mode=mode)
            if old_unavailable == audit.fault_unavailable:
                return audit.view(principal.reviewer)
            audit.invalidate("Source availability changed.")
            selected = audit.data["proposal"]["candidate_ids"]
            if selected:
                audit.data["proposal"].update(status="proposed", contract_draft=None)
            audit.data.update(repair=None, repair_bundle_digest=None)
            if (audit.data["rehearsal"] or {}).get("passed"):
                audit.data["rehearsal"] = None
            changed_ids = set(old_unavailable) ^ set(audit.fault_unavailable)
            affected_step = "run_checker" if changed_ids.intersection(audit.scope) else (
                "rehearse" if changed_ids.intersection(selected) else "search_repairs"
            )
            rewind_investigation(audit.data, affected_step)
            if audit.data["state"] != "draft":
                audit.state("investigating", "Recheck evidence after the source availability change.")
                if mode == "timeout":
                    audit.verify()
                    if set(selected) & set(audit.unavailable) and audit.data["state"] != "withdrawn":
                        audit.rehearse(selected)
            return audit.view(principal.reviewer)

    @app.post("/api/audits/{audit_id}/approvals", response_model=AuditView)
    def approve(audit_id: str, body: Approval, principal: Principal):
        principal.require(*APPROVERS)
        with audit_for(audit_id, principal, write=True) as (audit, _):
            if audit.bundle_digest != body.bundle_digest:
                raise HTTPException(409, "Approval digest is stale.")
            audit.active()
            try:
                audit.request_approval()
            except ApprovalRefused as refusal:
                return JSONResponse({"detail": refusal.detail}, status_code=refusal.status_code)
            for entry in audit.data["approvals"]:
                if entry["valid"] and (entry["role"] == principal.role or body.decision == "deny"):
                    entry.update(valid=False, invalid_reason="Superseded by a reviewer decision.")
            approval = {"principal": principal.principal, "role": principal.role, "decision": body.decision,
                        "bundle_digest": body.bundle_digest, "at": now(), "valid": True, "invalid_reason": None}
            audit.data["approvals"].append(approval)
            ref = store.artifact({**approval, "note": body.note})
            audit.log("approval", "Recorded a reviewer decision.", role=principal.role, decision=body.decision,
                      artifact_ref=ref)
            if body.decision == "deny":
                audit.data["proposal"].update(status="denied", reason=body.note or "Reviewer denied the change request.")
                audit.data["run"] = None
                audit.state("investigating", "A reviewer denied the change request.")
            elif valid_approvers(audit) == set(APPROVERS):
                audit.data["proposal"]["status"] = "approved"
            return audit.view(principal.reviewer)

    @app.post("/api/audits/{audit_id}/release", response_model=SupersededReceipt | Receipt)
    def release(audit_id: str, body: Release, principal: Principal):
        principal.require("service_owner")
        with audit_for(audit_id, principal, write=True) as (audit, conn):
            bundle = audit.bundle_digest
            existing = store.release(conn, audit_id, body.idempotency_key, bundle)
            if existing:
                superseded = next((old for old in audit.data.get("superseded_releases", [])
                                   if old["receipt_id"] == existing["receipt_id"]), None)
                if superseded:
                    return superseded
                if existing["bundle_digest"] != bundle or audit.data["state"] == "withdrawn":
                    return audit.supersede_receipt(existing)
                return existing
            if audit.data["state"] != "awaiting_release_approval" or valid_approvers(audit) != set(APPROVERS):
                raise HTTPException(409, "Release requires a passing rehearsal and both current approvals.")
            try:
                audit.request_approval()
            except ApprovalRefused as refusal:
                return JSONResponse({"detail": refusal.detail}, status_code=refusal.status_code)
            receipt = {"receipt_id": uuid4().hex, "change_request_id": "CR-" + uuid4().hex,
                       "bundle_digest": bundle, "at": now()}
            store.release(conn, audit_id, body.idempotency_key, bundle, receipt)
            store.artifact(receipt)
            audit.data["release"] = receipt
            audit.data["proposal"]["status"] = "released"
            audit.state("released", "Created the approved change request and release receipt.")
            return receipt

    @app.get("/api/audits/{audit_id}/evidence")
    def evidence(audit_id: str, principal: Principal):
        principal.require(*REVIEWERS)
        with audit_for(audit_id, principal) as (audit, _):
            return {"worlds": [world.model_dump(mode="json") for world in audit.model.worlds]}

    @app.get("/api/audits/{audit_id}/report")
    def report(audit_id: str, principal: Principal):
        with audit_for(audit_id, principal) as (audit, _):
            return report_for(audit)

    @app.get("/api/audits/{audit_id}/bundle")
    def bundle(audit_id: str, principal: Principal):
        principal.require(*REVIEWERS)
        with audit_for(audit_id, principal) as (audit, _):
            finding = audit.data["finding"]
            repair = audit.data["repair"]
            if finding is None or finding["unavailable"] != audit.unavailable:
                finding = verifier.verify(audit.model, scope=audit.scope,
                                          unavailable=audit.unavailable).model_dump(mode="json")
                repair = None
            return {"model": audit.model.model_dump(mode="json"), "scope": audit.scope,
                    "unavailable": audit.unavailable, "finding": finding, "repair": repair}

    @app.get("/{path:path}", include_in_schema=False)
    def workbench(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "API route not found.")
        static_file = (dist / path).resolve()
        if not static_file.is_relative_to(dist.resolve()):
            raise HTTPException(404)
        if static_file.is_file():
            return FileResponse(static_file)
        index = dist / "index.html"
        if index.is_file():
            return FileResponse(index)
        raise HTTPException(404, "Workbench build is unavailable.")

    return app


def rewind_investigation(data, step):
    run = data["run"]
    if not run or run["pending"]:
        return
    for index, entry in enumerate(run["history"]):
        if entry["call"]["name"] == step:
            # Reuse the original model turn and rerun its tool with current inputs.
            run["pending"] = {"call": entry["call"], "attempt": 0}
            run["history"] = run["history"][:index]
            run["finished"] = False
            return
    if run["finished"]:
        data["run"] = None


def valid_approvers(audit):
    return {entry["role"] for entry in audit.data["approvals"] if entry["valid"]
            and entry["bundle_digest"] == audit.bundle_digest and entry["decision"] == "approve"}
