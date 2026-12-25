"""Deterministic two-layer intent router (T1-1): zero LLM calls on the action path."""
from __future__ import annotations

import re
import time
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ToolCall(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    args: dict[str, Any] = Field(default_factory=dict)


class RouteDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    layer: Literal["layer1", "layer2", "llm"]
    tool_call: ToolCall | None = None
    reason_code: str
    latency_ms: float = 0.0
    llm_calls: int = 0


_NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10, "fifteen": 15, "thirty": 30}
_APP_ALIASES = {
    "chrome": "Chrome",
    "google chrome": "Chrome",
    "edge": "Edge",
    "microsoft edge": "Edge",
    "notepad": "Notepad",
    "calculator": "Calculator",
    "calc": "Calculator",
    "explorer": "Explorer",
    "file explorer": "Explorer",
    "vs code": "VS Code",
    "vscode": "VS Code",
    "visual studio code": "VS Code",
}

_LAYER1_RULES: list[tuple[str, re.Pattern[str], Any]] = [
    ("time_query", re.compile(r"^(?:what(?:'s| is) the time|current time|tell me the time|time now)$", re.I), lambda _m: ToolCall(name="get_time")),
    ("date_query", re.compile(r"^(?:what(?:'s| is) (?:the date|today'?s date)|today'?s date|what day is it)$", re.I), lambda _m: ToolCall(name="get_date")),
    ("capabilities", re.compile(r"^(?:what can you do|what are your capabilities|who are you)$", re.I), lambda _m: ToolCall(name="capabilities")),
    ("system_status", re.compile(r"^(?:system status|resource status|gpu status|memory status|ram status|check system status)$", re.I), lambda _m: ToolCall(name="system_status")),
    ("mode_switch", re.compile(r"^(?:enable |switch to |turn on )?(offline|hybrid)(?: mode)?$", re.I), lambda m: ToolCall(name="set_mode", args={"mode": m[1].lower()})),
    ("mic_off", re.compile(r"^(?:stop listening|turn off (?:the )?microphone|mute (?:the )?mic(?:rophone)?|mic(?:rophone)? off)$", re.I), lambda _m: ToolCall(name="set_mic", args={"enabled": False})),
    ("mic_on", re.compile(r"^(?:start listening|turn on (?:the )?microphone|unmute (?:the )?mic(?:rophone)?|mic(?:rophone)? on)$", re.I), lambda _m: ToolCall(name="set_mic", args={"enabled": True})),
    ("dnd_on", re.compile(r"^(?:be quiet|do not disturb|enable do not disturb|turn on do not disturb|quiet mode)$", re.I), lambda _m: ToolCall(name="set_dnd", args={"enabled": True})),
    ("dnd_off", re.compile(r"^(?:disable do not disturb|turn off do not disturb|exit quiet mode|end do not disturb)$", re.I), lambda _m: ToolCall(name="set_dnd", args={"enabled": False})),
    ("speak_off", re.compile(r"^(?:mute voice|disable speaking|turn off speech)$", re.I), lambda _m: ToolCall(name="set_speaking", args={"enabled": False})),
    ("speak_on", re.compile(r"^(?:unmute voice|enable speaking|turn on speech)$", re.I), lambda _m: ToolCall(name="set_speaking", args={"enabled": True})),
    ("browser_search_explicit", re.compile(r"^open (chrome|edge) and search (google|youtube)(?: for)? (.+)$", re.I), lambda m: ToolCall(name="browser_search", args={"browser": m[1].lower(), "site": m[2].lower(), "query": m[3].strip()})),
    ("open_app", re.compile(r"^(?:open|launch|start) (?:the )?(chrome|google chrome|edge|microsoft edge|notepad|calculator|calc|explorer|file explorer|vs code|vscode|visual studio code)(?: browser| app)?$", re.I), lambda m: ToolCall(name="open_app", args={"name": _APP_ALIASES[m[1].lower()]})),
    ("focus_window", re.compile(r"^(?:switch to|focus|bring up) (?:the )?(chrome|edge|notepad|calculator|explorer|file explorer|vs code|vscode)(?: window| browser| app)?$", re.I), lambda m: ToolCall(name="focus_window", args={"name": _APP_ALIASES[m[1].lower()]})),
    ("open_url", re.compile(r"^(?:open|visit) (https?://\S+|youtube|google|github|wikipedia)(?: (?:in|using|with) (chrome|edge))?$", re.I), lambda m: ToolCall(name="open_url", args={"url": m[1], "browser": (m[2] or "").lower()})),
    ("search_site", re.compile(r"^search (google|youtube)(?: for)? (.+?)(?: in (chrome|edge))?$", re.I), lambda m: ToolCall(name="browser_search", args={"site": m[1].lower(), "query": m[2].strip(), "browser": (m[3] or "chrome").lower()})),
    ("yt_play", re.compile(r"^play (?:the )?(first|second|1st|2nd)(?: youtube)?(?: video| result)?$", re.I), lambda m: ToolCall(name="youtube_play", args={"target": m[1].lower()})),
    ("yt_pause", re.compile(r"^pause(?: it| playback| video| the video| youtube| the youtube video| youtube video)?$", re.I), lambda _m: ToolCall(name="youtube_pause")),
    ("yt_resume", re.compile(r"^resume(?: it| playback| video| the video| youtube| the youtube video| youtube video)?$", re.I), lambda _m: ToolCall(name="youtube_resume")),
    ("list_tabs", re.compile(r"^(?:list|show) (?:open )?tabs|which tabs are open$", re.I), lambda _m: ToolCall(name="list_tabs")),
    ("next_tab", re.compile(r"^(?:next tab|switch to next tab)$", re.I), lambda _m: ToolCall(name="switch_tab", args={"target": "next"})),
    ("switch_tab", re.compile(r"^switch (?:to )?tab (\d+)$", re.I), lambda m: ToolCall(name="switch_tab", args={"target": m[1]})),
    ("new_tab", re.compile(r"^(?:open |create )?(?:a )?new (?:browser )?tab(?: in (chrome|edge))?$", re.I), lambda m: ToolCall(name="new_tab", args={"browser": (m[1] or "").lower()})),
    ("list_yt_results", re.compile(r"^(?:list|read) (?:youtube|search) results$", re.I), lambda _m: ToolCall(name="list_results")),
    ("create_folder", re.compile(r"^create (?:a )?(?:test )?folder (?:called |named )?([\w .-]{1,80})$", re.I), lambda m: ToolCall(name="create_folder", args={"name": m[1].strip()})),
    ("read_file", re.compile(r"^read (?:the )?file ([\w .-]{1,100})$", re.I), lambda m: ToolCall(name="read_file", args={"filename": m[1].strip()})),
    ("rename_file", re.compile(r"^rename (?:the )?file ([\w .-]{1,100}) to ([\w .-]{1,100})$", re.I), lambda m: ToolCall(name="rename_file", args={"src": m[1].strip(), "dst": m[2].strip()})),
    ("move_file", re.compile(r"^move (?:the )?file ([\w .-]{1,100}) to (?:folder )?([\w .-]{1,80})$", re.I), lambda m: ToolCall(name="move_file", args={"src": m[1].strip(), "folder": m[2].strip()})),
    ("find_file", re.compile(r"^find (?:the )?file (.+)$", re.I), lambda m: ToolCall(name="find_file", args={"query": m[1].strip()})),
    ("screen_observe", re.compile(r"^(?:what(?:'s| is) on (?:my |the )?screen|describe my screen|read this window|which application is open|what buttons are visible)$", re.I), lambda _m: ToolCall(name="observe_window")),
    ("arithmetic", re.compile(r"^(?:what is |calculate )?(-?\d{1,10}) (plus|minus|times|divided by) (-?\d{1,10})$", re.I), lambda m: ToolCall(name="arithmetic", args={"left": int(m[1]), "op": m[2].lower(), "right": int(m[3])})),
    ("reminder_set", re.compile(r"^remind me (?:about |to )?(.+?) in (\d+|one|two|three|four|five|ten|fifteen|thirty) (minute|minutes|hour|hours)$", re.I), lambda m: ToolCall(name="set_reminder", args={"text": m[1].strip(), "in_minutes": (int(m[2]) if m[2].isdigit() else _NUM_WORDS[m[2].lower()]) * (60 if m[3].lower().startswith("hour") else 1)})),
    ("remember", re.compile(r"^remember (?:that )?(.+)$", re.I), lambda m: ToolCall(name="remember", args={"fact": m[1].strip()})),
    ("volume_control", re.compile(r"^(?:set volume to (\d{1,3})%?|volume (up|down|mute|unmute))$", re.I), lambda m: ToolCall(name="volume", args={"level": int(m[1]) if m[1] else None, "action": (m[2] or "set").lower()})),
]

