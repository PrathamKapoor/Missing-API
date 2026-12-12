from copy import deepcopy
import json

import pytest

from missingapi.agent.providers import Call, GeminiProvider, ProviderError, bounded_turn


def test_wire_budget_includes_generation_config(monkeypatch):
    provider = GeminiProvider("fake", "test")
    sent = []
    monkeypatch.setattr(provider, "_request", lambda *args, **kwargs: sent.append(kwargs["json"]) or {})
    provider.turn({"policy": "keep"}, [], [])
    base_size = len(json.dumps(sent.pop(), ensure_ascii=False, separators=(",", ":")).encode())
    provider.turn({"policy": "keep" + "x" * (65536 - base_size)}, [], [])
    assert provider.context_stats["before_bytes"] == provider.context_stats["after_bytes"] == 65536
    assert provider.context_stats["limit_bytes"] == 65536
    assert len(sent) == 1
    with pytest.raises(ProviderError, match="exceeds 65536 bytes"):
        provider.turn({"policy": "keep" + "x" * (65537 - base_size)}, [], [])
    assert len(sent) == 1


def test_even_contents_preserves_unpaired_message_while_trimming():
    first = {"role": "user", "parts": [{"text": "case"}]}
    old = exchange("inspect_inventory", "x" * 70000)
    recent = exchange("read_policy", "rule") + exchange("run_checker", "result")
    tail = {"role": "user", "parts": [{"text": "keep this message"}]}
    result, stats = bounded_turn({"contents": [first, *old, *recent, tail]})
    assert stats["omitted_pairs"] == 1
    assert result["contents"][1:] == [*recent, tail]


def exchange(name, output):
    return [
        {"role": "model", "parts": [{"functionCall": {"name": name}}]},
        {"role": "user", "parts": [{"functionResponse": {"name": name, "response": {"value": output}}}]},
    ]


def test_text_only_model_content_and_human_decisions_survive_trimming():
    first = {"role": "user", "parts": [{"text": "case"}]}
    text_exchange = [
        {"role": "model", "parts": [{"text": "Please explain."}]},
        {"role": "user", "parts": [{"text": "Human decision."}]},
    ]
    clarification = exchange("ask_clarification", "Approved by owner.")
    approval = exchange("request_approval", "Approved for review.")
    old = exchange("inspect_inventory", "x" * 70000)
    recent = exchange("read_policy", "rule") + exchange("run_checker", "result")
    result, stats = bounded_turn({
        "contents": [first, *text_exchange, *clarification, *approval, *old, *recent],
    })
    assert stats["omitted_pairs"] == 1
    assert result["contents"][1:] == [*text_exchange, *clarification, *approval, *recent]


def test_recent_tool_exchanges_are_required():
    first = {"role": "user", "parts": [{"text": "case"}]}
    with pytest.raises(ProviderError, match="exceeds 65536 bytes"):
        bounded_turn({"contents": [first, *exchange("read_policy", "x" * 70000),
                                   *exchange("run_checker", "result")]})


def test_oldest_optional_exchange_is_trimmed_first():
    first = {"role": "user", "parts": [{"text": "reviewed policy"}]}
    oldest = exchange("inspect_inventory", "x" * 40000)
    newer = exchange("list_candidate_catalog", "y" * 40000)
    recent = exchange("read_policy", "rule") + exchange("run_checker", "result")
    result, stats = bounded_turn({"contents": [first, *oldest, *newer, *recent]})
    assert stats["omitted_pairs"] == 1
    assert result["contents"][0]["parts"][0] == first["parts"][0]
    assert result["contents"][1:] == [*newer, *recent]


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
