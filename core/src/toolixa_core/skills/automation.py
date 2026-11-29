"""Desktop automation skill: optional pyautogui adapter, never a hard dependency."""

from __future__ import annotations

from typing import Any


class AutomationUnavailable(RuntimeError):
    """Raised when desktop automation is requested but pyautogui is not installed."""


def desktop_controller() -> Any:
    """Return the pyautogui module if installed; otherwise raise a clear error."""
    try:
        import pyautogui  # type: ignore[import-not-found]
    except ImportError as exc:
        raise AutomationUnavailable(
            "desktop automation needs pyautogui: pip install pyautogui pillow "
            "(on Linux also: sudo apt install scrot python3-tk)"
        ) from exc
    pyautogui.FAILSAFE = True
    return pyautogui
