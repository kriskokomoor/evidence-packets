from __future__ import annotations

import json
import os
import secrets
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from .references import EvidenceReference

NEUTRAL_TASK = (
    "Diagnose the operational condition responsible for this execution outcome "
    "using only the supplied material. Identify the most likely condition, "
    "important alternatives, confidence, and supporting observations. Abstain "
    "when the material does not justify a diagnosis."
)


@dataclass(frozen=True)
class DiagnosticInput:
    experiment_run_id: str
    diagnostic_task: str
    content: Any


@dataclass(frozen=True)
class DiagnosticClaim:
    text: str
    supporting_references: tuple[EvidenceReference, ...]


@dataclass(frozen=True)
class DiagnosticOutput:
    diagnosis_text: str
    confidence: float
    abstain: bool
    supporting_references: tuple[EvidenceReference, ...]
    alternatives_considered: tuple[str, ...]
    factual_claims: tuple[DiagnosticClaim, ...]


@dataclass(frozen=True)
class DiagnosticRecord:
    context_id: str
    subject_version: str
    started_at: float
    elapsed_seconds: float
    input_bytes: int
    input_tokens: int | None
    output_tokens: int | None
    output: DiagnosticOutput
    provider_metadata: dict[str, Any]


class DiagnosticBackend(Protocol):
    version: str

    def invoke(
        self, task: str, content: Any
    ) -> tuple[DiagnosticOutput, dict[str, Any]]: ...


class IsolatedDiagnosticRunner:
    """One-shot contexts. A runner refuses a second invocation."""

    def __init__(self, backend: DiagnosticBackend):
        self._backend = backend
        self._used = False
        self.context_id = secrets.token_hex(16)

    def run(self, diagnostic_input: DiagnosticInput) -> DiagnosticRecord:
        if self._used:
            raise RuntimeError("diagnostic context reuse is forbidden")
        self._used = True
        started = time.perf_counter()
        output, usage = self._backend.invoke(
            diagnostic_input.diagnostic_task, diagnostic_input.content
        )
        elapsed = time.perf_counter() - started
        size = len(
            json.dumps(diagnostic_input.content, default=lambda x: x.__dict__).encode()
        )
        provider_metadata = usage.pop("provider_metadata", {})
        return DiagnosticRecord(
            self.context_id,
            self._backend.version,
            started,
            elapsed,
            size,
            usage.get("input_tokens"),
            usage.get("output_tokens"),
            output,
            provider_metadata,
        )


def assert_context_isolation(first: DiagnosticRecord, second: DiagnosticRecord) -> None:
    if first.context_id == second.context_id:
        raise ValueError("cross-condition diagnostic context contamination")


class FreezeableLLMAdapter:
    """Provider-neutral contract. ``invoke_client`` performs a fresh stateless request."""

    def __init__(
        self,
        provider: str,
        model: str,
        model_version: str,
        system_prompt: str,
        settings: dict[str, Any],
        invoke_client: Any,
    ):
        if not all((provider, model, model_version, system_prompt)):
            raise ValueError("LLM adapter configuration must be freezeable")
        self.provider, self.model, self.model_version = provider, model, model_version
        self.system_prompt, self.settings, self._invoke_client = (
            system_prompt,
            settings,
            invoke_client,
        )
        self.version = f"{provider}:{model}:{model_version}"

    def invoke(
        self, task: str, content: Any
    ) -> tuple[DiagnosticOutput, dict[str, int]]:
        return self._invoke_client(self.system_prompt, task, content, self.settings)


class DryRunTestDouble:
    version = "NON-STUDY-TEST-DOUBLE-v0.2.0"

    def invoke(
        self, task: str, content: Any
    ) -> tuple[DiagnosticOutput, dict[str, int]]:
        return DiagnosticOutput("insufficient material", 0.0, True, (), (), ()), {}


