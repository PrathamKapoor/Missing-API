"""Reader-facing audit report derived from the current evidence."""
from ..agent import trueforge
from ..store import now

VERDICTS = {
    "SUFFICIENT": "Existing lookups are sufficient",
    "INFORMATION_GAP": "Information gap",
    "TASK_INFEASIBLE": "No compliant action succeeds in every reviewed situation",
    "UNKNOWN": "Evidence is inconclusive",
}


def decision_for(audit):
    data = audit.data
    state = data["state"]
    if state == "withdrawn":
        decision = data.get("withdrawal_reason", data["proposal"]["reason"] or "The existing lookup settles the decision.")
        if audit.superseded_release:
            decision += " " + audit.superseded_release["reason"]
        return decision
    if state == "closed_no_repair":
        return "Keep the current interface. The reviewed catalog has no permitted repair."
    if state == "released":
        return f'Released the reviewed change request {data["release"]["change_request_id"]}.'
    if (data["finding"] or {}).get("verdict") == "UNKNOWN" and audit.fault_unavailable:
        return "Hold the decision until the missing evidence is restored. " + audit.model.contract.fallback
    proposal = data["proposal"]
    if proposal["status"] == "denied":
        return "The reviewer declined the proposal. Revisit the evidence before staging a new change."
    chosen = [candidate for candidate in audit.model.candidates if candidate.id in proposal["candidate_ids"]]
    if len(chosen) == 1:
        candidate = chosen[0]
        if candidate.id == "cq_backup_confirmed":
            return f"Ask {candidate.provider} for one predicate: confirmed seat before 18:00."
        return f"Ask {candidate.provider} to provide the reviewed predicate “{candidate.label}”."
    if chosen:
        return "Review the proposed predicates: " + "; ".join(candidate.label for candidate in chosen) + "."
    if audit.open_question():
        return "Wait for the responsible reviewer to clarify the source before proposing a change."
    return "Continue the investigation before requesting an interface change."


def blocker_for(finding, repair):
    unknowns = finding.get("unknowns", [])
    if unknowns:
        return unknowns[0]["detail"]
    if finding.get("witnesses"):
        count = len(finding["witnesses"][0]["world_ids"])
        sentence = (f"The current lookups return the same results in {count} reviewed situations "
                    "that require different actions.")
        if repair:
            rejected = [item["reason"] for item in repair["eligibility"]
                        if item["reason"].startswith("Partner did not confirm")]
            if rejected:
                sentence += " " + rejected[0] + "."
        return sentence
    if finding.get("infeasible"):
        return finding["headline"]
    if finding.get("verdict") == "SUFFICIENT":
        return "The reviewed lookups settle the decision."
    return "The checker has yet to establish a blocker."


def report_for(audit):
    data = audit.data
    finding = data["finding"] or {}
    repair = data["repair"]
    action = audit.next_action()
    mode = data["mode"].title()
    if data.get("mode_model"):
        mode += f' ({data["mode_model"]})'
    elif data["mode"] == "simulated":
        mode += " (no model)"
    model = audit.model
    scope = finding.get("scope", audit.scope)
    proof = (f'{finding.get("worlds_considered", 0)} reviewed situations, {len(scope)} lookups in the agent’s '
             f"inventory, {len(model.candidates)} catalogued partner queries.")
    if repair:
        proof += " Search complete." if repair["search"]["complete"] else " Search incomplete."
        if repair["optimality"] == "verified" and repair["minimal"]:
            proof += " The cheapest claim applies among the authorized candidates tested."
    else:
        proof += " No repair search has been recorded."
    catalog_limit = ("The reviewed catalog is complete for this model. " if model.catalog_complete
                     else "The reviewed catalog is incomplete. ")
    catalog_limit += "The result says nothing about services outside the catalog."
    proof += " " + catalog_limit
    runtime = ("TrueForge runtime not used (importable)." if trueforge.health()["available"]
               else "TrueForge runtime not used (not installed)")
    limits = [runtime, f"Investigation mode: {mode}.", catalog_limit]
    if model.synthetic:
        limits.insert(0, "Synthetic fixture")
    return {"headline": finding.get("headline", "Investigation pending."),
            "verdict": VERDICTS[finding.get("verdict", "UNKNOWN")],
            "decision": decision_for(audit), "blocker": audit.redact_world_ids(blocker_for(finding, repair)),
            "superseded_release": audit.superseded_release,
            "proof_scope": proof, "next_owner_action": f'{action["role"].replace("_", " ").capitalize()}: {action["label"]}.',
            "replay_command": f'python -m missingapi.replay check missingapi-{data["audit_id"]}-bundle.json',
            "bundle_digest": audit.bundle_digest, "generated_at": now(), "mode": mode, "limits": limits}
