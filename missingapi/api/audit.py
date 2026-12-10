"""Audit state transitions shared by HTTP endpoints and investigator tools."""
import re
from uuid import uuid4

from fastapi import HTTPException

from .. import fixtures, sandbox, verifier
from ..contract import FrozenModel, digest
from ..store import now


def empty_proposal():
    return {"status": "none", "candidate_ids": [], "reason": "", "contract_draft": None}


def new_audit(model, route, actor):
    data = {
        "audit_id": uuid4().hex, "model": model.model_dump(mode="json"), "revision": 1,
        "mode": route.mode, "mode_detail": route.detail, "state": "draft",
        "proposal": empty_proposal(), "finding": None, "findings": [], "repair": None, "rehearsal": None,
        "approvals": [], "release": None, "faults": {}, "clarifications": [],
        "checkpoints": [], "timeline": [], "run": None, "fixture_revision": model.revision,
        "mode_model": route.model,
    }
    event(data, actor, "created", "Created the audit draft.")
    return data


def event(data, actor, kind, summary, **detail):
    timeline = data["timeline"]
    timeline.append({"seq": len(timeline) + 1, "actor": actor, "at": now(), "kind": kind,
                     "summary": summary, "detail": detail, "mode": data["mode"]})


def transition(data, actor, state, summary):
    if data["state"] != state:
        data["state"] = state
        event(data, actor, state, summary)


def require_revision(data, expected):
    if data["revision"] != expected:
        raise HTTPException(409, "Audit revision has changed.")