OPENAI_SYSTEM_PROMPT = (
    "You are an independent operations diagnostician. Use only the supplied material. "
    "Do not assume facts that are not present. Return the required structured response."
)
OPENAI_MODEL_SNAPSHOT = "gpt-5.4-2026-03-05"
OPENAI_SUBJECT_VERSION = "openai-responses-gpt-5.4-2026-03-05-rq1-v1"
GEMINI_MODEL = "gemini-2.5-flash-lite"
GEMINI_SUBJECT_VERSION = "gemini-generate-content-gemini-2.5-flash-lite-rq1-qualification-v1"


def render_provider_input(task: str, content: Any) -> str:
    return task + "\n\nSUPPLIED MATERIAL:\n" + json.dumps(
        content, default=lambda value: value.__dict__, sort_keys=True
    )


class OpenAIResponsesBackend:
    """Frozen stateless Responses API subject: no tools, conversation, or storage."""

    version = OPENAI_SUBJECT_VERSION

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: int = 90,
        *,
        model_snapshot: str = OPENAI_MODEL_SNAPSHOT,
        subject_version: str = OPENAI_SUBJECT_VERSION,
    ):
        self._api_key = api_key or os.environ.get("OPENAI_API_KEY")
        if not self._api_key:
            raise ValueError("OPENAI_API_KEY is required")
        self.timeout_seconds = timeout_seconds
        self.model_snapshot = model_snapshot
        self.version = subject_version

    def invoke(
        self, task: str, content: Any
    ) -> tuple[DiagnosticOutput, dict[str, Any]]:
        requested_at = datetime.now(UTC).isoformat()
        payload = {
            "model": self.model_snapshot,
            "instructions": OPENAI_SYSTEM_PROMPT,
            "input": render_provider_input(task, content),
            "store": False,
            "tools": [],
            "tool_choice": "none",
            "reasoning": {"effort": "low"},
            "max_output_tokens": 2000,
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "rq1_diagnosis",
                    "strict": True,
                    "schema": _diagnostic_schema(),
                }
            },
        }
        request = urllib.request.Request(
            "https://api.openai.com/v1/responses",
            data=json.dumps(payload).encode(),
            method="POST",
            headers={
                "Authorization": "Bearer " + self._api_key,
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(
                request, timeout=self.timeout_seconds
            ) as response:
                response_headers = dict(response.headers.items())
                body = json.loads(response.read())
                received_at = datetime.now(UTC).isoformat()
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace")[:2000]
            raise RuntimeError(
                f"OpenAI Responses request failed with HTTP {error.code}: {detail}"
            ) from error
        text = next(
            part["text"]
            for item in body["output"]
            if item.get("type") == "message"
            for part in item.get("content", [])
            if part.get("type") == "output_text"
        )
        value = json.loads(text)
        output = DiagnosticOutput(
            value["diagnosis_text"],
            value["confidence"],
            value["abstain"],
            tuple(_reference(item) for item in value["supporting_references"]),
            tuple(value["alternatives_considered"]),
            tuple(
                DiagnosticClaim(
                    item["text"],
                    tuple(_reference(ref) for ref in item["supporting_references"]),
                )
                for item in value["factual_claims"]
            ),
        )
        usage = body.get("usage") or {}
        return output, {
            "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens"),
            "provider_metadata": {
                "provider": "openai",
                "request_id": body.get("id"),
                "http_request_id": response_headers.get("x-request-id"),
                "model": body.get("model"),
                "requested_model": self.model_snapshot,
                "created_at": body.get("created_at"),
                "requested_at": requested_at,
                "received_at": received_at,
                "store": False,
                "conversation": body.get("conversation"),
                "previous_response_id": body.get("previous_response_id"),
                "tools": [],
                "shared_client_context": False,
            },
        }


class GeminiGenerateContentBackend:
    """Stateless Gemini API subject using the frozen RC1 prompt and schema."""

    version = GEMINI_SUBJECT_VERSION

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: int = 180,
        *,
        model: str = GEMINI_MODEL,
        subject_version: str = GEMINI_SUBJECT_VERSION,
    ):
        self._api_key = api_key or os.environ.get("GEMINI_API_KEY")
        if not self._api_key:
            raise ValueError("GEMINI_API_KEY is required")
        self.timeout_seconds = timeout_seconds
        self.model = model
        self.version = subject_version

    def _request(self, method: str, payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:{method}"
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            method="POST",
            headers={
                "x-goog-api-key": self._api_key,
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                return json.loads(response.read()), dict(response.headers.items())
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace")[:2000]
            raise RuntimeError(
                f"Gemini {method} request failed with HTTP {error.code}: {detail}"
            ) from error

    @staticmethod
    def request_payload(task: str, content: Any, *, include_generation: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": OPENAI_SYSTEM_PROMPT}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": render_provider_input(task, content)}],
                }
            ],
        }
        if include_generation:
            payload["generationConfig"] = {
                "maxOutputTokens": 2000,
                "responseMimeType": "application/json",
                "responseJsonSchema": _diagnostic_schema(),
            }
        return payload

    def count_tokens(self, task: str, content: Any) -> int:
        generate_request = self.request_payload(
            task, content, include_generation=False
        )
        generate_request["model"] = f"models/{self.model}"
        body, _ = self._request(
            "countTokens", {"generateContentRequest": generate_request}
        )
        return int(body["totalTokens"])

    def invoke(self, task: str, content: Any) -> tuple[DiagnosticOutput, dict[str, Any]]:
        requested_at = datetime.now(UTC).isoformat()
        body, response_headers = self._request(
            "generateContent", self.request_payload(task, content, include_generation=True)
        )
        received_at = datetime.now(UTC).isoformat()
        text = body["candidates"][0]["content"]["parts"][0]["text"]
        value = json.loads(text)
        output = DiagnosticOutput(
            value["diagnosis_text"],
            value["confidence"],
            value["abstain"],
            tuple(_reference(item) for item in value["supporting_references"]),
            tuple(value["alternatives_considered"]),
            tuple(
                DiagnosticClaim(
                    item["text"],
                    tuple(_reference(ref) for ref in item["supporting_references"]),
                )
                for item in value["factual_claims"]
            ),
        )
        usage = body.get("usageMetadata") or {}
        return output, {
            "input_tokens": usage.get("promptTokenCount"),
            "output_tokens": usage.get("candidatesTokenCount"),
            "provider_metadata": {
                "provider": "google-gemini",
                "request_id": body.get("responseId"),
                "http_request_id": response_headers.get("x-request-id"),
                "model": body.get("modelVersion"),
                "requested_model": self.model,
                "requested_at": requested_at,
                "received_at": received_at,
                "conversation": None,
                "previous_response_id": None,
                "cached_content": None,
                "tools": [],
                "shared_client_context": False,
                "usage_metadata": usage,
            },
        }


