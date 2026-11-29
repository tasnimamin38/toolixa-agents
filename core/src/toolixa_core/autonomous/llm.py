"""OpenAI-compatible chat client built on the standard library only."""

from __future__ import annotations

import ipaddress
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"
MAX_PROVIDER_RESPONSE_BYTES = 2 * 1024 * 1024


class LLMError(RuntimeError):
    """A bounded, user-safe LLM failure."""


@dataclass(frozen=True, slots=True)
class LLMConfig:
    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 60.0

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> LLMConfig:
        values = os.environ if environ is None else environ
        api_key = values.get("TOOLIXA_LLM_API_KEY") or ""
        if not api_key:
            raise LLMError("TOOLIXA_LLM_API_KEY is not set; autonomous mode is unavailable.")
        base_url = (values.get("TOOLIXA_LLM_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        endpoint = urlsplit(base_url)
        if not endpoint.hostname or endpoint.username is not None or endpoint.password is not None:
            raise LLMError("TOOLIXA_LLM_BASE_URL must be an absolute URL without embedded credentials.")
        try:
            port = endpoint.port
        except ValueError as exc:
            raise LLMError("TOOLIXA_LLM_BASE_URL has an invalid port.") from exc
        if port is not None and not 1 <= port <= 65535:
            raise LLMError("TOOLIXA_LLM_BASE_URL has an invalid port.")
        try:
            loopback = ipaddress.ip_address(endpoint.hostname).is_loopback
        except ValueError:
            host = endpoint.hostname.lower()
            loopback = host == "localhost" or host.endswith(".localhost")
        if endpoint.scheme != "https" and not (endpoint.scheme == "http" and loopback):
            raise LLMError("Remote LLM endpoints must use HTTPS; HTTP is allowed only for loopback development.")
        model = values.get("TOOLIXA_LLM_MODEL") or DEFAULT_MODEL
        try:
            timeout = float(values.get("TOOLIXA_LLM_TIMEOUT_SECONDS", "60"))
        except ValueError:
            timeout = 60.0
        return cls(base_url=base_url, api_key=api_key, model=model, timeout_seconds=max(1.0, timeout))


@dataclass(frozen=True, slots=True)
class LLMResponse:
    content: str
    model: str
    usage: dict[str, int]
    finish_reason: str


class LLMClient:
    """Minimal chat-completions client; works with any OpenAI-compatible endpoint."""

    def __init__(self, config: LLMConfig) -> None:
        self._config = config

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> LLMClient:
        return cls(LLMConfig.from_env(environ))

    @property
    def model(self) -> str:
        return self._config.model

    def _post(
        self, payload: dict[str, Any], *, timeout_seconds: float | None = None
    ) -> dict[str, Any]:
        timeout = self._config.timeout_seconds
        if timeout_seconds is not None:
            if timeout_seconds <= 0:
                raise LLMError("LLM call deadline has expired.")
            timeout = min(timeout, timeout_seconds)
        request = urllib.request.Request(
            self._config.base_url + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self._config.api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read(MAX_PROVIDER_RESPONSE_BYTES + 1)
                if len(raw) > MAX_PROVIDER_RESPONSE_BYTES:
                    raise LLMError("LLM response exceeded the 2 MiB response limit.")
                return json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise LLMError(f"LLM HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise LLMError(f"LLM request failed: {exc}") from exc

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 2000,
        response_json: bool = False,
        timeout_seconds: float | None = None,
    ) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self._config.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_json:
            payload["response_format"] = {"type": "json_object"}
        try:
            body = self._post(payload, timeout_seconds=timeout_seconds)
        except LLMError as exc:
            if response_json and "HTTP 400" in str(exc):
                payload.pop("response_format", None)
                body = self._post(payload, timeout_seconds=timeout_seconds)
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
