"""Connector plugin system: install, list, remove and load tools from plugins.

A plugin is a workspace-local Python module plus a JSON manifest under
`.toolixa/plugins/`. The module must define:

    def register() -> list[dict[str, Any]]:
        return [
            {
                "name": "my_tool",
                "description": "what it does",
                "parameters": {"arg": "description"},
                "handler": my_handler,   # callable(dict) -> ... OR named-param callable
            },
            ...
        ]

Plugin code passes the same AST safety validator as agent-created skills, so
plugins can extend the fleet without weakening the sandbox.
"""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import time
from pathlib import Path
from typing import Any

from toolixa_core.autonomous.evolution import SKILL_NAME_RE, _now, validate_skill_code
from toolixa_core.autonomous.tools import ToolSpec


class PluginManager:
    """Installs and loads sandboxed connector plugins for the whole workspace."""

    def __init__(self, workspace: Path) -> None:
        self.workspace = Path(workspace)
        self._dir = self.workspace / ".toolixa" / "plugins"
        self._errors: list[str] = []

    @property
    def errors(self) -> list[str]:
        return list(self._errors)

    def _code_path(self, name: str) -> Path:
        if not SKILL_NAME_RE.match(name):
            raise ValueError("plugin name must be snake_case, 3-40 chars")
        return self._dir / f"{name}.py"

    def _manifest_path(self, name: str) -> Path:
        if not SKILL_NAME_RE.match(name):
            raise ValueError("plugin name must be snake_case, 3-40 chars")
        return self._dir / f"{name}.json"

    def install(self, name: str, description: str, code: str, version: str = "1.0.0") -> dict[str, Any]:
        path = self._code_path(name)
        if not str(description).strip():
            raise ValueError("description must not be empty")
        source = str(code)
        if not source.strip():
            raise ValueError("code must not be empty")
        validate_skill_code(source)
        if "def register(" not in source:
            raise ValueError("plugin must define register() -> list[dict]")
        if path.is_file() or self._manifest_path(name).is_file():
            raise ValueError(f"plugin already installed: {name}")
        manifest = {
            "name": name,
            "description": str(description).strip()[:300],
            "version": str(version)[:20],
            "author": "plugin-installer",
            "created_at": _now(),
            "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        }
        self._dir.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
        self._manifest_path(name).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return {"installed": name, "version": manifest["version"], "path": str(path)}

    def remove(self, name: str) -> dict[str, Any]:
        code = self._code_path(name)
        manifest = self._manifest_path(name)
        if not code.is_file() and not manifest.is_file():
            raise ValueError(f"plugin not installed: {name}")
        code.unlink(missing_ok=True)
        manifest.unlink(missing_ok=True)
        return {"removed": name}

    def list(self) -> list[dict[str, Any]]:
        if not self._dir.is_dir():
            return []
        metas: list[dict[str, Any]] = []
        for path in sorted(self._dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict):
                metas.append(data)
        return metas

    def _load_module(self, name: str) -> Any:
        path = self._code_path(name)
        if not path.is_file():
            raise ValueError(f"plugin not installed: {name}")
        spec = importlib.util.spec_from_file_location(f"toolixa_plugin_{name}", path)
        if spec is None or spec.loader is None:
            raise ValueError(f"plugin cannot be loaded: {name}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    @staticmethod
    def _wrap(descriptor: dict[str, Any]) -> ToolSpec:
        raw = descriptor["handler"]
        named_params: list[str] = []
        flexible = False
        try:
            sig = inspect.signature(raw)
        except (TypeError, ValueError):
            sig = None
        if sig is not None:
            for param in sig.parameters.values():
                if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
                    flexible = True
                elif param.name not in named_params:
                    named_params.append(param.name)

        def handler(args: dict[str, Any]) -> str:
            call_args = dict(args or {})
            if named_params and not flexible:
                # Named-parameter handlers receive their arguments extracted by name.
                kwargs = {name: call_args[name] for name in named_params if name in call_args}
                result = raw(**kwargs)
            else:
                # Dict handlers (or *args/**kwargs) receive the full argument mapping.
                result = raw(call_args)
            if isinstance(result, str):
                return result
            return json.dumps(result, ensure_ascii=False, indent=2, default=str)

        return ToolSpec(
            str(descriptor.get("name", "")),
            str(descriptor.get("description", "")),
            dict(descriptor.get("parameters") or {}),
            handler,
        )

    def load_tools(self) -> list[ToolSpec]:
        self._errors = []
        tools: list[ToolSpec] = []
        for meta in self.list():
            name = str(meta.get("name", ""))
            try:
                module = self._load_module(name)
                register = getattr(module, "register", None)
                if not callable(register):
                    raise ValueError(f"plugin '{name}' has no register()")
                descriptors = register()
                if not isinstance(descriptors, list):
                    raise ValueError(f"plugin '{name}' register() did not return a list")
                for descriptor in descriptors:
                    if not isinstance(descriptor, dict) or not str(descriptor.get("name", "")):
                        raise ValueError(f"plugin '{name}' returned an invalid tool descriptor")
                    tools.append(self._wrap(descriptor))
            except Exception as exc:  # noqa: BLE001 - a broken plugin must not break the agent
                self._errors.append(f"plugin '{name}': {str(exc)[:200]}")
        return tools


def utc_stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
