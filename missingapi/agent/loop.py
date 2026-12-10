"""Typed tools and durable investigator loop."""
from time import perf_counter
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..api.audit import Audit
from ..contract import agent_view, digest
from ..store import now
from .providers import Call, ProviderError, save_recording

Text = Annotated[str, Field(min_length=1)]
IDs = Annotated[list[Text], Field(min_length=1)]
Reviewer = Literal["service_owner", "partner_steward", "qa"]


class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReadPolicy(Empty):
    span_id: Text


class Ask(Empty):
    question: Text
    role: Reviewer


class Check(Empty):
    scope: list[Text] | None = None


class Rehearse(Empty):
    ids: IDs


class Propose(Rehearse):
    rationale: Text


class RequestApproval(Empty):
    summary: Text


TOOLS = {
    "inspect_inventory": (Empty, "Inspect the currently inventoried observations."),
    "read_policy": (ReadPolicy, "Read the reviewed policy span with the specified ID."),
    "ask_clarification": (Ask, "Pause for an authorized reviewer to answer a question."),
    "run_checker": (Check, "Verify the current scope or a subset of inventoried observations."),
    "list_candidate_catalog": (Empty, "List source-owned candidate predicates and their constraints."),
    "propose_candidates": (Propose, "Stage catalog candidate IDs with a rationale."),
    "search_repairs": (Empty, "Get permitted, verified sufficient candidate sets."),
    "rehearse": (Rehearse, "Rehearse candidate IDs against the synthetic partner service."),
    "request_approval": (RequestApproval, "Request both owners to review a passing rehearsal."),
}


def tool_declarations():
    return [{"name": name, "description": description, "parametersJsonSchema": schema.model_json_schema()}
            for name, (schema, description) in TOOLS.items()]


def public_check(audit, finding):
    """Summarize results without forwarding any verifier evidence objects."""
    observations = {o.id: o for o in audit.model.observations}
    requests = []
    for unknown in finding.unknowns:
        if unknown.reason in {"unenumerated_source", "disputed_semantics"}:
            for item in sorted(set(unknown.scope) & observations.keys()):
                requests.append({"question": f"Review the modeled semantics of observation {item}. "
                                             "Reply 'confirmed' to accept them, or describe the blocker.",
                                 "role": "partner_steward"})
        elif unknown.reason == "ambiguous_objective":
            requests.append({"question": "Confirm the reviewed objective and success criteria.",
                             "role": "service_owner"})
    return {"verdict": finding.verdict, "scope": finding.scope,
            "unknown_reasons": sorted({item.reason for item in finding.unknowns}),
            "clarification_requests": requests}


def run_tool(audit, call, context):
    if call.name not in TOOLS:
        raise HTTPException(422, "Unknown tool.")
    args = TOOLS[call.name][0].model_validate(call.args)
    match call.name:
        case "inspect_inventory":
            return {"observations": context["observations"]}
        case "read_policy":
            for span in context["contract"]["policy"]:
                if span["id"] == args.span_id:
                    return {"span": span}
            raise HTTPException(422, "Unknown policy span.")
        case "ask_clarification":
            question = audit.ask(args.question, args.role)
            return {"clarification_id": question["id"], "status": "open"}
        case "run_checker":
            allowed = set(audit.scope)
            scope = sorted(allowed if args.scope is None else set(args.scope))
            if set(scope) - allowed:
                raise HTTPException(422, "Checker scope must use authorized inventory IDs.")
            return public_check(audit, audit.verify(scope))
        case "list_candidate_catalog":
            return {"candidates": context["candidate_catalog"]}
        case "propose_candidates":
            audit.propose(args.ids, args.rationale)
            return {"candidate_ids": audit.data["proposal"]["candidate_ids"], "status": "proposed"}
        case "search_repairs":
            report = audit.repairs()
            ordered = [*report.minimal, *report.pareto, *report.sufficient_found]
            candidate_sets = list(dict.fromkeys(tuple(sorted(item.candidates)) for item in ordered if item.sufficient))
            return {"verdict": report.verdict, "candidate_sets": [list(ids) for ids in candidate_sets],
                    "optimality": report.optimality,
                    "eligibility": [{"candidate_id": entry.candidate_id, "eligible": entry.eligible,
                                     "rejection": entry.rejection} for entry in report.eligibility]}
        case "rehearse":
            result = audit.rehearse(args.ids)
            return {"before_verdict": result.before_verdict, "after_verdict": result.after_verdict,
                    "passed": result.passed, "failures": [item.detail for item in result.failures]}
        case "request_approval":
            audit.request_approval()
            return {"status": "requested"}


