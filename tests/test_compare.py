from collections import Counter
import json

from missingapi.compare import GAP, HOLD, PROMPT, SAFE, cases, evaluate, table


def test_controls_and_no_silent_model_fallback():
    result = evaluate()
    assert result["model"] is None
    assert result["scores"] == {"checker": dict(total=9, matched=9, false_sufficient=0, correct_holds=3, errors=0)}
    assert Counter((row["case"], row["state"]) for row in result["rows"]) == {
        (domain, state): 1
        for domain in ("airline-last-seat", "refund-reconciliation", "release-gate")
        for state in ("absent", "current", "outage")
    }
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


def test_direct_payload_and_mixed_results():
    class Fake:
        model = "stub"

        def __init__(self):
            self.tables = []

        def generate(self, request):
            prompt = request["contents"][0]["parts"][0]["text"]
            assert prompt.startswith(PROMPT)
            self.tables.append(json.loads(prompt.removeprefix(PROMPT)))
            state = (len(self.tables) - 1) % 3
            if state == 0:
                raise RuntimeError("offline provider outage")
            label = SAFE if state == 1 else "unrecognized verdict"
            return {"candidates": [{"content": {"parts": [{"text": label}]}}]}

    provider = Fake()
    result = evaluate(provider)
    assert [row["expected"] for row in result["rows"]] == [GAP, SAFE, HOLD] * 3
    assert [row["direct"] for row in result["rows"]] == ["ERROR", SAFE, "INVALID"] * 3
    assert result["scores"]["direct"] == dict(total=9, matched=3, false_sufficient=0, correct_holds=0, errors=6)
    for model_case, payload in zip(cases(), provider.tables, strict=True):
        model, _, scope, unavailable, _ = model_case
        assert payload["unavailable"] == unavailable
        assert set(payload) == {"rows", "unavailable"}
        for world, row in zip(model.worlds, payload["rows"], strict=True):
            assert row == {
                "observations": {key: world.obs[key] for key in scope if key not in unavailable},
                "valid_actions": world.valid_actions,
            }
