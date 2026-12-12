"""Typed tools and durable investigator loop."""
from time import perf_counter
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..api.audit import Audit, event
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
    assumption_id: Text | None = None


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
    return {"verdict": finding.verdict, "headline": audit.redact_world_ids(finding.headline), "scope": finding.scope,
            "unknown_reasons": sorted({item.reason for item in finding.unknowns}),
            "clarification_requests": requests}


def run_tool(audit, call, context):
    if call.name not in TOOLS:
        raise HTTPException(422, "Unknown tool.")
    args = TOOLS[call.name][0].model_validate(call.args)
    match call.name:
        case "inspect_inventory":
            return {"observations": context["observations"],
                    "outside_inventory": sum(not o.in_inventory for o in audit.model.observations)}
        case "read_policy":
            for span in context["contract"]["policy"]:
                if span["id"] == args.span_id:
                    return {"span": span}
            raise HTTPException(422, "Unknown policy span.")
        case "ask_clarification":
            question = audit.ask(args.question, args.role, args.assumption_id)
            return {"clarification_id": question["id"], "status": "open", "question": question["question"],
                    "assumption_id": question["assumption_id"], "options": question["options"]}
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
            return {"candidate_ids": audit.data["proposal"]["candidate_ids"], "status": "proposed",
                    "rationale": args.rationale}
        case "search_repairs":
            report = audit.repairs()
            ordered = [*report.minimal, *report.pareto, *report.sufficient_found]
            candidate_sets = list(dict.fromkeys(tuple(sorted(item.candidates)) for item in ordered if item.sufficient))
            return {"verdict": report.verdict, "headline": audit.redact_world_ids(report.headline), "min_cost": report.min_cost,
                    "candidate_sets": [list(ids) for ids in candidate_sets],
                    "optimality": report.optimality,
                    "eligibility": [{"candidate_id": entry.candidate_id, "eligible": entry.eligible,
                                     "rejection": entry.rejection, "reason": entry.reason} for entry in report.eligibility]}
        case "rehearse":
            result = audit.rehearse(args.ids)
            return {"before_verdict": result.before_verdict, "after_verdict": result.after_verdict,
                    "passed": result.passed, "failures": [item.detail for item in result.failures]}
        case "request_approval":
            audit.request_approval()
            return {"status": "requested", "summary": args.summary}


def investigator_actor(mode, model):
    return f"Investigator ({mode.title()}, {model or 'no model'})"


def tool_summary(name, result):
    if "error" in result:
        return str(result["error"])
    match name:
        case "inspect_inventory":
            count = len(result["observations"])
            outside = result["outside_inventory"]
            return f"Listed {count} lookups the agent may use; {outside} licensed lookup(s) outside its inventory."
        case "read_policy":
            return f'{result["span"]["id"]}: {result["span"]["text"]}'
        case "ask_clarification":
            return result["question"]
        case "run_checker":
            return result["headline"]
        case "list_candidate_catalog":
            return f'{len(result["candidates"])} candidate partner queries in the catalog.'
        case "search_repairs":
            headline = result["headline"]
            if result["candidate_sets"] and result["min_cost"] is not None:
                ids = ", ".join(result["candidate_sets"][0])
                return f'{headline} Cheapest set: {ids} (cost {result["min_cost"]:g}).'
            return headline
        case "propose_candidates":
            return f'Proposed {", ".join(result["candidate_ids"])}. {result["rationale"]}'
        case "rehearse":
            return "Rehearsal passed." if result["passed"] else "Rehearsal failed. " + " ".join(result["failures"])
        case "request_approval":
            return result["summary"]


