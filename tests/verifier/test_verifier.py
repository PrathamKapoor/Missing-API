from itertools import combinations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import pytest
from pydantic import ValidationError

from missingapi.contract import ActionSpec, SearchBudget, World
from missingapi.fixtures import load
from missingapi.replay import main
from missingapi.verifier import search_repairs, verify
from missingapi.verifier.canonical import permute


@pytest.fixture
def model():
    return load("airline-last-seat")


def test_airline(model):
    start = perf_counter()
    base = verify(model)
    report = search_repairs(model)
    elapsed = (perf_counter() - start) * 1000
    print(f"Airline verify + repairs: {elapsed:.1f} ms")
    assert elapsed < 5000
    assert base.verdict == "INFORMATION_GAP"
    assert len(base.witnesses[0].world_ids) == base.witnesses[0].deletions_checked == 2
    assert base.cross_check.agrees
    assert verify(model, base.scope + ["cq_any_booking"]).witnesses
    expanded = base.scope + ["nv_interline_lookup"]
    covered = verify(model, expanded)
    assert covered.verdict == "SUFFICIENT"
    assert all(covered.policy[c.class_id] in c.common_actions for c in covered.classes)
    assert search_repairs(model, expanded).verdict == "NOT_NEEDED"
    assert report.verdict == "REPAIR_FOUND"
    assert [s.candidates for s in report.minimal] == [["cq_backup_confirmed"]]
    assert report.min_cost == 3 and report.optimality == "verified"
    rejected = {e.candidate_id: e.rejection for e in report.eligibility}
    assert rejected["cq_full_reservation"] == "forbidden"
    assert rejected["cq_recommended_recipient"] == "encodes_answer"
    assert ["cq_full_reservation"] in report.forbidden_would_suffice


def test_mixed():
    model = load("airline-mixed-feasibility")
    f = verify(model)
    assert f.verdict == "TASK_INFEASIBLE" and f.witnesses
    assert [w.world_id for w in f.infeasible] == ["w-no-backup"]
    assert "w-no-backup" in search_repairs(model).headline
    assert verify(model, ["nv_interline_lookup"]).policy


def test_three_world_trap(model):
    model.worlds.pop()
    model.contract.actions = [ActionSpec(id=a, label=a) for a in "ABC"]
    for w, actions in zip(model.worlds, ("AB", "BC", "AC")):
        w.valid_actions = list(actions)
    assert all(set(a.valid_actions) & set(b.valid_actions) for a, b in combinations(model.worlds, 2))
    f = verify(model)
    assert f.verdict == "INFORMATION_GAP" and f.cross_check.result == "unsat"
    assert f.witnesses[0].minimality == "inclusion_minimal"
    assert f.witnesses[0].deletions_checked == len(f.witnesses[0].world_ids) == 3


def test_collected_unknowns(model):
    o = model.observations[0]
    o.enumerated, o.disputed = False, True
    del model.worlds[0].obs[o.id]
    model.contract.success_criteria = "ambiguous"
    f = verify(model, [o.id, "absent"], [o.id])
    assert f.verdict == "UNKNOWN"
    reasons = {u.reason: u for u in f.unknowns}
    assert {"ambiguous_objective", "incomplete_model", "unavailable_evidence"} <= reasons.keys()
    assert all(reasons[k].clarification_request for k in ("disputed_semantics", "unenumerated_source"))
    assert search_repairs(model).verdict == "UNKNOWN"


def test_joint(model):
    model.candidates = model.candidates[:2]
    for w, (a,b) in zip(model.worlds, [(0,0), (0,1), (1,0), (1,1)]):
        for c, value in zip(model.candidates, (a,b)):
            w.obs[c.id] = value
    report = search_repairs(model)
    assert [s.candidates for s in report.sufficient_found] == [sorted(c.id for c in model.candidates)]


def test_ties_and_bounds(model):
    model.candidates = model.candidates[:2]
    a,b = model.candidates
    for w in model.worlds:
        w.obs[a.id] = w.obs[b.id]
    a.cost.scalar = b.cost.scalar
    for limit, optimality, count in [(1, "unresolved", 1), (2, "verified", 2), (3, "verified", 2)]:
        report = search_repairs(model, budget=SearchBudget(max_subsets=limit))
        assert report.optimality == optimality and len(report.minimal) == count
        assert all(s.cross_check_agrees for s in report.sufficient_found)
    a.cost.scalar = None
    report = search_repairs(model)
    assert report.minimal == [] and report.min_cost is None
    assert [s.candidates for s in report.pareto] == [[a.id]]


