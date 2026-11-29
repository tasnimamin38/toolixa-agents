"""Provider-agnostic LLM client built on the standard library only.

One interface, any provider:
- openai (default): OpenAI, OpenRouter, Groq, Together, Mistral, DeepSeek, Ollama,
  vLLM and every other OpenAI-compatible endpoint.
- anthropic: the native Anthropic Messages API.
- google: the native Google Gemini generateContent API.

Selection is automatic from the base URL, or explicit via TOOLIXA_LLM_PROVIDER.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}

PROVIDER_OPENAI = "openai"
PROVIDER_ANTHROPIC = "anthropic"
PROVIDER_GOOGLE = "google"
KNOWN_PROVIDERS = {PROVIDER_OPENAI, PROVIDER_ANTHROPIC, PROVIDER_GOOGLE}

DEFAULT_PROVIDER_BASE_URLS = {
    PROVIDER_OPENAI: "https://api.openai.com/v1",
    PROVIDER_ANTHROPIC: "https://api.anthropic.com",
    PROVIDER_GOOGLE: "https://generativelanguage.googleapis.com/v1beta",
}

ANTHROPIC_VERSION = "2023-06-01"


class LLMError(RuntimeError):
    """A bounded, user-safe LLM failure."""


def backoff_seconds(attempt: int, retry_after: str | None) -> float:
    """Exponential backoff with a Retry-After override, capped at 8 seconds."""
    if retry_after:
        try:
            return min(8.0, max(0.5, float(retry_after)))
        except ValueError:
            pass
    return min(8.0, 0.5 * (2**attempt))


def detect_provider(base_url: str, explicit: str | None = None) -> str:
    """Resolve the provider from an explicit setting or the base URL."""
    if explicit:
        name = explicit.strip().lower().replace("-", "_")
        if name in {"openai", "openai_compatible", ""}:
            return PROVIDER_OPENAI
        if name in {PROVIDER_ANTHROPIC, PROVIDER_GOOGLE}:
            return name
        raise ValueError(f"unknown provider: {explicit}")
    lowered = base_url.lower()
    if "anthropic" in lowered:
        return PROVIDER_ANTHROPIC
    if "generativelanguage" in lowered or "googleapis" in lowered:
        return PROVIDER_GOOGLE
    return PROVIDER_OPENAI


@dataclass(frozen=True, slots=True)
class LLMConfig:
    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 60.0
    provider: str = PROVIDER_OPENAI

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> LLMConfig:
        values = os.environ if environ is None else environ
        provider = detect_provider(values.get("TOOLIXA_LLM_BASE_URL", ""), values.get("TOOLIXA_LLM_PROVIDER"))
        api_key = values.get("TOOLIXA_LLM_API_KEY") or ""
        if not api_key and provider == PROVIDER_ANTHROPIC:
            api_key = values.get("ANTHROPIC_API_KEY") or ""
        if not api_key and provider == PROVIDER_GOOGLE:
            api_key = values.get("GOOGLE_API_KEY") or values.get("GEMINI_API_KEY") or ""
        if not api_key:
            raise LLMError("TOOLIXA_LLM_API_KEY is not set; autonomous mode is unavailable.")
        base_url = (values.get("TOOLIXA_LLM_BASE_URL") or DEFAULT_PROVIDER_BASE_URLS[provider]).rstrip("/")
        model = values.get("TOOLIXA_LLM_MODEL") or DEFAULT_MODEL
        try:
            timeout = float(values.get("TOOLIXA_LLM_TIMEOUT_SECONDS", "60"))
        except ValueError:
            timeout = 60.0
        return cls(
            base_url=base_url,
            api_key=api_key,
            model=model,
            timeout_seconds=max(1.0, timeout),
            provider=provider,
        )


@dataclass(frozen=True, slots=True)
class LLMResponse:
    content: str
    model: str
    usage: dict[str, int]
    finish_reason: str


def build_anthropic_payload(
    model: str,
    messages: list[dict[str, str]],
    *,
    temperature: float,
    max_tokens: int,
) -> dict[str, Any]:
    """Convert the internal message list to an Anthropic Messages request."""
    system_parts = [str(item.get("content", "")) for item in messages if item.get("role") == "system"]
    converted = [
        {"role": str(item.get("role", "user")), "content": str(item.get("content", ""))}
        for item in messages
        if item.get("role") in {"user", "assistant"}
    ]
    payload: dict[str, Any] = {
        "model": model,
        "max_tokens": max(1, max_tokens),
        "temperature": temperature,
        "messages": converted,
    }
    if system_parts:
        payload["system"] = "\n\n".join(system_parts)
    return payload


def parse_anthropic_response(body: dict[str, Any]) -> tuple[str, dict[str, int], str]:
    blocks = body.get("content") or []
    text = "".join(str(block.get("text", "")) for block in blocks if isinstance(block, dict))
    usage_raw = body.get("usage") or {}
    usage = {
        "prompt_tokens": int(usage_raw.get("input_tokens", 0)),
        "completion_tokens": int(usage_raw.get("output_tokens", 0)),
    }
    return text, usage, str(body.get("stop_reason") or "")


def google_generate_url(base_url: str, model: str, api_key: str) -> str:
    base = base_url.rstrip("/") or DEFAULT_PROVIDER_BASE_URLS[PROVIDER_GOOGLE]
    return f"{base}/models/{model}:generateContent?key={api_key}"


def build_google_payload(
    model: str,
    messages: list[dict[str, str]],
    *,
    temperature: float,
    max_tokens: int,
    response_json: bool = False,
) -> dict[str, Any]:
    """Convert the internal message list to a Gemini generateContent request."""
    system_parts = [str(item.get("content", "")) for item in messages if item.get("role") == "system"]
    contents: list[dict[str, Any]] = []
    for item in messages:
        role = item.get("role")
        if role == "system":
            continue
        contents.append(
            {
                "role": "model" if role == "assistant" else "user",
                "parts": [{"text": str(item.get("content", ""))}],
            }
        )
    generation: dict[str, Any] = {"temperature": temperature, "maxOutputTokens": max(1, max_tokens)}
    if response_json:
        generation["responseMimeType"] = "application/json"
    payload: dict[str, Any] = {"contents": contents, "generationConfig": generation}
    if system_parts:
        payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
    return payload


def parse_google_response(body: dict[str, Any]) -> tuple[str, dict[str, int], str]:
    candidates = body.get("candidates") or []
    text = ""
    finish = ""
    if candidates:
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(str(part.get("text", "")) for part in parts if isinstance(part, dict))
        finish = str(candidates[0].get("finishReason") or "")
    usage_raw = body.get("usageMetadata") or {}
    usage = {
        "prompt_tokens": int(usage_raw.get("promptTokenCount", 0)),
        "completion_tokens": int(usage_raw.get("candidatesTokenCount", 0)),
    }
    return text, usage, finish


class LLMClient:
    """One chat interface for OpenAI-compatible, Anthropic and Google endpoints."""

    def __init__(self, config: LLMConfig) -> None:
        self._config = config

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> LLMClient:
        return cls(LLMConfig.from_env(environ))

    @property
    def model(self) -> str:
        return self._config.model

    @property
    def provider(self) -> str:
        return self._config.provider

    def _send(self, url: str, headers: dict[str, str], payload: dict[str, Any], *, max_attempts: int = 3) -> dict[str, Any]:
        for attempt in range(max(1, max_attempts)):
            request = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=self._config.timeout_seconds) as response:
                    return json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")[:500]
                error: LLMError = LLMError(f"LLM HTTP {exc.code}: {detail}")
                if exc.code not in RETRYABLE_STATUS or attempt == max(1, max_attempts) - 1:
                    raise error from exc
                response_headers = exc.headers or {}
                time.sleep(backoff_seconds(attempt, response_headers.get("Retry-After")))
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                error = LLMError(f"LLM request failed: {exc}")
                if attempt == max(1, max_attempts) - 1:
                    raise error from exc
                time.sleep(backoff_seconds(attempt, None))
        raise LLMError("LLM request failed")

    def _post_openai(self, payload: dict[str, Any], *, max_attempts: int = 3) -> dict[str, Any]:
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + self._config.api_key,
        }
        if "openrouter" in self._config.base_url.lower():
            headers["HTTP-Referer"] = "https://github.com/tasnimamin38/toolixa-agents"
            headers["X-Title"] = "Toolixa Agents"
        return self._send(self._config.base_url + "/chat/completions", headers, payload, max_attempts=max_attempts)

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 2000,
        response_json: bool = False,
    ) -> LLMResponse:
        if self._config.provider == PROVIDER_ANTHROPIC:
            body = self._send(
                self._config.base_url.rstrip("/") + "/v1/messages",
                {
                    "Content-Type": "application/json",
                    "x-api-key": self._config.api_key,
                    "anthropic-version": ANTHROPIC_VERSION,
                },
                build_anthropic_payload(self._config.model, messages, temperature=temperature, max_tokens=max_tokens),
            )
            content, usage, finish = parse_anthropic_response(body)
            return LLMResponse(content=content, model=self._config.model, usage=usage, finish_reason=finish)

        if self._config.provider == PROVIDER_GOOGLE:
            body = self._send(
                google_generate_url(self._config.base_url, self._config.model, self._config.api_key),
                {"Content-Type": "application/json"},
                build_google_payload(
                    self._config.model,
                    messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_json=response_json,
                ),
            )
            content, usage, finish = parse_google_response(body)
            return LLMResponse(content=content, model=self._config.model, usage=usage, finish_reason=finish)

        payload: dict[str, Any] = {
            "model": self._config.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_json:
            payload["response_format"] = {"type": "json_object"}
        try:
            body = self._post_openai(payload)
        except LLMError as exc:
            if response_json and "HTTP 400" in str(exc):
                payload.pop("response_format", None)
                body = self._post_openai(payload)
            else:
                raise
        choices = body.get("choices") or []
        if not choices:
            raise LLMError("LLM returned no choices")
        message = choices[0].get("message") or {}
        usage = body.get("usage") or {}
        return LLMResponse(
            content=str(message.get("content") or ""),
            model=str(body.get("model") or self._config.model),
            usage={key: int(value) for key, value in usage.items() if isinstance(value, (int, float))},
            finish_reason=str(choices[0].get("finish_reason") or ""),
        )
