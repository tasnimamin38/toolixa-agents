"""Tests for the multi-provider LLM layer."""

from __future__ import annotations

import pytest

from toolixa_core.autonomous.llm import (
    LLMConfig,
    LLMError,
    build_anthropic_payload,
    build_google_payload,
    detect_provider,
    google_generate_url,
    parse_anthropic_response,
    parse_google_response,
)


def test_detect_provider_explicit_and_automatic() -> None:
    assert detect_provider("https://api.openai.com/v1") == "openai"
    assert detect_provider("https://openrouter.ai/api/v1") == "openai"
    assert detect_provider("https://api.anthropic.com") == "anthropic"
    assert detect_provider("https://generativelanguage.googleapis.com/v1beta") == "google"
    assert detect_provider("https://x.y", "Anthropic") == "anthropic"
    assert detect_provider("https://x.y", "openai-compatible") == "openai"
    with pytest.raises(ValueError):
        detect_provider("https://x.y", "quantum")


def test_anthropic_payload_and_parse_roundtrip() -> None:
    messages = [
        {"role": "system", "content": "You are terse."},
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": "hi"},
        {"role": "user", "content": "bye"},
    ]
    payload = build_anthropic_payload("claude-3-5-sonnet", messages, temperature=0.1, max_tokens=100)
    assert payload["model"] == "claude-3-5-sonnet"
    assert payload["max_tokens"] == 100
    assert payload["system"] == "You are terse."
    assert [item["role"] for item in payload["messages"]] == ["user", "assistant", "user"]
    body = {"content": [{"type": "text", "text": "done"}], "usage": {"input_tokens": 12, "output_tokens": 3}, "stop_reason": "end_turn"}
    text, usage, finish = parse_anthropic_response(body)
    assert text == "done"
    assert usage == {"prompt_tokens": 12, "completion_tokens": 3}
    assert finish == "end_turn"


def test_google_payload_and_parse_roundtrip() -> None:
    messages = [
        {"role": "system", "content": "You are terse."},
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": "hi"},
    ]
    payload = build_google_payload("gemini-2.0-flash", messages, temperature=0.2, max_tokens=50, response_json=True)
    assert payload["generationConfig"]["responseMimeType"] == "application/json"
    assert payload["generationConfig"]["maxOutputTokens"] == 50
    assert payload["systemInstruction"]["parts"][0]["text"] == "You are terse."
    assert [item["role"] for item in payload["contents"]] == ["user", "model"]
    body = {
        "candidates": [{"content": {"parts": [{"text": "ok"}]}, "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 2},
    }
    text, usage, finish = parse_google_response(body)
    assert text == "ok"
    assert usage == {"prompt_tokens": 7, "completion_tokens": 2}
    assert finish == "STOP"


def test_google_url_and_config_fallbacks() -> None:
    url = google_generate_url("https://generativelanguage.googleapis.com/v1beta", "gemini-2.0-flash", "K")
    assert url.endswith("/models/gemini-2.0-flash:generateContent?key=K")
    config = LLMConfig.from_env({"TOOLIXA_LLM_API_KEY": "k"})
    assert config.provider == "openai"
    config_anthropic = LLMConfig.from_env({"ANTHROPIC_API_KEY": "k2", "TOOLIXA_LLM_PROVIDER": "anthropic"})
    assert config_anthropic.provider == "anthropic"
    assert config_anthropic.api_key == "k2"
    with pytest.raises(LLMError):
        LLMConfig.from_env({})
