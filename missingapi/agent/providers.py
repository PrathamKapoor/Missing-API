"""Investigator providers and verification of the live Gemini route."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
from threading import Lock
from time import monotonic, sleep
from uuid import uuid4

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..contract import SCHEMA_VERSION, OperationMode, digest
from ..store import now

RECORDINGS = Path(__file__).resolve().parents[2] / "recordings"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
INSTRUCTION = (
    "Investigate whether the reviewed decision has enough authorized evidence. "
    "Call one tool per turn. Inspect inventory and policy, then run the checker. "
    "Before proposing a predicate with an unresolved assumption, ask the owning role using "
    "ask_clarification with its assumption_id. Use catalog IDs only, and rehearse a verified repair "
    "before requesting approval. Stop when there is no actionable repair or approval is requested."
)


class ProviderError(Exception):
    pass


class Call(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    args: dict = Field(default_factory=dict)
    thought_signature: str | None = None
    call_id: str | None = None
    text: str = ""


class Provenance(BaseModel):
    source: str
    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    recorded_at: str = Field(min_length=1)
    audit_fixture_revision: str = Field(min_length=1)


def load_recording(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def replay_recording(path):
    data = load_recording(path)
    try:
        provenance = Provenance.model_validate(data["provenance"])
        turns = [Call.model_validate(call) for call in data["turns"]]
        outcomes = data.get("clarification_outcomes", {})
        if not isinstance(outcomes, dict) or any(value not in ("approved", "rejected") for value in outcomes.values()):
            return None
    except (AttributeError, KeyError, TypeError, ValidationError):
        return None
    if provenance.source == "live" and turns:
        return provenance, turns, outcomes
    return None


class ReplayProvider:
    def __init__(self, path):
        recording = replay_recording(path)
        if recording is None:
            raise ProviderError("Replay requires a recording with live provenance.")
        provenance, self.turns, self.clarification_outcomes = recording
        self.identity = digest({"provenance": provenance.model_dump(mode="json"),
                                "turns": [turn.model_dump(mode="json") for turn in self.turns],
                                "clarification_outcomes": self.clarification_outcomes})
        self.assumption_ids = {turn.args.get("assumption_id") for turn in self.turns
                               if turn.name == "ask_clarification"}

    def matches_answers(self, assumptions):
        return all(assumption.status in {"unresolved", self.clarification_outcomes.get(assumption.id, "approved")}
                   for assumption in assumptions if assumption.id in self.assumption_ids)

    def turn(self, context, history, tools):
        return self.turns[len(history)] if len(history) < len(self.turns) else None


class SimulatedProvider:
    def __init__(self, policy_span=None):
        self.policy_span = policy_span

    def turn(self, context, history, tools):
        calls = [entry["call"]["name"] for entry in history]
        for name in ("inspect_inventory", "read_policy", "run_checker"):
            if name not in calls:
                if name == "read_policy":
                    spans = context["contract"]["policy"]
                    if not spans:
                        continue
                    span = next((s for s in spans if s["id"] == self.policy_span), spans[0])
                    return Call(name=name, args={"span_id": span["id"]})
                return Call(name=name)
        outcomes = {item["call"]["name"]: item["result"] for item in history}
        if calls[-1] == "ask_clarification":
            return Call(name="run_checker")
        check = outcomes["run_checker"]
        if check["verdict"] == "UNKNOWN":
            questions = check.get("clarification_requests", [])
            if questions and "ask_clarification" not in calls:
                return Call(name="ask_clarification", args=questions[0])
            return None
        if check["verdict"] != "INFORMATION_GAP":
            return None
        if "list_candidate_catalog" not in calls:
            return Call(name="list_candidate_catalog")
        for assumption in context["contract"]["assumptions"]:
            aid = assumption["id"]
            if assumption["status"] == "unresolved" and any(aid in c["derivation"] for c in context["candidate_catalog"]):
                return Call(name="ask_clarification", args={"question": assumption["text"],
                            "role": assumption["owner_role"], "assumption_id": aid})
        if "search_repairs" not in calls:
            return Call(name="search_repairs")
        options = outcomes["search_repairs"]["candidate_sets"]
        tried = {tuple(entry["call"]["args"]["ids"]) for entry in history if entry["call"]["name"] == "rehearse"}
        if outcomes.get("rehearse", {}).get("passed"):
            return Call(name="request_approval", args={"summary": "Review the verified sandbox rehearsal."})
        if calls[-1] == "propose_candidates":
            return Call(name="rehearse", args={"ids": history[-1]["call"]["args"]["ids"]})
        remaining = [ids for ids in options if tuple(ids) not in tried]
        if remaining:
            return Call(name="propose_candidates", args={"ids": remaining[0], "rationale": "Verified sufficient candidate set."})
        return None


# Measured in compact UTF-8 JSON bytes before transport, not model tokens.
CONTEXT_BYTES = 65536
OPTIONAL_EXCHANGES = {"inspect_inventory", "read_policy", "list_candidate_catalog", "run_checker"}


def _tool_exchange_name(model, response):
    if model.get("role") != "model" or response.get("role") != "user":
        return None
    calls = [part["functionCall"] for part in model.get("parts", []) if "functionCall" in part]
    parts = response.get("parts", [])
    if len(calls) != 1 or len(parts) != 1 or parts[0].keys() != {"functionResponse"}:
        return None
    call, reply = calls[0], parts[0]["functionResponse"]
    if call.get("name") == reply.get("name") and call.get("id") == reply.get("id"):
        return call.get("name")


def bounded_turn(request, limit=CONTEXT_BYTES):
    """Keep complete call/response pairs. Never trim policy or human decisions."""
    def size(payload):
        return len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode())

    before = size(request)
    contents = request["contents"]
    omitted = []
    removed = set()
    result = request
    after = before
    if after > limit:
        pairs = [(i, name) for i in range(1, len(contents) - 1)
                 if (name := _tool_exchange_name(contents[i], contents[i + 1])) is not None]
        for index, name in pairs[:-2]:
            if name not in OPTIONAL_EXCHANGES:
                continue
            omitted.append(name)
            removed.update((index, index + 1))
            first = {**contents[0], "parts": [*contents[0]["parts"], {"text":
                "Older tool exchanges omitted for size: " + ", ".join(omitted) +
                ". Use current evidence. Recheck any missing result before proposing changes."}]}
            result = {**request, "contents": [first, *(content for i, content in enumerate(contents[1:], 1)
                                                     if i not in removed)]}
            after = size(result)
            if after <= limit:
                break
    if after > limit:
        raise ProviderError(f"Required investigation context exceeds {limit} bytes. Narrow the case for review.")
    return result, {"before_bytes": before, "after_bytes": after, "limit_bytes": limit,
                    "omitted_pairs": len(omitted)}


class GeminiProvider:
    def __init__(self, key, model, on_attempt=None):
        self.key = key
        self.model = model.removeprefix("models/")
        self.on_attempt = on_attempt
        self.last_text = ""

    def _request(self, method, path, *, step, **kwargs):
        input_digest = digest({"method": method, "path": path, "inputs": kwargs})
        for attempt in range(1, 4):
            code = None
            retryable = False
            try:
                response = httpx.request(method, GEMINI_URL + path, headers={"x-goog-api-key": self.key},
                                         timeout=60, **kwargs)
                code = response.status_code
                response.raise_for_status()
                result = response.json()
                if not isinstance(result, dict):
                    raise ValueError
                detail = f"HTTP {code}"
                status = "accepted"
            except httpx.HTTPStatusError:
                detail = f"HTTP {code}"
                retryable = code == 429 or code >= 500
                status = "failed"
            except httpx.TimeoutException as exc:
                detail = f"{type(exc).__name__} timeout"
                retryable = True
                status = "failed"
            except (httpx.HTTPError, ValueError) as exc:
                detail = f"HTTP {code} returned invalid JSON" if code else type(exc).__name__
                status = "failed"
            if retryable and attempt < 3:
                status = "retry"
            if self.on_attempt:
                self.on_attempt(step, input_digest, attempt, code, status, detail)
            if status == "accepted":
                return result
            if status == "failed":
                raise ProviderError(f"Gemini {detail}.") from None
            sleep(2 ** attempt)

    def verify_model(self):
        if not self.key:
            raise ProviderError("Set GEMINI_API_KEY to enable live Gemini.")
        token = None
        while True:
            params = {"pageToken": token} if token else {}
            page = self._request("GET", "/models", step="provider:models", params=params)
            if any(entry.get("name") == f"models/{self.model}" and
                   "generateContent" in entry.get("supportedGenerationMethods", []) for entry in page.get("models", [])):
                return
            token = page.get("nextPageToken")
            if not token:
                raise ProviderError(f"Gemini model {self.model} is not listed for generateContent.")

    @staticmethod
    def _generation_request(request):
        return {
            **request, "generationConfig": {
                **request.get("generationConfig", {}), "thinkingConfig": {"thinkingLevel": "low"},
            },
        }

    def generate(self, request):
        step = "provider:generateContent" if "tools" in request else "provider:probe"
        return self._request("POST", f"/models/{self.model}:generateContent", step=step,
                             json=self._generation_request(request))

    def probe(self):
        self.verify_model()
        result = self.generate({"contents": [{"parts": [{"text": "Reply OK."}]}],
                                "generationConfig": {"maxOutputTokens": 16}})
        if not any(candidate.get("content", {}).get("parts") for candidate in result.get("candidates", [])):
            raise ProviderError("Gemini probe returned no content.")

    def turn(self, context, history, tools):
        contents = [{"role": "user", "parts": [{"text": json.dumps(context)}]}]
        for entry in history:
            call = entry["call"]
            function_call = {"name": call["name"], "args": call["args"]}
            function_response = {"name": call["name"], "response": entry["result"]}
            if call.get("call_id"):
                function_call["id"] = function_response["id"] = call["call_id"]
            model_part = {"functionCall": function_call}
            if call.get("thought_signature"):
                model_part["thoughtSignature"] = call["thought_signature"]
            parts = [{"text": call["text"]}] if call.get("text") else []
            contents.extend([
                {"role": "model", "parts": [*parts, model_part]},
                {"role": "user", "parts": [{"functionResponse": function_response}]},
            ])
        request, self.context_stats = bounded_turn(self._generation_request({
            "systemInstruction": {"parts": [{"text": INSTRUCTION}]},
            "contents": contents, "tools": [{"functionDeclarations": tools}],
        }))
        page = self.generate(request)
        self.last_text = ""
        for candidate in page.get("candidates", []):
            parts = candidate.get("content", {}).get("parts", [])
            self.last_text = "\n".join(part["text"] for part in parts if "text" in part and not part.get("thought"))
            for part in parts:
                if "functionCall" in part:
                    call = part["functionCall"]
                    return Call.model_validate({
                        "name": call.get("name"), "args": call.get("args", {}), "call_id": call.get("id"),
                        "thought_signature": part.get("thoughtSignature"), "text": self.last_text,
                    })
        return None


class ModelProbe:
    def __init__(self):
        self.cache = {}
        self.lock = Lock()

    def check(self, provider):
        fingerprint = hashlib.sha256((provider.key or "").encode()).hexdigest()
        key = (provider.model, fingerprint)
        with self.lock:
            cached = self.cache.get(key)
            if cached and monotonic() < cached[0]:
                return cached[1]
            try:
                provider.probe()
                result = True, "Gemini model list and generateContent probe passed."
            except ProviderError as error:
                result = False, str(error)
            self.cache[key] = monotonic() + 600, result
            return result


@dataclass
class Route:
    mode: OperationMode
    provider: str
    model: str | None
    available: bool
    detail: str

    def open(self, fixture_id, recordings, on_attempt=None):
        if self.mode == "live":
            return GeminiProvider(os.environ.get("GEMINI_API_KEY"), self.model, on_attempt)
        if self.mode == "replay":
            return ReplayProvider(recordings / f"{fixture_id}.json")
        script = load_recording(recordings / "scripted" / f"{fixture_id}.json")
        policy_span = next((turn["args"]["span_id"] for turn in script.get("turns", [])
                            if turn.get("name") == "read_policy"), None)
        return SimulatedProvider(policy_span)


def select_route(fixture_id, requested=None, *, live_enabled=False, recordings=RECORDINGS, probe=None, on_attempt=None):
    if requested == "live" or (requested is None and live_enabled and os.environ.get("GEMINI_API_KEY")):
        model = (os.environ.get("MISSINGAPI_MODEL") or DEFAULT_MODEL).removeprefix("models/")
        provider = GeminiProvider(os.environ.get("GEMINI_API_KEY"), model, on_attempt)
        available, detail = (probe or ModelProbe()).check(provider)
        if available or requested == "live":
            return Route("live", "gemini", model, available, detail)
    recording = replay_recording(recordings / f"{fixture_id}.json") if requested in {None, "replay"} else None
    if recording:
        provenance, _, _ = recording
        return Route("replay", provenance.provider, provenance.model, True, "Replay of a recorded live run.")
    return Route("simulated", "scripted", None, True, "Scripted planner (no model)")


def save_recording(recordings, fixture_id, fixture_revision, model, history, final_text):
    recordings.mkdir(parents=True, exist_ok=True)
    path = recordings / f"{fixture_id}.json"
    temp = recordings / f".{fixture_id}.{uuid4().hex}.tmp"
    provenance = {"source": "live", "provider": "gemini", "model": model,
                  "recorded_at": now(), "audit_fixture_revision": fixture_revision}
    payload = {"schema_version": SCHEMA_VERSION, "fixture_id": fixture_id, "provenance": provenance,
               "turns": [{key: entry["call"][key] for key in ("name", "args", "text")} for entry in history],
               "final_text": final_text,
               "clarification_outcomes": {
                   entry["result"]["assumption_id"]: entry["result"]["assumption_status"]
                   for entry in history if entry["result"].get("assumption_status")
               }}
    try:
        temp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