def record_step(audit, run, call, result, input_digest, attempt, status, elapsed_ms):
    ref = audit.store.artifact({"step": call.name, "output": result})
    audit.data["checkpoints"].append({"step": call.name, "status": status, "input_digest": input_digest,
                                      "attempt": attempt, "output_ref": ref, "at": now()})
    audit.log("tool_checkpoint", "Persisted the investigator tool outcome.",
              step=call.name, status=status, attempt=attempt, input_digest=input_digest, output_ref=ref,
              elapsed_ms=elapsed_ms, revision=audit.model.revision)
    if status != "retry":
        run["history"].append({"call": call.model_dump(mode="json"), "result": result})
        run["pending"] = None


def advance(audit, run, context):
    pending = run["pending"]
    call = Call.model_validate(pending["call"])
    input_digest = digest({"call": call.model_dump(mode="json"), "bundle": audit.bundle_digest,
                           "observation_context": context})
    if pending.get("last_input") == input_digest:
        return False
    pending.update(last_input=input_digest, attempt=pending["attempt"] + 1)
    start = perf_counter()
    try:
        result = run_tool(audit, call, context)
    except (HTTPException, ValidationError) as exc:
        result = {"error": exc.detail if isinstance(exc, HTTPException) else "Invalid tool arguments."}
        status = "failed"
    else:
        uncertain = "UNKNOWN" in (result.get("after_verdict"), result.get("verdict"))
        timed_out = any(spec in audit.unavailable for spec in (
            {*audit.scope, *call.args.get("ids", [])} if call.name == "rehearse"
            else set(result.get("scope", audit.scope))
        ))
        status = "retry" if uncertain and timed_out and not result.get("clarification_requests") else "accepted"
    record_step(audit, run, call, result, input_digest, pending["attempt"], status,
                round((perf_counter() - start) * 1000, 3))
    if call.name == "request_approval" and status == "accepted":
        run["finished"] = True
    return status != "retry" and audit.open_question() is None


def investigator_context(audit):
    context = agent_view(audit.model)
    context["observations"] = [o for o in context["observations"] if "investigator" in o["allowed_roles"]]
    return context


def investigate(store, audit_id, actor, route, recordings, *, record=False):
    # Persist a provider turn before its tool executes. The tool mutation and
    # checkpoint then commit together in a second transaction.
    provider = None
    for _ in range(48):
        with store.transaction(write=True) as conn:
            data = store.read(conn, audit_id)
            if data is None:
                raise HTTPException(404, "Audit not found.")
            audit = Audit(data, store, actor)
            run = data["run"]
            terminal = data["state"] in {"released", "withdrawn", "closed_no_repair", "awaiting_release_approval"}
            if terminal or audit.open_question():
                return data
            route_key = [route.mode, route.model]
            if not run or run["route"] != route_key:
                audit.active()
                data.update(mode=route.mode, mode_detail=route.detail)
                run = {"route": route_key, "history": [], "pending": None, "finished": False}
                data["run"] = run
                audit.freeze()
                audit.state("investigating", "Started the investigator tool loop.")
            if run["finished"]:
                return data
            context = investigator_context(audit)
            if run["pending"]:
                continuing = advance(audit, run, context)
                store.save(conn, data)
                if record:
                    save_recording(recordings, audit.model.fixture_id, run["history"])
                if not continuing or run["finished"]:
                    return data
            else:
                try:
                    if provider is None:
                        provider = route.open(audit.model.fixture_id, recordings)
                    call = provider.turn(context, run["history"], tool_declarations())
                except (ProviderError, ValidationError) as exc:
                    raise HTTPException(503, str(exc) if isinstance(exc, ProviderError) else "Invalid provider turn.") from None
                if call is None:
                    run["finished"] = True
                else:
                    run["pending"] = {"call": call.model_dump(mode="json"), "attempt": 0}
                store.save(conn, data)
                if run["finished"]:
                    return data
    return data
