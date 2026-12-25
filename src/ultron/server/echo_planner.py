"""Bounded, cancellable multi-step task planner and intent classifier for ECHO."""
from __future__ import annotations

import re
import threading
import time
from typing import Callable

_MAX_STEPS = 5
_CANCEL_EVENT = threading.Event()
_LOCK = threading.Lock()
_ACTIVE_TASK: dict | None = None

_DESTRUCTIVE_RE = re.compile(
    r"\b(delete|remove|erase|wipe|format|uninstall|rm\s+-rf|empty\s+recycle|"
    r"send\s+(?:an?\s+)?email|post\s+to|tweet|buy|purchase|pay\s+|transfer\s+money|"
    r"checkout|place\s+order|shutdown\s+pc|restart\s+pc|kill\s+all)\b",
    re.I,
)
_SUGGEST_RE = re.compile(
    r"^(?:suggest|recommend|what\s+should\s+i|how\s+can\s+i|how\s+do\s+i|"
    r"give\s+me\s+ideas|options\s+for|best\s+way\s+to)\b",
    re.I,
)
_ASSIST_RE = re.compile(
    r"^(?:help\s+me|guide\s+me|walk\s+me\s+through|explain\s+this|what\s+is\s+on\s+my\s+screen|"
    r"read\s+this\s+window|find\s+the\s+button|summarize)\b",
    re.I,
)
_EXECUTE_RE = re.compile(
    r"^(?:open|launch|start|switch\s+to|focus|create|make|write|type|save|rename|move|"
    r"find|read\s+file|play|pause|resume|search|visit|enable|disable|turn\s+(?:on|off)|"
    r"mute|unmute|stop\s+listening|start\s+listening|be\s+quiet|do\s+not\s+disturb|"
    r"list\s+tabs|next\s+tab|switch\s+tab|new\s+tab|list\s+youtube|system\s+status|"
    r"resource\s+status|gpu\s+status|memory\s+status|delete|remove)\b",
    re.I,
)
# Atomic compound commands that must NOT be split apart.
_ATOMIC_COMPOUND_RE = re.compile(
    r"^open\s+(?:chrome|edge)\s+and\s+search\s+(?:google|youtube)\b",
    re.I,
)


def classify_intent(text: str) -> str:
    """Classify a user request into ANSWER, SUGGEST, ASSIST, or EXECUTE."""
    cleaned = text.strip().rstrip(".?!")
    if not cleaned:
        return "ANSWER"
    if _SUGGEST_RE.search(cleaned):
        return "SUGGEST"
    if _ASSIST_RE.search(cleaned):
        return "ASSIST"
    if _EXECUTE_RE.search(cleaned):
        return "EXECUTE"
    return "ANSWER"


def requires_approval(step: str) -> str | None:
    """Return a reason string when a step is destructive, financial, or external."""
    match = _DESTRUCTIVE_RE.search(step)
    if not match:
        return None
    return f"'{match.group(0)}' requires explicit owner approval before execution."


def split_steps(text: str) -> list[str]:
    """Split a safe compound instruction into up to _MAX_STEPS sequential steps."""
    cleaned = text.strip().rstrip(".?!")
    if not cleaned or _ATOMIC_COMPOUND_RE.match(cleaned):
        return [cleaned] if cleaned else []
    # Only split on explicit sequencing conjunctions: ", then ", " then ", ", and ", "; "
    parts = re.split(r"\s*(?:;\s*|\s*,\s*then\s+|\s+then\s+|\s*,\s*and\s+|\s+and\s+(?=(?:open|create|read|rename|move|find|switch|list|pause|resume|play|enable|disable|mute|unmute|check|system)\b))", cleaned, flags=re.I)
    steps = [p.strip() for p in parts if p and p.strip()]
    return steps[:_MAX_STEPS]


def cancel_active() -> bool:
    """Signal the currently running multi-step workflow to stop immediately."""
    _CANCEL_EVENT.set()
    with _LOCK:
        return _ACTIVE_TASK is not None


def reset_cancel() -> None:
    _CANCEL_EVENT.clear()


def is_cancelled() -> bool:
    return _CANCEL_EVENT.is_set()


def active_task() -> dict | None:
    with _LOCK:
        return dict(_ACTIVE_TASK) if _ACTIVE_TASK is not None else None


def execute_plan(
    conv: str,
    steps: list[str],
    said: str,
    run_tool: Callable,
    step_handler: Callable[[str, str, str, Callable], str | None],
    *,
    timeout_s: float = 45.0,
) -> dict:
    """Execute validated steps sequentially with permission checks, cancellation, and timeout."""
    global _ACTIVE_TASK
    reset_cancel()
    deadline = time.monotonic() + max(1.0, timeout_s)
    results: list[dict] = []
    with _LOCK:
        _ACTIVE_TASK = {"conversation_id": conv, "total_steps": len(steps), "completed": 0, "started_at": time.time()}
    try:
        for index, step in enumerate(steps, 1):
            if is_cancelled():
                results.append({"step": step, "status": "cancelled", "detail": "Cancelled by user.", "duration_ms": 0})
                break
            if time.monotonic() > deadline:
                results.append({"step": step, "status": "failed", "detail": "Workflow timed out.", "duration_ms": 0})
                break
            approval_reason = requires_approval(step)
            if approval_reason:
                results.append({"step": step, "status": "approval_required", "detail": approval_reason, "duration_ms": 0})
                break
            t0 = time.monotonic()
            try:
                outcome = step_handler(conv, step, said, run_tool)
                ms = int((time.monotonic() - t0) * 1000)
                if outcome is None:
                    results.append({"step": step, "status": "unhandled", "detail": f"Could not execute step '{step}' deterministically.", "duration_ms": ms})
                else:
                    results.append({"step": step, "status": "ok", "detail": outcome, "duration_ms": ms})
            except Exception as exc:
                ms = int((time.monotonic() - t0) * 1000)
                results.append({"step": step, "status": "failed", "detail": f"Step failed ({type(exc).__name__}).", "duration_ms": ms})
                break
            with _LOCK:
                if _ACTIVE_TASK is not None:
                    _ACTIVE_TASK["completed"] = index
    finally:
        with _LOCK:
            _ACTIVE_TASK = None

    ok_count = sum(1 for r in results if r["status"] == "ok")
    lines = [f"Step {i}: {r['detail']}" for i, r in enumerate(results, 1)]
    if ok_count == len(steps) and steps:
        summary = f"Completed {ok_count}/{len(steps)} steps. " + " ".join(lines)
    else:
        summary = f"Completed {ok_count}/{len(steps)} steps. " + " ".join(lines)
    return {
        "intent": "EXECUTE",
        "total_steps": len(steps),
        "completed_steps": ok_count,
        "results": results,
        "summary": summary,
    }
