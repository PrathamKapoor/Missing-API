"""The landing page's sample case is a projection of the fixtures; it must not drift from them."""
from missingapi.landing import OUTPUT, project, render


def test_committed_projection_matches_the_fixtures_and_verifier():
    assert OUTPUT.read_text(encoding="utf-8") == render(), "run: python -m missingapi.landing --write"


def test_switching_the_backup_keeps_visible_facts_and_flips_the_seat():
    case = project()
    ines, tomas = case["situations"]
    assert case["visible"], "the agent's visible lookups must be listed"
    assert ines["correct_action"] == "seat_tomas" and tomas["correct_action"] == "seat_ines"
    assert ines["backup"] == {"ines": "confirmed", "tomas": "none"}
    assert tomas["backup"] == {"ines": "none", "tomas": "confirmed"}


def test_the_lookup_settles_the_case_only_while_it_is_current():
    verdicts = project()["verdicts"]
    assert verdicts["agent_tools"] == "INFORMATION_GAP"
    assert verdicts["with_interline_lookup"] == "SUFFICIENT"
    assert verdicts["with_lagging_lookup"] == "INFORMATION_GAP"
    lag = project()["lag_example"]
    assert lag["lookup_shows"] != lag["backup"]
