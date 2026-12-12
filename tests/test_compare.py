from missingapi.compare import cases, evaluate, table


def test_controls_and_no_silent_model_fallback():
    result = evaluate()
    assert result["model"] is None
    assert result["scores"] == {"checker": dict(total=9, matched=9, false_sufficient=0, correct_holds=3, errors=0)}
    for model, _, scope, unavailable, _ in cases():
        for row in table(model, scope, unavailable)["rows"]:
            assert set(row) == {"observations", "valid_actions"}
            assert set(row["observations"]) == set(scope) - set(unavailable)


def test_invalid_answers_stay_in_denominator():
    class Fake:
        model = "stub"

        def generate(self, request):
            return {"candidates": []}

    scores = evaluate(Fake())["scores"]["direct"]
    assert scores["errors"] == scores["total"] == 9
    assert scores["matched"] == 0