class Audit:
    def __init__(self, data, store, actor):
        self.data = data
        self.model = FrozenModel.model_validate(data["model"])
        self.store = store
        self.actor = actor

    def log(self, kind, summary, **detail):
        event(self.data, self.actor, kind, summary, **detail)

    def state(self, state, summary):
        transition(self.data, self.actor, state, summary)

    @property
    def scope(self):
        return sorted(o.id for o in self.model.observations if o.in_inventory and "investigator" in o.allowed_roles)

    def assumption_blocks(self):
        assumptions = {a.id: a for a in self.model.contract.assumptions if a.status != "approved"}
        blocked = {}
        for candidate in self.model.candidates:
            required = set(re.findall(r"\bAS-\d+\b", candidate.derivation)) & assumptions.keys()
            if required:
                blocked[candidate.id] = [assumptions[aid] for aid in sorted(required)]
        return blocked

    @staticmethod
    def assumption_reason(assumption):
        if assumption.status == "rejected":
            return f"Partner did not confirm the status mapping ({assumption.id})"
        return f"Awaiting confirmation of the status mapping ({assumption.id})"

    @property
    def unavailable(self):
        return sorted(set(self.fault_unavailable) | self.assumption_blocks().keys())

    @property
    def fault_unavailable(self):
        faults = self.data["faults"]
        return sorted(spec.id for spec in [*self.model.observations, *self.model.candidates]
                      if faults.get(spec.id) == "timeout" or faults.get(spec.source) == "timeout"
                      or faults.get(spec.provider) == "timeout")

    @property
    def bundle_digest(self):
        return digest({
            "model_digest": digest(self.model),
            "inventory": {o.id: o.in_inventory for o in self.model.observations},
            "unavailable": self.unavailable,
            "contract_revision": self.model.contract.revision,
            "candidate_ids": sorted(self.data["proposal"]["candidate_ids"]),
        })

    def invalidate(self, reason):
        for approval in self.data["approvals"]:
            if approval["valid"]:
                approval.update(valid=False, invalid_reason=reason)
        self.data["release"] = None

    def revise(self, reason, *, contract=False, resume=False):
        self.data["revision"] += 1
        self.model.revision = f"r{self.data['revision']}"
        if contract:
            self.model.contract.revision = f"c{self.data['revision']}"
        self.data["model"] = self.model.model_dump(mode="json")
        self.invalidate(reason)
        if not resume:
            self.data["run"] = None
            for clarification in self.data["clarifications"]:
                if clarification["status"] == "open":
                    clarification.update(status="answered", answer="Superseded by a newer audit revision.")
        self.data.update(finding=None, repair=None, rehearsal=None)
        if self.data["proposal"]["candidate_ids"]:
            self.data["proposal"].update(status="proposed", contract_draft=None)
        self.state("awaiting_domain_review", reason)

    def freeze(self):
        if self.data["state"] == "draft":
            self.state("awaiting_domain_review", "Review the decision contract and inventory.")
        if self.data["state"] == "awaiting_domain_review":
            self.store.artifact(self.model.model_dump(mode="json"))
            self.state("frozen", "Froze the current model and observation inventory.")

    def active(self):
        if self.data["state"] in {"withdrawn", "released", "closed_no_repair"}:
            raise HTTPException(409, "Audit is closed. Revise its inputs before continuing.")

    def verify(self, scope=None):
        self.freeze()
        current_scope = self.scope if scope is None else scope
        finding = verifier.verify(self.model, scope=current_scope, unavailable=self.unavailable)
        value = finding.model_dump(mode="json")
        ref = self.store.artifact(value)
        self.data["findings"].append(value)
        self.log("checker", "Checked the frozen observation scope.", verdict=finding.verdict, artifact_ref=ref)
        if current_scope != self.scope:
            return finding
        self.data["finding"] = value
        if finding.verdict == "SUFFICIENT" and self.data["state"] != "released":
            if self.data["proposal"]["candidate_ids"]:
                self.data["proposal"].update(status="withdrawn", contract_draft=None,
                                             reason="The existing lookup settles the decision.")
                self.invalidate("The existing lookup settles the decision.")
            self.state("withdrawn", "The existing lookup settles the decision.")
        elif self.data["state"] not in {"released", "withdrawn", "closed_no_repair",
                                        "rehearsed", "awaiting_release_approval"}:
            if finding.verdict == "UNKNOWN":
                self.state("investigating", "Resolve outstanding evidence before certifying a result.")
            else:
                self.state("verified", "Stored the verifier's finding for the frozen model.")
        return finding

    def refresh_finding(self):
        finding = self.data["finding"]
        if finding is None or finding["unavailable"] != self.unavailable:
            self.verify()

    def repairs(self):
        self.refresh_finding()
        repair = verifier.search_repairs(self.model, base_scope=self.scope, unavailable=self.unavailable)
        blocked = self.assumption_blocks()
        for entry in repair.eligibility:
            if entry.rejection == "source_unavailable" and entry.candidate_id in blocked:
                entry.reason = self.assumption_reason(blocked[entry.candidate_id][0])
        self.data["repair"] = repair.model_dump(mode="json")
        ref = self.store.artifact(self.data["repair"])
        self.log("repair_search", "Compared candidate subsets in the verifier.", verdict=repair.verdict, artifact_ref=ref)
        if repair.verdict == "NO_PERMITTED_REPAIR" and repair.search.complete:
            if any(c.permitted and c.id in self.fault_unavailable for c in self.model.candidates):
                self.state("investigating", "A permitted candidate source is unavailable. Restore it before closing.")
            elif any(a.status == "unresolved" for items in blocked.values() for a in items):
                self.state("investigating", "A partner assumption needs confirmation before closing.")
            elif self.data["state"] not in {"withdrawn", "released"}:
                self.state("closed_no_repair", "The reviewed catalog has no permitted repair.")
        if self.model.contract.success_criteria == "ambiguous":
            self.state("investigating", "The service owner must resolve the ambiguous success criteria.")
        return repair

    def candidates(self, ids):
        choices = {candidate.id: candidate for candidate in self.model.candidates}
        if not ids or set(ids) - choices.keys():
            raise HTTPException(422, "Select candidate IDs from the audit catalog.")
        return [choices[cid] for cid in sorted(set(ids))]

    def propose(self, ids, rationale):
        candidates = self.candidates(ids)
        blocked = self.assumption_blocks()
        for candidate in candidates:
            if candidate.id in blocked:
                raise HTTPException(409, self.assumption_reason(blocked[candidate.id][0]))
        self.active()
        self.freeze()
        selected = [candidate.id for candidate in candidates]
        proposal = self.data["proposal"]
        if proposal["candidate_ids"] == selected and proposal["status"] in {"proposed", "approved"}:
            return
        self.invalidate("Selected candidates changed or were restaged.")
        self.data["rehearsal"] = None
        self.data["proposal"] = {"status": "proposed", "candidate_ids": selected, "reason": rationale,
                                 "contract_draft": None}
        self.state("investigating", "Staged a proposal for verification and rehearsal.")
        self.log("proposal", "Staged catalog candidates.", candidate_ids=selected)

    def rehearse(self, ids):
        candidates = self.candidates(ids)
        self.active()
        selected = [c.id for c in candidates]
        if selected != self.data["proposal"]["candidate_ids"] or self.data["proposal"]["status"] == "denied":
            self.propose(selected, "Selected for sandbox rehearsal.")
        self.refresh_finding()
        rejected_by_search = {entry["candidate_id"] for entry in (self.data["repair"] or {}).get("eligibility", [])
                              if not entry["eligible"] and entry["rejection"] != "source_unavailable"}
        ineligible = {c.id for c in candidates if not c.permitted or not c.source_available or c.encodes_answer
                      or (set(c.derivable_from_existing) and set(c.derivable_from_existing) <= set(self.scope))}
        result = sandbox.rehearse(self.model, self.scope, candidates, self.unavailable, ineligible | rejected_by_search)
        self.data["rehearsal"] = result.model_dump(mode="json")
        if self.data["proposal"]["status"] != "withdrawn":
            self.data["proposal"]["contract_draft"] = result.contract_draft.model_dump(mode="json")
        ref = self.store.artifact(self.data["rehearsal"])
        self.log("rehearsal", "Compared sandbox observations with the frozen model.", passed=result.passed,
                 after_verdict=result.after_verdict, artifact_ref=ref)
        if self.data["state"] != "withdrawn":
            if result.passed:
                if self.data["state"] != "awaiting_release_approval":
                    self.state("rehearsed", "The proposal passed the synthetic rehearsal.")
            else:
                self.invalidate("The sandbox rehearsal did not pass.")
                self.state("investigating", "Resolve the failed or unavailable rehearsal evidence.")
        return result

    def request_approval(self):
        if self.open_question():
            raise HTTPException(409, "Resolve the open clarification before requesting approval.")
        if not (self.data["rehearsal"] or {}).get("passed") or self.data["proposal"]["status"] not in {"proposed", "approved"}:
            raise HTTPException(409, "A passing rehearsal of the staged proposal is required.")
        self.state("awaiting_release_approval", "Requested service owner and partner steward approval.")

    def ask(self, question, role, assumption_id=None):
        if assumption_id:
            assumption = next((a for a in self.model.contract.assumptions if a.id == assumption_id), None)
            if not assumption or assumption.status != "unresolved" or assumption.owner_role != role:
                raise HTTPException(422, "Ask the owning role about an unresolved assumption.")
            question = f"Can you confirm this source rule? {assumption.text}"
        clarification = {"id": uuid4().hex, "question": question, "asked_by": self.actor, "addressed_to_role": role,
                         "assumption_id": assumption_id, "options": ["Confirmed", "Not confirmed"] if assumption_id else [],
                         "status": "open", "answer": None, "at": now()}
        self.data["clarifications"].append(clarification)
        self.state("investigating", "Paused for an authorized clarification.")
        self.log("clarification_requested", "Requested clarification from a domain reviewer.", role=role)
        return clarification

    def open_question(self):
        return next((q for q in self.data["clarifications"] if q["status"] == "open"), None)

    def next_action(self):
        data = self.data
        question = self.open_question()
        if question and data["state"] == "investigating":
            return {"id": "answer_clarification", "label": "Answer the partner question" if
                    question["addressed_to_role"] == "partner_steward" else "Answer the domain question",
                    "role": question["addressed_to_role"], "hint": question["question"]}
        if data["state"] == "awaiting_release_approval":
            approved = {a["role"] for a in data["approvals"] if a["valid"] and a["decision"] == "approve"
                        and a["bundle_digest"] == self.bundle_digest}
            for role in ("service_owner", "partner_steward"):
                if role not in approved:
                    return {"id": "approve", "label": "Approve the change request", "role": role,
                            "hint": "Review the rehearsal and approve this exact bundle."}
            return {"id": "release", "label": "Release", "role": "service_owner",
                    "hint": "Both owners approved the current bundle."}
        if data["state"] == "investigating" and self.model.contract.success_criteria == "ambiguous":
            return {"id": "review_contract", "label": "Review the decision contract", "role": "service_owner",
                    "hint": "Resolve the ambiguous success criteria before verifying the decision."}
        if data["state"] == "investigating" and self.fault_unavailable:
            return {"id": "recover", "label": "Recover the unavailable source", "role": "qa",
                    "hint": "Resume evidence collection after restoring the source."}
        unresolved = (data["finding"] or {}).get("unknowns", [])
        if data["state"] == "investigating" and (data["run"] or {}).get("finished") and unresolved:
            return {"id": "review_inventory", "label": "Review the unresolved evidence", "role": "service_owner",
                    "hint": "Review the checker blockers and revise the affected inputs."}
        actions = {
            "draft": ("investigate", "Run the investigation", "investigator", "Freeze the reviewed fixture and check existing evidence."),
            "awaiting_domain_review": ("review_contract", "Review the decision contract", "service_owner", "Confirm the inventory and assumptions."),
            "frozen": ("investigate", "Run the investigation", "investigator", "Check the frozen model."),
            "investigating": ("investigate", "Resume the investigation", "investigator", "Continue collecting evidence."),
            "verified": ("compare_repairs", "Review the repair", "investigator", "Compare permitted candidate observations."),
            "rehearsed": ("approve", "Review the repair", "service_owner", "Review the sandbox results before approval."),
            "released": ("report", "View the release report", "service_owner", "Review the change-request receipt."),
            "withdrawn": ("report", "View the existing lookup finding", "service_owner", "The authorized inventory settles the decision."),
            "closed_no_repair": ("report", "View the no-repair report", "service_owner", "Review the scoped catalog finding."),
        }
        action_id, label, role, hint = actions[data["state"]]
        return {"id": action_id, "label": label, "role": role, "hint": hint}

    def presented_unknowns(self, unknowns):
        hidden = {world.id for world in self.model.worlds}
        return [{**item, "scope": [entry for entry in item["scope"] if entry not in hidden]}
                for item in unknowns]

    def presented_finding(self, finding, reviewer):
        if finding is None or reviewer:
            return finding
        return {**finding, "unknowns": self.presented_unknowns(finding["unknowns"]),
                "classes": [{**item, "world_ids": []} for item in finding["classes"]],
                "witnesses": [{**item, "world_ids": [], "valid_actions": {}} for item in finding["witnesses"]],
                "infeasible": []}

    def presented_repair(self, repair, reviewer):
        if repair is None or reviewer:
            return repair
        return {**repair, "unknowns": self.presented_unknowns(repair["unknowns"])}

    def presented_rehearsal(self, rehearsal, reviewer):
        if rehearsal is None or reviewer:
            return rehearsal
        aliases = {world.id: f"Case {index}" for index, world in enumerate(self.model.worlds, 1)}
        return {**rehearsal, "trace": [{**row, "world_id": aliases[row["world_id"]]} for row in rehearsal["trace"]]}

    def view(self, reviewer=False):
        data = self.data
        eligibility = {e["candidate_id"]: e for e in (data["repair"] or {}).get("eligibility", [])}
        model = self.model
        unavailable = self.unavailable
        inventory = []
        for item in model.observations:
            reason = None
            if not item.in_inventory:
                reason = "Outside the current inventory."
            elif item.disputed or not item.enumerated:
                reason = "Source semantics require clarification."
            elif item.id in unavailable:
                reason = "Source is unavailable."
            elif "investigator" not in item.allowed_roles:
                reason = "Investigator role is outside the allowed source scope."
            inventory.append({**item.model_dump(mode="json"), "usable": reason is None, "unusable_reason": reason})
        return {**data, "fixture_id": model.fixture_id, "title": model.title, "summary": model.summary,
                "synthetic": model.synthetic, "contract": model.contract, "inventory": inventory,
                "run": data.get("run_control") or {"status": "idle"},
                "finding": self.presented_finding(data["finding"], reviewer),
                "repair": self.presented_repair(data["repair"], reviewer),
                "rehearsal": self.presented_rehearsal(data["rehearsal"], reviewer),
                "candidates": [{**c.model_dump(mode="json"), "eligibility": eligibility.get(c.id)}
                               for c in model.candidates],
                "unavailable": unavailable, "bundle_digest": self.bundle_digest, "next_action": self.next_action()}


def load_model(fixture_id):
    if fixture_id not in fixtures.list_fixtures():
        raise HTTPException(422, "Unknown fixture ID.")
    return fixtures.load(fixture_id)
