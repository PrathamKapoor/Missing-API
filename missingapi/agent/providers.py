"""Investigator model providers with a shared function-call protocol."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
from uuid import uuid4

import httpx
from pydantic import BaseModel, ConfigDict, Field

from ..contract import SCHEMA_VERSION, OperationMode

RECORDINGS = Path(__file__).resolve().parents[2] / "recordings"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta"
INSTRUCTION = (
    "Investigate whether the reviewed decision has enough authorized evidence. "
    "Call one tool per turn. Inspect inventory and policy, then run the checker. "
    "Clarify disputed evidence, use catalog IDs only, and rehearse a verified repair "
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


class ReplayProvider:
    def __init__(self, path):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.turns = [Call.model_validate(call) if call is not None else None for call in data["turns"]]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ProviderError("Replay recording is unreadable.") from exc

    def turn(self, context, history, tools):
        return self.turns[len(history)] if len(history) < len(self.turns) else None


class SimulatedProvider:
    def turn(self, context, history, tools):
        calls = [entry["call"]["name"] for entry in history]
        for name in ("inspect_inventory", "read_policy", "run_checker"):
            if name not in calls:
                if name == "read_policy":
                    spans = context["contract"]["policy"]
                    if not spans:
                        continue
                    return Call(name=name, args={"span_id": spans[0]["id"]})
                return Call(name=name)
        outcomes = {item["call"]["name"]: item["result"] for item in history}
        check = outcomes["run_checker"]
        if check["verdict"] == "UNKNOWN":
            questions = check.get("clarification_requests", [])
            if questions and "ask_clarification" not in calls:
                return Call(name="ask_clarification", args=questions[0])
            if calls[-1] == "ask_clarification":
                return Call(name="run_checker")
            return None
        if check["verdict"] != "INFORMATION_GAP":
            return None
        for name in ("list_candidate_catalog", "search_repairs"):
            if name not in calls:
                return Call(name=name)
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


class GeminiProvider:
    def __init__(self, key, model):
        self.key = key
        self.model = model.removeprefix("models/") if model else ""

    def _request(self, method, path, **kwargs):
        try:
            response = httpx.request(method, GEMINI_URL + path, headers={"x-goog-api-key": self.key},
                                     timeout=20, **kwargs)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError):
            raise ProviderError("Gemini request failed. Check credentials, model access, or connectivity.") from None

    def verify_model(self):
        if not self.key or not self.model:
            return False
        token = None
        while True:
            params = {"pageToken": token} if token else {}
            page = self._request("GET", "/models", params=params)
            if any(entry["name"] == f"models/{self.model}" and
                   "generateContent" in entry.get("supportedGenerationMethods", []) for entry in page.get("models", [])):
                return True
            token = page.get("nextPageToken")
            if not token:
                return False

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
            contents.extend([
                {"role": "model", "parts": [model_part]},
                {"role": "user", "parts": [{"functionResponse": function_response}]},
            ])
        request = {
            "systemInstruction": {"parts": [{"text": INSTRUCTION}]},
            "contents": contents,
            "tools": [{"functionDeclarations": tools}],
        }
        page = self._request("POST", f"/models/{self.model}:generateContent", json=request)
        for candidate in page.get("candidates", []):
            for part in candidate.get("content", {}).get("parts", []):
                if "functionCall" in part:
                    call = part["functionCall"]
                    return Call.model_validate({
                        "name": call.get("name"), "args": call.get("args", {}), "call_id": call.get("id"),
                        "thought_signature": part.get("thoughtSignature"),
                    })
        return None


@dataclass
class Route:
    mode: OperationMode
    provider: str
    model: str | None
    available: bool
    detail: str

    def open(self, fixture_id, recordings):
        if self.mode == "live":
            return GeminiProvider(os.environ.get("GEMINI_API_KEY"), self.model)
        if self.mode == "replay":
            return ReplayProvider(recordings / f"{fixture_id}.json")
        return SimulatedProvider()


def select_route(fixture_id, requested=None, *, live_enabled=False, recordings=RECORDINGS):
    if requested == "live" or (requested is None and live_enabled and os.environ.get("GEMINI_API_KEY")):
        model = os.environ.get("MISSINGAPI_MODEL")
        provider = GeminiProvider(os.environ.get("GEMINI_API_KEY"), model)
        try:
            available = provider.verify_model()
            detail = "Gemini generateContent model verified." if available else "Set GEMINI_API_KEY and an available MISSINGAPI_MODEL."
        except ProviderError as error:
            available, detail = False, str(error)
        if available or requested == "live":
            return Route("live", "gemini", model, available, detail)
    if requested == "replay" or (requested is None and (recordings / f"{fixture_id}.json").is_file()):
        available = (recordings / f"{fixture_id}.json").is_file()
        return Route("replay", "recording", None, available,
                     "Recorded model turns with live local tools." if available else "No recording for this fixture.")
    return Route("simulated", "scripted", None, True, "Deterministic scripted investigator.")


def save_recording(recordings, fixture_id, history):
    recordings.mkdir(parents=True, exist_ok=True)
    path = recordings / f"{fixture_id}.json"
    temp = recordings / f".{fixture_id}.{uuid4().hex}.tmp"
    payload = {"schema_version": SCHEMA_VERSION, "fixture_id": fixture_id, "mode": "live",
               "turns": [{"name": entry["call"]["name"], "args": entry["call"]["args"]} for entry in history]}
    try:
        temp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
