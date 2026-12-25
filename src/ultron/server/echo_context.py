"""Permission-gated screen context, reference resolution, and brief proactivity for ECHO."""
from __future__ import annotations

import re
import threading
import time
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ScreenContext(BaseModel):
    """Structured accessibility-first observation of the active window."""
    model_config = ConfigDict(extra="forbid")

    active_app: str = ""
    window_title: str = ""
    url: str = ""
    accessible_text: str = ""
    controls: list[str] = Field(default_factory=list)
    timestamp: float = Field(default_factory=time.time)
    confidence: float = 0.0
    source: str = "uia"


_ORDINAL_MAP = {
    "first": 0, "1st": 0,
    "second": 1, "2nd": 1,
    "third": 2, "3rd": 2,
    "fourth": 3, "4th": 3,
    "fifth": 4, "5th": 4,
}


class ContextStore:
    """Session-scoped context for resolving references like 'open that' or 'the third one'."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[str, dict[str, Any]] = {}

    def record(self, conv: str, *, items: list[dict[str, Any]] | None = None, last_target: dict[str, Any] | None = None, last_screen: ScreenContext | None = None) -> None:
        with self._lock:
            state = self._sessions.setdefault(conv, {"items": [], "last_target": None, "last_screen": None, "updated_at": 0.0})
            if items is not None:
                state["items"] = list(items)
            if last_target is not None:
                state["last_target"] = dict(last_target)
            if last_screen is not None:
                state["last_screen"] = last_screen
            state["updated_at"] = time.time()

    def get_state(self, conv: str) -> dict[str, Any]:
        with self._lock:
            return dict(self._sessions.get(conv, {"items": [], "last_target": None, "last_screen": None}))

    def resolve_reference(self, conv: str, phrase: str) -> dict[str, Any] | None:
        """Resolve 'that', 'it', or 'the third one' from recent session context.

        Returns None when ambiguous or unavailable so ECHO asks instead of guessing.
        """
        low = phrase.strip().lower().rstrip(".?!")
        state = self.get_state(conv)
        if re.search(r"\b(?:that|it|this one|that one)\b", low):
            if state.get("last_target"):
                return dict(state["last_target"])
            items = state.get("items") or []
            return dict(items[0]) if len(items) == 1 else None

        for word, idx in _ORDINAL_MAP.items():
            if re.search(rf"\b(?:the\s+)?{word}(?:\s+(?:one|result|video|item|link|tab|button))?\b", low):
                items = state.get("items") or []
                if 0 <= idx < len(items):
                    return dict(items[idx])
                return None

        # Match by color/label word against recent controls/items when unique
        if m := re.search(r"\b(?:the\s+)?([a-z]{3,16})\s+(?:one|button|link|control)\b", low):
            needle = m[1]
            matches = [it for it in (state.get("items") or []) if needle in str(it.get("label") or it.get("title") or "").lower()]
            if len(matches) == 1:
                return dict(matches[0])
        return None


_DEFAULT_STORE = ContextStore()


def get_context_store() -> ContextStore:
    return _DEFAULT_STORE


def capture_screen_context(*, authorized: bool = True) -> ScreenContext:
    """Read active window via UI Automation only (no screenshot persisted, secrets redacted)."""
    if not authorized:
        return ScreenContext(confidence=0.0, source="denied")
    try:
        import uiautomation as auto
        from ultron.server import desktop_control as desktop
        from ultron.server.ultron_safety import looks_secret, redact

        with auto.UIAutomationInitializerInThread():
            win = desktop._window("")
            if win is None or not win.NativeWindowHandle:
                return ScreenContext(confidence=0.0, source="uia")
            title = redact(win.Name or "")
            controls_raw = [e for e in desktop._snapshot(win, fresh=True) if not e.password]
            controls = list(dict.fromkeys(
                redact(e.name) for e in controls_raw
                if e.name and not looks_secret(e.name) and e.type in {"Button", "MenuItem", "Hyperlink", "ComboBox", "Edit"}
            ))[:25]
            return ScreenContext(
                active_app=title.split(" - ")[-1].strip() if " - " in title else title,
                window_title=title,
                controls=controls,
                timestamp=time.time(),
                confidence=0.9 if controls else 0.5,
                source="uia",
            )
    except Exception:
        return ScreenContext(confidence=0.0, source="uia_unavailable")


_NEXT_STEP_SUGGESTIONS: dict[str, str] = {
    "browser_search": "Want me to open the first result?",
    "read_file": "Want me to summarize it?",
    "write_file": "Want me to open it in Notepad?",
    "create_folder": "Want me to save a notes file inside it?",
    "set_reminder": "Want to see your upcoming reminders?",
    "observe_window": "Want me to explain a specific control or button?",
}


def suggest_next_step(completed_tool: str, *, dnd: bool = False, mic_enabled: bool = True) -> str | None:
    """Return at most ONE brief follow-up suggestion; suppressed when DND or mic is OFF."""
    if dnd or not mic_enabled:
        return None
    return _NEXT_STEP_SUGGESTIONS.get(completed_tool)