def record_step(audit, run, call, result, input_digest, attempt, status, elapsed_ms):
    ref = audit.store.artifact({"step": call.name, "output": result})
    audit.data["checkpoints"].append({"step": call.name, "status": status, "input_digest": input_digest,
                                      "attempt": attempt, "output_ref": ref, "at": now()})
    fields = TOOLS[call.name][0].model_fields if call.name in TOOLS else {}
    inputs = {name: value for name, value in call.args.items() if name in fields} if "error" not in result else {}
    audit.log("tool:" + (call.name if call.name in TOOLS else "unknown"), tool_summary(call.name, result),
              input=inputs, output=result, elapsed_ms=elapsed_ms)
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
        timed_out = any(spec in audit.fault_unavailable for spec in (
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


TERMINAL = {"released", "withdrawn", "closed_no_repair", "awaiting_release_approval"}


def current_run(store, conn, audit_id, token):
    data = store.read(conn, audit_id)
    if data is not None and (data.get("run_control") or {}).get("token") == token:
        return data
    return None


def investigate(store, audit_id, token, choose_route, recordings, *, record=False):
    def attempt_log(step, input_digest, attempt, code, status, detail):
        with store.transaction(write=True) as conn:
            data = current_run(store, conn, audit_id, token)
            if data is None:
                raise ProviderError("Investigation was superseded.")
            output = {"attempt": attempt, "status_code": code, "status": status, "detail": detail}
            ref = store.artifact(output)
            data["checkpoints"].append({"step": step, "status": status, "input_digest": input_digest,
                                        "attempt": attempt, "status_code": code, "output_ref": ref, "at": now()})
            data["run_control"]["step"] = step
            event(data, investigator_actor(data["mode"], data.get("mode_model")), step,
                  f"Gemini attempt {attempt}: {detail}.", **output)
            store.save(conn, data)

    with store.transaction(write=True) as conn:
        data = current_run(store, conn, audit_id, token)
        if not data:
            return
        fixture_id = data["model"]["fixture_id"]
        requested = data["run_control"]["requested"]

    route = choose_route(fixture_id, requested, attempt_log)
    with store.transaction(write=True) as conn:
        data = current_run(store, conn, audit_id, token)
        if not data:
            return
        data.update(mode=route.mode, mode_model=route.model, mode_detail=route.detail)
        store.save(conn, data)
    if not route.available:
        raise ProviderError(route.detail)

    actor = investigator_actor(route.mode, route.model)
    provider = route.open(fixture_id, recordings, attempt_log)
    route_key = [route.mode, route.model]
    if route.mode == "replay":
        route_key.append(provider.identity)
    for _ in range(48):
        with store.transaction(write=True) as conn:
            data = current_run(store, conn, audit_id, token)
            if not data:
                return
            audit = Audit(data, store, actor)
            run = data["run"]
            if data["state"] in TERMINAL or audit.open_question():
                return
            if not run or run["route"] != route_key:
                run = {"route": route_key, "history": [], "pending": None, "finished": False}
                data["run"] = run
                audit.freeze()
                audit.state("investigating", "Started the investigator tool loop.")
            if run["finished"]:
                return
            if route.mode == "replay" and not provider.matches_answers(audit.model.contract.assumptions):
                route = choose_route(fixture_id, "simulated")
                provider = route.open(fixture_id, recordings)
                actor = investigator_actor(route.mode, route.model)
                route_key = run["route"] = [route.mode, route.model]
                data.update(mode=route.mode, mode_model=route.model, mode_detail=route.detail)
                event(data, actor, "replay_diverged",
                      "The clarification differs from the recording. Resuming with the scripted planner.")
            audit.actor = actor
            context = investigator_context(audit)
            if run["pending"]:
                data["run_control"]["step"] = run["pending"]["call"]["name"]
                continuing = advance(audit, run, context)
                if not continuing and not run["finished"]:
                    data["run_control"].update(status="paused", token=None)
                store.save(conn, data)
            else:
                data["run_control"]["step"] = "Waiting for provider"
                turn_input = digest([audit.bundle_digest, run])
                history = run["history"]
                store.save(conn, data)
                continuing = None
        if continuing is not None:
            completed = run["finished"] or data["state"] in TERMINAL
            if completed and record and route.mode == "live" and run["history"]:
                save_recording(recordings, fixture_id, data.get("fixture_revision", "r1"),
                               route.model, run["history"], "")
            if not continuing or completed:
                return
            continue
        call = provider.turn(context, history, tool_declarations())
        with store.transaction(write=True) as conn:
            data = current_run(store, conn, audit_id, token)
            if not data:
                return
            audit = Audit(data, store, actor)
            run = data["run"]
            if digest([audit.bundle_digest, run]) != turn_input:
                continue
            if stats := getattr(provider, "context_stats", None):
                audit.log("provider:context", "Measured investigator request before generation.",
                          before_bytes=stats["before_bytes"], after_bytes=stats["after_bytes"],
                          limit_bytes=stats["limit_bytes"], omitted_pairs=stats["omitted_pairs"])
            if call is None:
                run["finished"] = True
            else:
                run["pending"] = {"call": call.model_dump(mode="json"), "attempt": 0}
                data["run_control"]["step"] = call.name
            store.save(conn, data)
        if call is None:
            if record and route.mode == "live" and history:
                save_recording(recordings, fixture_id, data.get("fixture_revision", "r1"),
                               route.model, history, provider.last_text)
            return
    raise ProviderError("The investigation reached its tool-turn limit.")


def run_worker(store, audit_id, token, choose_route, recordings, *, record=False):
    error = None
    try:
        investigate(store, audit_id, token, choose_route, recordings, record=record)
    except ProviderError as exc:
        error = str(exc)
    except ValidationError:
        error = "The provider returned an invalid tool turn."
    except Exception:
        error = "The investigation stopped before completing the current step."
    with store.transaction(write=True) as conn:
        data = current_run(store, conn, audit_id, token)
        if data is None:
            return
        audit = Audit(data, store, investigator_actor(data["mode"], data.get("mode_model")))
        pending = (data["run"] or {}).get("pending")
        status = "failed" if error else "paused" if audit.open_question() or pending else "finished"
        data["run_control"].update(status=status, error=error, token=None)
        history = (data["run"] or {}).get("history", [])
        if status == "finished" and history:
            data["run_control"]["step"] = history[-1]["call"]["name"]
        if error:
            audit.log("investigation_failed", error)
        store.save(conn, data)
