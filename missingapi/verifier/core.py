from collections import defaultdict
from time import perf_counter

from ..contract import (ClassFinding, Finding, InfeasibleWorld, UnknownItem, Witness,
                        agent_scope, canonical_json, digest, reviewer_only)
from .smt import cross_check


def admitted(rule, truth):
    if rule.op == "count_eq":
        return sum(v == rule.match for k, v in truth.items() if k.startswith(rule.field)) == rule.value
    if rule.field not in truth:
        return False
    value = truth[rule.field]
    if rule.op == "eq":
        return value == rule.value
    if rule.op == "ne":
        return value != rule.value
    if rule.op == "in":
        return value in rule.value
    return value not in rule.value


def common(worlds):
    return set.intersection(*(set(w.valid_actions) for w in worlds))


def witness(worlds, observation):
    members = sorted(worlds, key=lambda w: canonical_json(
        [sorted(w.valid_actions), w.obs, w.truth, w.label]))
    for world in members.copy():
        remaining = [w for w in members if w is not world]
        if remaining and not common(remaining):
            members = remaining
    checks = [bool(common(members[:i] + members[i+1:])) for i in range(len(members))]
    return Witness(world_ids=[w.id for w in members], observation=observation,
                   valid_actions={w.id: sorted(w.valid_actions) for w in members},
                   minimality="inclusion_minimal" if all(checks) else "not_verified",
                   deletions_checked=len(checks))


def verify(model, scope=None, unavailable=()):
    start = perf_counter()
    declared = {a.id for a in model.contract.actions}
    if len(declared) != len(model.contract.actions):
        raise ValueError("the decision contract declares an action more than once")
    for world in model.worlds:
        # FrozenModel rejects these on load; this also covers a model built without validation.
        if set(world.valid_actions) - declared:
            raise ValueError(f"world {world.id!r} lists actions outside the decision contract")
    # Default: what the agent's role may call. The service, repair search and offline bundles share this default.
    scope = sorted(set(scope if scope is not None else agent_scope(model)))
    what_if = reviewer_only(model, scope)
    unavailable = sorted(set(unavailable))
    unknowns = []

    def issue(reason, ids, detail, request=None):
        unknowns.append(UnknownItem(reason=reason, scope=ids, detail=detail,
                                    clarification_request=request))

    if model.contract.success_criteria == "ambiguous":
        issue("ambiguous_objective", ["contract"], "The success criteria need clarification.")
    known = {c.id for c in model.candidates}
    for obs in model.observations:
        known.add(obs.id)
        if obs.id in scope:
            if not obs.enumerated:
                issue("unenumerated_source", [obs.id], "Possible results are undocumented.",
                      f"Which results can {obs.label} return?")
            if obs.disputed:
                issue("disputed_semantics", [obs.id], "The interpretation is disputed.",
                      f"Can {obs.provider} confirm what each result from {obs.label} means?")
    for key in scope:
        if key not in known:
            issue("incomplete_model", [key], "The query is missing from the catalog.")
        if key in unavailable:
            issue("unavailable_evidence", [key], "The query is unavailable at runtime.")

    groups = defaultdict(list)
    feasible, infeasible = [], []
    count = 0
    for world in model.worlds:
        missing = sorted(set(scope) - world.obs.keys())
        if missing:
            issue("incomplete_model", [world.id, *missing], "The world lacks these results.")
        failed = [r.id for r in model.admissibility if not admitted(r, world.truth)]
        if failed:
            issue("inadmissible_world", [world.id], "Failed rules: " + ", ".join(failed))
            continue
        count += 1
        if not world.valid_actions:
            infeasible.append(InfeasibleWorld(world_id=world.id, reason="No action succeeds."))
        elif not missing:
            feasible.append(world)
            groups[canonical_json({k: world.obs[k] for k in scope})].append(world)
    if not count:
        issue("empty_domain", ["contract"], "There are no admissible situations.")
    classes, witnesses, policy = [], [], {}
    for key, members in sorted(groups.items()):
        obs = {k: members[0].obs[k] for k in scope}
        cid = digest(obs)
        actions = sorted(common(members))
        classes.append(ClassFinding(class_id=cid, observation=obs, common_actions=actions,
                                    world_ids=sorted(w.id for w in members),
                                    status="covered" if actions else "gap"))
        if actions:
            policy[cid] = actions[0]
        else:
            witnesses.append(witness(members, obs))
    check = cross_check(feasible, scope, not witnesses)
    if check.agrees is False:
        issue("solver_disagreement", scope, check.detail)
    blockers = sum(item.reason != "inadmissible_world" for item in unknowns)
    if blockers:
        verdict = "UNKNOWN"
        issues = "issue prevents" if blockers == 1 else "issues prevent"
        headline = f"{blockers} {issues} the verifier from settling this decision."
    elif infeasible:
        verdict = "TASK_INFEASIBLE"
        situations = "situation" if len(infeasible) == 1 else "situations"
        headline = f"No action succeeds in {len(infeasible)} {situations}."
    elif witnesses:
        verdict = "INFORMATION_GAP"
        size = len(witnesses[0].world_ids)
        headline = f"The agent's tools return the same results in {size} situations that need different actions."
    else:
        verdict = "SUFFICIENT"
        situations = "situation" if count == 1 else "situations"
        headline = f"The agent's tools identify a successful action in {count} reviewed {situations}."
    if what_if:
        headline = f"Reviewer what-if, not the agent's view (adds {', '.join(what_if)}): {headline}"
    return Finding(model_digest=digest(model), fixture_id=model.fixture_id, revision=model.revision,
                   scope=scope, unavailable=unavailable, verdict=verdict, headline=headline,
                   unknowns=unknowns, infeasible=infeasible, classes=classes, witnesses=witnesses,
                   policy=policy if not witnesses and verdict != "UNKNOWN" else None,
                   cross_check=check, worlds_considered=count, elapsed_ms=(perf_counter()-start)*1000,
                   reviewer_only=what_if)