_LAYER2_KEYWORDS: list[tuple[str, set[str], dict[str, Any]]] = [
    ("system_status", {"ram", "vram", "gpu", "memory", "usage", "status"}, {}),
    ("list_tabs", {"tabs", "open", "browser"}, {}),
    ("observe_window", {"screen", "window", "visible", "buttons"}, {}),
    ("capabilities", {"capabilities", "help", "features"}, {}),
]


class IntentRouter:
    """Routes commands deterministically before touching any LLM."""

    def route(self, text: str) -> RouteDecision:
        t0 = time.perf_counter()
        cleaned = text.strip().rstrip(".?!")
        if not cleaned:
            return RouteDecision(layer="llm", reason_code="empty_input", latency_ms=round((time.perf_counter() - t0) * 1000, 3))

        for code, pattern, builder in _LAYER1_RULES:
            match = pattern.fullmatch(cleaned)
            if match:
                return RouteDecision(
                    layer="layer1",
                    tool_call=builder(match),
                    reason_code=f"l1:{code}",
                    latency_ms=round((time.perf_counter() - t0) * 1000, 3),
                    llm_calls=0,
                )

        # Layer 2: tiny keyword scorer (no ML model).
        tokens = set(re.findall(r"[a-z0-9]+", cleaned.lower()))
        best_tool, best_score, best_args = "", 0, {}
        for tool_name, kws, args in _LAYER2_KEYWORDS:
            score = len(tokens & kws)
            if score > best_score:
                best_tool, best_score, best_args = tool_name, score, args
        if best_score >= 2:
            return RouteDecision(
                layer="layer2",
                tool_call=ToolCall(name=best_tool, args=best_args),
                reason_code=f"l2:{best_tool}",
                latency_ms=round((time.perf_counter() - t0) * 1000, 3),
                llm_calls=0,
            )

        return RouteDecision(
            layer="llm",
            reason_code="no_deterministic_match",
            latency_ms=round((time.perf_counter() - t0) * 1000, 3),
            llm_calls=0,
        )
