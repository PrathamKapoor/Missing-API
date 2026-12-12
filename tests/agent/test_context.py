from copy import deepcopy

import pytest

from missingapi.agent.providers import Call, GeminiProvider, ProviderError


def test_long_context_preserves_decisions_and_recent_exchanges(monkeypatch):
    provider = GeminiProvider("fake", "test")
    sent = []
    monkeypatch.setattr(provider, "generate", lambda request: sent.append(request) or {})
    history = [{"call": Call(name=name, call_id=str(i), thought_signature="signature").model_dump(),
                "result": {"value": "金" * 30000 if i == 0 else i}}
               for i, name in enumerate(["inspect_inventory", "ask_clarification", "read_policy", "run_checker"])]
    original = deepcopy(history)
    provider.turn({"policy": "keep"}, history, [])
    assert history == original
    stats = provider.context_stats
    assert stats["omitted_pairs"] == 1
    assert stats["after_bytes"] <= stats["limit_bytes"] < stats["before_bytes"]
    contents = sent[0]["contents"]
    assert "inspect_inventory" in contents[0]["parts"][1]["text"]
    assert len(contents) == 7
    for i in range(1, 4):
        part = contents[2*i-1]["parts"][-1]
        assert part["thoughtSignature"] == "signature"
        assert part["functionCall"]["id"] == contents[2*i]["parts"][0]["functionResponse"]["id"] == str(i)


def test_required_context_overflow_stops_before_network(monkeypatch):
    provider = GeminiProvider("fake", "test")
    monkeypatch.setattr(provider, "generate", lambda request: pytest.fail("Unexpected request"))
    with pytest.raises(ProviderError, match="Narrow the case"):
        provider.turn({"policy": "x" * 70000}, [], [])
