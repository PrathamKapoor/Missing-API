"""Regression for the review council's objection: the existing interline lookup settles the airline case only while
the GDS view reflects Coastline's status at decision time."""
from missingapi.fixtures import load
from missingapi.verifier import search_repairs, verify


def _scope(model):
    return [o.id for o in model.observations if o.in_inventory] + ["nv_interline_lookup"]


def test_lookup_settles_the_case_when_the_gds_view_is_current():
    model = load("airline-last-seat")
    assert verify(model, _scope(model)).verdict == "SUFFICIENT"


def test_lookup_alone_leaves_a_gap_when_the_gds_view_can_lag():
    model = load("airline-interline-lag")
    finding = verify(model, _scope(model))
    assert finding.verdict == "INFORMATION_GAP"
    assert {"w-lag-tomas-new", "w-ines-backup"} == set(finding.witnesses[0].world_ids)
    report = search_repairs(model, _scope(model))
    assert report.verdict == "REPAIR_FOUND"
    assert [s.candidates for s in report.minimal] == [["cq_any_booking"]]
    assert report.optimality == "verified"
