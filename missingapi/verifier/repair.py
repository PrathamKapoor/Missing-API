import re
from decimal import Decimal
from heapq import heappop, heappush
from itertools import combinations
from time import perf_counter

from ..contract import CandidateEligibility, RepairReport, SearchStats, SubsetResult, UnknownItem
from .core import verify


def rejection(candidate, base, unavailable):
    if candidate.id in unavailable:
        return "source_unavailable", "Source is unavailable at runtime."
    if not candidate.permitted:
        return "forbidden", candidate.permission_reason
    if not candidate.source_available:
        return "source_unavailable", "Provider source is unavailable."
    if candidate.encodes_answer:
        return "encodes_answer", "The query returns the decision itself."
    if candidate.derivable_from_existing and set(candidate.derivable_from_existing) <= set(base):
        return "derivable_from_existing", "Existing tools provide the inputs."
    return None, ""


def refused_by_partner(model):
    """Candidates whose derivation relies on an assumption the partner rejected; they will not start answering."""
    rejected = {a.id for a in model.contract.assumptions if a.status == "rejected"}
    return {c.id for c in model.candidates if rejected & set(re.findall(r"\bAS-\d+\b", c.derivation))}


def ordered_subsets(ids, costs):
    # Every child adds one nonnegative cost and is ordered after its parent.
    pending = [(costs[q], 1, (q,), i) for i, q in enumerate(ids)]
    from heapq import heapify
    heapify(pending)
    while pending:
        cost, size, subset, last = heappop(pending)
        yield cost, subset
        for i in range(last + 1, len(ids)):
            q = ids[i]
            heappush(pending, (cost + costs[q], size + 1, subset + (q,), i))