def _reference(value: dict[str, Any]) -> EvidenceReference:
    return EvidenceReference(
        value["description"],
        value.get("source"),
        value.get("native_name"),
        value.get("pointer"),
        value.get("quoted_value"),
    )


def _diagnostic_schema() -> dict[str, Any]:
    reference = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "description": {"type": "string"},
            "source": {"type": ["string", "null"]},
            "native_name": {"type": ["string", "null"]},
            "pointer": {"type": ["string", "null"]},
            "quoted_value": {
                "type": ["string", "number", "boolean", "null"]
            },
        },
        "required": ["description", "source", "native_name", "pointer", "quoted_value"],
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "diagnosis_text": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "abstain": {"type": "boolean"},
            "supporting_references": {"type": "array", "items": reference},
            "alternatives_considered": {"type": "array", "items": {"type": "string"}},
            "factual_claims": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "text": {"type": "string"},
                        "supporting_references": {"type": "array", "items": reference},
                    },
                    "required": ["text", "supporting_references"],
                },
            },
        },
        "required": [
            "diagnosis_text",
            "confidence",
            "abstain",
            "supporting_references",
            "alternatives_considered",
            "factual_claims",
        ],
    }


DiagnosticProcess = DiagnosticBackend
AbstainingDiagnostic = DryRunTestDouble