@pytest.mark.parametrize("complete", [False, True])
def test_forbidden_only(model, complete):
    model.candidates = [model.candidates[2]]
    model.catalog_complete = complete
    report = search_repairs(model)
    assert report.base_verdict == "INFORMATION_GAP"
    assert report.search.complete
    if complete:
        assert report.verdict == "NO_PERMITTED_REPAIR"
        assert report.optimality == "verified"
    else:
        assert report.verdict == "UNKNOWN"
        assert report.optimality == "unresolved"
        item, = report.unknowns
        assert item.reason == "incomplete_model"
        assert item.scope == ["catalog"]
        assert "reviewed candidates" in item.detail and "outside" in item.detail
        assert item.clarification_request == "Can the data owner confirm whether the catalog is complete?"
    assert report.forbidden_would_suffice == [["cq_full_reservation"]]


def test_ineligible(model):
    model.candidates[0].derivable_from_existing = [model.observations[0].id]
    report = search_repairs(model, unavailable=["cq_backup_confirmed"])
    reasons = {e.candidate_id: e for e in report.eligibility}
    assert reasons["cq_any_booking"].rejection == "derivable_from_existing"
    assert "runtime" in reasons["cq_backup_confirmed"].reason
    assert search_repairs(model, budget=SearchBudget(max_candidates=0)).verdict == "UNKNOWN"


def test_permutation(model):
    changed = permute(model, 42)
    assert set(w.id for w in model.worlds).isdisjoint(w.id for w in changed.worlds)
    assert set(changed.worlds[0].obs["nv_pnr_status"]).isdisjoint({"ines","tomas"})
    before, after = verify(model), verify(changed)
    assert before.verdict == after.verdict
    assert sorted(map(len, after.witnesses[0].valid_actions.values())) == [1, 1]
    assert after.witnesses[0].minimality == before.witnesses[0].minimality


def test_empty_and_null(model):
    model.admissibility[0].value = 100
    assert {u.reason for u in verify(model).unknowns} == {"empty_domain", "inadmissible_world"}
    model.worlds = []
    assert verify(model).verdict == "UNKNOWN"
    with pytest.raises(ValidationError):
        World(id="w", label="", obs={"x": None}, truth={}, valid_actions=[])


def test_replay(model):
    with TemporaryDirectory(dir=Path(__file__).parent) as directory:
        check_bundle(model, Path(directory))


def check_bundle(model, tmp_path):
    bundle = dict(model=model.model_dump(), scope=None, unavailable=[],
                  finding=verify(model).model_dump(), repair=search_repairs(model).model_dump())
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps(bundle))
    assert main(["check", str(path)]) == 0
    bundle["finding"]["verdict"] = "SUFFICIENT"
    path.write_text(json.dumps(bundle))
    assert main(["check", str(path)]) == 1
    path.write_text("{}")
    assert main(["check", str(path)]) == 2



def test_unavailable_repair(model):
    query = "cq_backup_confirmed"
    report = search_repairs(model, unavailable=[query])
    assert report.verdict == "UNKNOWN" and report.optimality == "unresolved"
    assert "source that is not answering" in report.headline
    item, = report.unknowns
    assert item.reason == "unavailable_evidence" and item.scope == [query]
    assert query in item.detail and "when" in item.clarification_request.lower()


@pytest.mark.parametrize("index", [0, 2])
def test_unavailable_ineffective_or_forbidden_candidate(model, index):
    candidate = model.candidates[index]
    model.candidates = [candidate]
    report = search_repairs(model, unavailable=[candidate.id])
    assert report.verdict == "NO_PERMITTED_REPAIR" and report.optimality == "verified"


def test_unavailable_candidate_refused_by_partner(model):
    # A rejected status mapping is final: the search may not wait for that source.
    model.contract.assumptions = [a.model_copy(update={"status": "rejected"}) if a.id == "AS-4" else a
                                  for a in model.contract.assumptions]
    query = "cq_backup_confirmed"
    assert "AS-4" in next(c for c in model.candidates if c.id == query).derivation
    report = search_repairs(model, unavailable=[query])
    assert report.verdict == "NO_PERMITTED_REPAIR" and report.optimality == "verified"


def test_bundle_command_round_trips_and_rejects_tampering(tmp_path):
    fixture = Path(__file__).resolve().parents[2] / "fixtures" / "airline_last_seat.json"
    out = tmp_path / "bundle.json"
    assert main(["bundle", str(fixture), "--out", str(out)]) == 0
    assert main(["check", str(out)]) == 0
    bundle = json.loads(out.read_text(encoding="utf-8"))
    bundle["finding"]["verdict"] = "SUFFICIENT"
    out.write_text(json.dumps(bundle), encoding="utf-8")
    assert main(["check", str(out)]) == 1
