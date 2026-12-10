"""The synthetic Coastline lookup and restricted candidate rehearsal."""
from datetime import datetime, time, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from . import verifier
from .api.views import ContractDraft, PredicateCall, Rehearsal, RehearsalTrace
from .contract import SCHEMA_VERSION, canonical_json

CONFIRMED = "cq_backup_confirmed"
EXISTS = "cq_any_booking"
SUPPORTED = {CONFIRMED, EXISTS}
DEMO_AS_OF = datetime(2026, 12, 10, 14, 30, tzinfo=timezone.utc)


class PartnerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    passenger_ref: str = Field(min_length=1)
    coverage_deadline: time
    as_of: datetime
    purpose: str = Field(description='Only rebooking is authorized.')


class PartnerResponse(BaseModel):
    status: Literal["confirmed", "unconfirmed", "unknown"]
    source_revision: str
    observed_at: datetime
    expires_at: datetime


def before_deadline(record, deadline, observed_at):
    departure = datetime.combine(observed_at.date(), time.fromisoformat(record["departs"]))
    cutoff = datetime.combine(observed_at.date(), deadline)
    local_zone = observed_at.tzinfo
    departure = departure if departure.tzinfo else departure.replace(tzinfo=local_zone)
    cutoff = cutoff if cutoff.tzinfo else cutoff.replace(tzinfo=local_zone)
    return departure < cutoff


def read_record(records, passenger_ref, timeout):
    if timeout:
        raise TimeoutError
    return records[passenger_ref]


def predicate(records, candidate_id, request, revision, observed_at, validity_seconds, *, timeout=False):
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=timezone.utc)
    expires_at = observed_at + timedelta(seconds=validity_seconds)
    as_of = request.as_of
    if as_of.tzinfo is None:
        as_of = as_of.replace(tzinfo=observed_at.tzinfo)
    status, reason, attempts = "unknown", None, 1
    if request.purpose != "rebooking" or candidate_id not in SUPPORTED:
        reason = "denied"
    elif not observed_at <= as_of <= expires_at:
        reason = "expired" if as_of > expires_at else "not yet observed"
    else:
        reason = "timeout"
        for attempts in range(1, 4):
            try:
                record = read_record(records, request.passenger_ref, timeout)
            except TimeoutError:
                continue
            except KeyError:
                reason = "passenger not in source"
            else:
                reason = None
            break
    if reason is None:
        if candidate_id == EXISTS:
            status = "yes" if record and before_deadline(record, request.coverage_deadline, observed_at) else "no"
        elif record is None:
            status = "unconfirmed"
        elif record["status"] in {"confirmed", "waitlisted", "cancelled", "canceled"}:
            covered = record["status"] == "confirmed" and before_deadline(record, request.coverage_deadline, observed_at)
            status = "confirmed" if covered else "unconfirmed"
        else:
            reason = "unrecognized reservation status"
    return PredicateCall(candidate_id=candidate_id, passenger_ref=request.passenger_ref, status=status,
                         source_revision=revision, observed_at=observed_at, expires_at=expires_at,
                         attempts=attempts, reason=reason)


def lookup(records, request: PartnerRequest, revision, observed_at, validity_seconds=300, *, timeout=False):
    call = predicate(records, CONFIRMED, request, revision, observed_at, validity_seconds, timeout=timeout)
    return PartnerResponse.model_validate(call.model_dump())


def contract_draft(candidates):
    response = PartnerResponse.model_json_schema()
    if any(candidate.id == EXISTS for candidate in candidates):
        status_values = ["yes", "no", "unknown"]
        if any(candidate.id == CONFIRMED for candidate in candidates):
            status_values.extend(["confirmed", "unconfirmed"])
        response["properties"]["status"]["enum"] = status_values
    return ContractDraft(
        candidate_ids=[c.id for c in candidates], request_schema=PartnerRequest.model_json_schema(),
        response_schema=response, owner=", ".join(sorted({c.provider for c in candidates})),
        owner_role=candidates[0].owner_role,
        as_of_semantics="Use the source revision observed at or before as_of and within its validity window.",
        unknown_semantics="Missing, stale, or denied evidence returns unknown and cannot decide coverage.",
        failure_semantics="Retry timeouts up to three attempts, then return unknown. Only the approved confirmation rule maps waitlisted or cancelled to unconfirmed.",
    )


def rehearse(model, scope, candidates, unavailable, ineligible=()):
    selected = [c.id for c in candidates]
    unavailable = set(unavailable)
    effective_unavailable = set(unavailable)
    failures = set()
    for candidate in candidates:
        if candidate.id not in SUPPORTED or candidate.id in ineligible:
            failures.add((candidate.id, "Candidate is outside the permitted sandbox predicate catalog."))
            effective_unavailable.add(candidate.id)
    blocked = effective_unavailable.copy() - unavailable
    traces = []
    for world in model.worlds:
        outputs = {}
        records = world.truth.get("partner_records") or {}
        for candidate in candidates:
            cid = candidate.id
            expected_value = world.obs.get(cid)
            if cid in blocked or cid not in SUPPORTED:
                traces.append(RehearsalTrace(world_id=world.id, candidate_id=cid, ok=False,
                                             note="Predicate unavailable to the permitted sandbox."))
                continue
            refs = sorted(set(records) | (set(expected_value) if isinstance(expected_value, dict) else set()))
            for ref in refs:
                request = PartnerRequest(passenger_ref=ref, coverage_deadline=time(18), as_of=DEMO_AS_OF,
                                         purpose="rebooking")
                call = predicate(records, cid, request, model.revision, DEMO_AS_OF,
                                 candidate.validity_seconds if candidate.validity_seconds is not None else 300,
                                 timeout=cid in unavailable)
                outputs.setdefault(cid, {})[ref] = call.status
                expected = expected_value.get(ref) if isinstance(expected_value, dict) else None
                note = call.reason
                if cid == EXISTS and call.status == "yes" and (records.get(ref) or {}).get("status") == "waitlisted":
                    note = "Booking existence returns yes for a waitlisted reservation without confirmed coverage."
                    failures.add((cid, note))
                if call.status == "unknown":
                    effective_unavailable.add(cid)
                    failures.add((cid, f"Predicate returned unknown ({call.reason}, {call.attempts} attempt(s))."))
                traces.append(RehearsalTrace(world_id=world.id, candidate_id=cid, passenger_ref=ref,
                                             predicate_output=call.status, expected=expected,
                                             ok=note is None and call.status == expected, note=note, call=call))
            if not refs:
                effective_unavailable.add(cid)
                note = "No passenger records or modeled passenger references."
                traces.append(RehearsalTrace(world_id=world.id, candidate_id=cid, ok=False, note=note))
                failures.add((cid, note))
            if cid in outputs and canonical_json(outputs[cid]) != canonical_json(expected_value):
                failures.add((cid, "Predicate does not reproduce the frozen observation values."))
                effective_unavailable.add(cid)
    before = verifier.verify(model, scope=scope, unavailable=sorted(unavailable))
    after = verifier.verify(model, scope=sorted(set(scope) | set(selected)), unavailable=sorted(effective_unavailable))
    if after.verdict != "SUFFICIENT":
        failures.add(("", f"The checker returned {after.verdict} for the proposed observation scope."))
    return Rehearsal(schema_version=SCHEMA_VERSION, candidate_ids=selected, before_verdict=before.verdict,
                     after_verdict=after.verdict, trace=traces,
                     failures=[{"candidate_id": cid or None, "detail": detail} for cid, detail in sorted(failures)],
                     passed=not failures and before.verdict == "INFORMATION_GAP", contract_draft=contract_draft(candidates))
