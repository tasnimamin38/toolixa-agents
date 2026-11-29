"""Coding skill: dependency-free linting and code-writing guardrails."""

from __future__ import annotations

import json
from typing import Any


def lint_code(text: str, language: str) -> dict[str, Any]:
    """Basic offline sanity lint for the languages agents generate most."""
    language = language.strip().lower()
    issues: list[str] = []
    if language == "python":
        try:
            compile(text, "<generated>", "exec")
        except SyntaxError as exc:
            issues.append(f"syntax error at line {exc.lineno}: {exc.msg}")
    elif language == "json":
        try:
            json.loads(text)
        except json.JSONDecodeError as exc:
            issues.append(f"invalid JSON: {exc.msg}")
    elif language in {"javascript", "js", "typescript", "ts"}:
        issues.extend(_balance_check(text))
    elif language == "html":
        issues.extend(_html_check(text))
    else:
        issues.append(f"no offline linter for language '{language}'; review manually")
    return {"language": language, "ok": not issues, "issues": issues}


def _balance_check(text: str) -> list[str]:
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[str] = []
    quote: str | None = None
    escaped = False
    for index, char in enumerate(text):
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in {"'", '"', "`"}:
            quote = char
        elif char in "([{":
            stack.append(char)
        elif char in ")]}":
            if not stack or stack.pop() != pairs[char]:
                return [f"unbalanced '{char}' near offset {index}"]
    if quote:
        issues = [f"unclosed string literal starting with {quote}"]
    else:
        issues = [f"unclosed '{stack[-1]}'"] if stack else []
    return issues


def _html_check(text: str) -> list[str]:
    issues: list[str] = []
    for tag in ("html", "head", "body"):
        openings = text.lower().count(f"<{tag}")
        closings = text.lower().count(f"</{tag}>")
        if openings and openings != closings:
            issues.append(f"<{tag}> opened {openings} times but closed {closings} times")
    return issues