def search_repairs(model, base_scope=None, unavailable=(), budget=None):
    start = perf_counter()
    budget = budget or model.budget
    unavailable = set(unavailable)
    base = verify(model, base_scope, unavailable)
    catalog = {c.id: c for c in model.candidates}
    costs = {q: Decimal(str(c.cost.scalar)) if c.cost.scalar is not None else Decimal("Infinity")
             for q, c in catalog.items()}
    eligible, restricted, eligibility = [], [], []
    offline = []
    refused = refused_by_partner(model)
    truncated = False
    for q in sorted(catalog, key=lambda q: (costs[q], q)):
        code, reason = rejection(catalog[q], base.scope, unavailable)
        if code is None and len(eligible) >= budget.max_candidates:
            code, reason, truncated = "over_budget", "Candidate limit reached.", True
        if code is None:
            eligible.append(q)
        elif code == "source_unavailable" and q not in refused:
            candidate = catalog[q].model_copy(update={"source_available": True})
            if rejection(candidate, base.scope, ())[0] is None:
                offline.append(q)
        elif code in {"forbidden", "encodes_answer"} and catalog[q].source_available:
            restricted.append(q)
        eligibility.append(CandidateEligibility(candidate_id=q, eligible=code is None,
                                               rejection=code, reason=reason))
    total = 2 ** len(eligible) - 1
    evaluated = 0
    found, minimal, pareto, forbidden = [], [], [], []
    unknowns = list(base.unknowns)
    best = None
    optimality = "unresolved"
    complete = False
    if base.verdict == "UNKNOWN":
        verdict, headline = "UNKNOWN", base.headline
    elif not base.witnesses:
        verdict, optimality = "NOT_NEEDED", "not_applicable"
        headline = "Existing tools settle every feasible case; withdraw the new-interface request."
    else:
        next_cost = Decimal("Infinity")
        uncertain_cost = Decimal("Infinity")
        disagreement = False

        def evaluate(ids, restored=()):
            nonlocal disagreement
            finding = verify(model, set(base.scope).union(ids), unavailable.difference(restored))
            if finding.verdict == "UNKNOWN":
                for item in finding.unknowns:
                    if item not in unknowns:
                        unknowns.append(item)
                disagreement |= finding.cross_check.agrees is False
            return finding

        for cost, subset in ordered_subsets(sorted(eligible), costs):
            if evaluated >= budget.max_subsets or perf_counter()-start >= budget.max_seconds:
                next_cost = cost
                break
            finding = evaluate(subset)
            evaluated += 1
            if finding.verdict == "UNKNOWN":
                uncertain_cost = min(cost, uncertain_cost)
            elif not finding.witnesses:
                found.append(SubsetResult(candidates=list(subset), sufficient=True,
                                          cost=float(cost) if cost.is_finite() else None,
                                          cross_check_agrees=finding.cross_check.agrees))
            if disagreement:
                break
        complete = evaluated == total and not truncated
        if found:
            verdict, headline = "REPAIR_FOUND", "Additional permitted observations settle every feasible case."
            if all(costs[q].is_finite() for q in eligible):
                best = found[0].cost
                minimal = [s for s in found if s.cost == best]
                if not truncated and min(next_cost, uncertain_cost) > Decimal(str(best)):
                    optimality = "verified"
            else:
                def dimensions(s):
                    return tuple(sum(getattr(catalog[q].cost, field) for q in s.candidates)
                                 for field in ("fields_disclosed", "latency_ms"))
                scores = [dimensions(s) for s in found]
                pareto = [s for s, point in zip(found, scores) if not any(
                    a <= point[0] and b <= point[1] and (a, b) != point for a, b in scores)]
        elif complete and not any(u.reason != "inadmissible_world" for u in unknowns):
            # Additional eligible observations can only refine feasible classes.
            # Check offline combinations smallest first to name a sufficient set.
            dependency = None
            checks = 0
            for size in range(1, len(offline) + 1):
                for restored in combinations(sorted(offline), size):
                    if checks >= budget.max_subsets or perf_counter() - start >= budget.max_seconds:
                        unknowns.append(UnknownItem(scope=offline, reason="budget_exhausted",
                                                    detail="Unavailable-source checks reached a search limit."))
                        break
                    checks += 1
                    finding = evaluate([*eligible, *restored], restored)
                    if finding.verdict != "UNKNOWN" and not finding.witnesses:
                        dependency = restored
                        break
                    if disagreement:
                        break
                if dependency or disagreement or any(u.reason == "budget_exhausted" for u in unknowns):
                    break
            if dependency:
                names = ", ".join(dependency)
                verdict = "UNKNOWN"
                headline = "The repair depends on a source that is not answering."
                unknowns.append(UnknownItem(scope=list(dependency), reason="unavailable_evidence",
                                            detail=f"The repair requires unavailable evidence from {names}.",
                                            clarification_request=f"When will the source for {names} answer?"))
            elif any(u.reason != "inadmissible_world" for u in unknowns):
                verdict, headline = "UNKNOWN", "The search could not establish a permitted repair."
            elif model.catalog_complete:
                verdict, optimality = "NO_PERMITTED_REPAIR", "verified"
                headline = "No permitted repair settles the decision for this catalog."
            else:
                verdict = "UNKNOWN"
                headline = "The decision still needs a repair, and the catalog is incomplete."
                unknowns.append(UnknownItem(
                    scope=["catalog"],
                    reason="incomplete_model",
                    detail=("No permitted repair exists among the reviewed candidates, but the "
                            "catalog is incomplete, so a repair outside it cannot be ruled out."),
                    clarification_request="Can the data owner confirm whether the catalog is complete?",
                ))
        else:
            verdict, headline = "UNKNOWN", "The search could not establish a permitted repair."
        if not complete and not disagreement:
            unknowns.append(UnknownItem(scope=base.scope, reason="budget_exhausted",
                                        detail="The search reached a configured limit."))
        checks = 0
        pool = sorted(eligible + restricted)
        for size in range(1, len(pool)+1) if restricted else ():
            for subset in combinations(pool, size):
                if checks >= 64 or perf_counter()-start >= budget.max_seconds or disagreement:
                    break
                if not set(subset).intersection(restricted):
                    continue
                checks += 1
                finding = evaluate(subset)
                if finding.verdict != "UNKNOWN" and not finding.witnesses:
                    forbidden.append(list(subset))
            if forbidden or checks >= 64 or perf_counter()-start >= budget.max_seconds or disagreement:
                break
        if disagreement:
            verdict, optimality, headline = "UNKNOWN", "unresolved", "The verification methods disagree."
    if base.infeasible:
        headline += " No action succeeds in " + ", ".join(w.world_id for w in base.infeasible) + "."
    return RepairReport(model_digest=base.model_digest, base_scope=base.scope,
                        base_verdict=base.verdict, verdict=verdict, headline=headline,
                        eligibility=eligibility, minimal=minimal, min_cost=best, pareto=pareto,
                        optimality=optimality, sufficient_found=found, forbidden_would_suffice=forbidden,
                        catalog_complete=model.catalog_complete, unknowns=unknowns,
                        search=SearchStats(eligible_candidates=len(eligible), subsets_total=total,
                                           subsets_evaluated=evaluated, complete=complete,
                                           elapsed_ms=(perf_counter()-start)*1000, budget=budget))
