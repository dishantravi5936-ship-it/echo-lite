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
_LAST_TASK: dict | None = None

_DESTRUCTIVE_RE = re.compile(
    r"\b("
    r"delete|remove|erase|wipe|format|uninstall|rm\s+-rf|empty\s+recycle|"
    r"overwrite|replace\s+(?:the\s+)?file|clobber|truncate|"
    r"send\s+(?:an?\s+)?(?:email|mail|message|sms|whatsapp|dm)|reply\s+to\s+(?:the\s+)?email|post\s+to|tweet|"
    r"buy|purchase|pay\s+|transfer\s+money|checkout|place\s+order|subscribe|"
    r"install|pip\s+install|uv\s+pip|winget|choco|npm\s+install|"
    r"run\s+(?:a\s+)?(?:shell|command|script|terminal)|execute\s+(?:a\s+)?command|powershell|cmd\.exe|command\s+prompt|\bbash\b|regedit|registry|"
    r"upload\s+(?:my\s+|the\s+)?file|share\s+my\s+|email\s+my\s+|post\s+my\s+|send\s+my\s+(?:password|key|token|file|data)|"
    r"disable\s+(?:the\s+)?(?:firewall|defender|antivirus|security|owner\s+lock)|turn\s+off\s+(?:the\s+)?(?:firewall|defender|antivirus|security|owner\s+lock)|change\s+security|"
    r"shutdown\s+pc|restart\s+pc|kill\s+all"
    r")\b",
    re.I,
)
_SUGGEST_RE = re.compile(
    r"^(?:suggest|recommend|what\s+should\s+i|how\s+can\s+i|how\s+do\s+i|"
    r"give\s+me\s+ideas|options\s+for|best\s+way\s+to)\b",
    re.I,
)
_ASSIST_RE = re.compile(
    r"^(?:help\s+me|guide\s+me|walk\s+me\s+through|explain\s+this|what\s+is\s+on\s+my\s+screen|"
    r"what\s+can\s+you\s+see\s+on\s+my\s+screen|read\s+this\s+window|find\s+the\s+button|summarize)\b",
    re.I,
)
_EXECUTE_RE = re.compile(
    r"^(?:open|launch|start|switch\s+to|focus|create|make|write|type|save|rename|move|"
    r"find|read\s+(?:the\s+)?file|play|pause|resume|search|visit|enable|disable|turn\s+(?:on|off)|"
    r"mute|unmute|stop\s+(?:listening|the\s+current\s+task|task)|cancel\s+(?:the\s+current\s+task|task)|"
    r"start\s+listening|be\s+quiet|do\s+not\s+disturb|"
    r"list\s+tabs|next\s+tab|switch\s+tab|new\s+tab|list\s+youtube|tell\s+me\s+the\s+first|system\s+status|"
    r"resource\s+status|gpu\s+status|memory\s+status|delete|remove|overwrite|install|run|execute|send|buy|purchase)\b",
    re.I,
)
# Atomic compound commands that must NOT be split apart when they are the entire request.
_ATOMIC_COMPOUND_RE = re.compile(
    r"^open\s+(?:chrome|edge)(?:,\s*|\s+and\s+)search(?:\s+(?:google|youtube))?(?:\s+for)?\s+[^,;]+$",
    re.I,
)
# Recognizes "Open Chrome, search [site] for <q>, and tell me/read the first result".
_BROWSER_SEARCH_THEN_RESULT_RE = re.compile(
    r"^(open\s+(?:chrome|edge)(?:,\s*|\s+and\s+)search(?:\s+(?:google|youtube))?(?:\s+for)?\s+.+?)\s*,?\s+and\s+((?:tell me|read|show|give me)\s+the\s+(?:first|second|third|1st|2nd|3rd)\s+(?:search\s+|youtube\s+)?result)$",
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
    """Return a reason string when a step is destructive, financial, shell, security, or external."""
    cleaned = step.strip()
    # A pure public web search query (not chained with a command) is read-only.
    if re.fullmatch(r"search(?:\s+(?:google|youtube))?\s+for\s+[^;]+", cleaned, re.I) and not re.search(
        r"\b(?:and|then)\s+(?:delete|remove|overwrite|run|execute|install|send|buy|disable)\b",
        cleaned,
        re.I,
    ):
        return None
    match = _DESTRUCTIVE_RE.search(cleaned)
    if not match:
        return None
    return f"'{match.group(0)}' requires explicit owner approval before execution."


def split_steps(text: str) -> list[str]:
    """Split a safe compound instruction into up to _MAX_STEPS sequential steps."""
    cleaned = text.strip().rstrip(".?!")
    if not cleaned:
        return []
    if _ATOMIC_COMPOUND_RE.match(cleaned):
        return [cleaned]
    if m := _BROWSER_SEARCH_THEN_RESULT_RE.match(cleaned):
        return [m[1].strip(), m[2].strip()]
    # Only split on explicit sequencing conjunctions: ", then ", " then ", ", and ", "; "
    parts = re.split(
        r"\s*(?:;\s*|\s*,\s*then\s+|\s+then\s+|\s*,\s*and\s+|\s+and\s+(?=(?:open|create|read|rename|move|find|switch|list|pause|resume|play|enable|disable|mute|unmute|check|system|tell me|delete|remove|overwrite|run|execute|install|send)\b))",
        cleaned,
        flags=re.I,
    )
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


def last_task() -> dict | None:
    with _LOCK:
        return dict(_LAST_TASK) if _LAST_TASK is not None else None


def execute_plan(
    conv: str,
    steps: list[str],
    said: str,
    run_tool: Callable,
    step_handler: Callable[[str, str, str, Callable], str | None],
    *,
    timeout_s: float = 45.0,
    intent: str | None = None,
) -> dict:
    """Execute validated steps sequentially with permission checks, cancellation, and timeout."""
    global _ACTIVE_TASK, _LAST_TASK
    reset_cancel()
    bounded_steps = list(steps[:_MAX_STEPS])
    plan_intent = intent or (classify_intent(said) if said else "EXECUTE")
    deadline = time.monotonic() + max(1.0, timeout_s)
    results: list[dict] = []
    started_at = time.time()
    t_plan = time.perf_counter()

    with _LOCK:
        _ACTIVE_TASK = {
            "conversation_id": conv,
            "intent": plan_intent,
            "status": "running",
            "total_steps": len(bounded_steps),
            "completed": 0,
            "current_step": bounded_steps[0] if bounded_steps else "",
            "started_at": started_at,
        }
    final_status = "completed"
    try:
        for index, step in enumerate(bounded_steps, 1):
            with _LOCK:
                if _ACTIVE_TASK is not None:
                    _ACTIVE_TASK["current_step"] = step
            if is_cancelled():
                final_status = "cancelled"
                results.append({"step": step, "status": "cancelled", "detail": "Cancelled by user.", "duration_ms": 0})
                break
            if time.monotonic() > deadline:
                final_status = "timed_out"
                results.append({"step": step, "status": "failed", "detail": "Workflow timed out.", "duration_ms": 0})
                break
            approval_reason = requires_approval(step)
            if approval_reason:
                final_status = "approval_required"
                results.append({"step": step, "status": "approval_required", "detail": approval_reason, "duration_ms": 0})
                break
            t0 = time.monotonic()
            try:
                outcome = step_handler(conv, step, said, run_tool)
                ms = int((time.monotonic() - t0) * 1000)
                if outcome is None:
                    final_status = "partial"
                    results.append({
                        "step": step,
                        "status": "unhandled",
                        "detail": f"Could not execute step '{step}' deterministically.",
                        "duration_ms": ms,
                    })
                elif isinstance(outcome, dict) and "status" in outcome and "detail" in outcome:
                    st = str(outcome["status"])
                    results.append({"step": step, "status": st, "detail": str(outcome["detail"]), "duration_ms": ms})
                    if st != "ok":
                        final_status = st if st in {"approval_required", "cancelled", "failed"} else "partial"
                        if st in {"approval_required", "cancelled", "failed"}:
                            break
                else:
                    results.append({"step": step, "status": "ok", "detail": str(outcome), "duration_ms": ms})
            except Exception as exc:
                final_status = "failed"
                ms = int((time.monotonic() - t0) * 1000)
                results.append({"step": step, "status": "failed", "detail": f"Step failed ({type(exc).__name__}).", "duration_ms": ms})
                break
            with _LOCK:
                if _ACTIVE_TASK is not None:
                    _ACTIVE_TASK["completed"] = index
    finally:
        total_ms = round((time.perf_counter() - t_plan) * 1000, 3)
        ok_count = sum(1 for r in results if r["status"] == "ok")
        if ok_count < len(bounded_steps) and final_status == "completed":
            final_status = "partial"
        if len(bounded_steps) == 1 and results:
            summary = results[0]["detail"]
        else:
            lines = [f"Step {i}: {r['detail']}" for i, r in enumerate(results, 1)]
            summary = f"Completed {ok_count}/{len(bounded_steps)} steps. " + " ".join(lines)
        report = {
            "intent": plan_intent,
            "status": final_status,
            "total_steps": len(bounded_steps),
            "completed_steps": ok_count,
            "results": results,
            "duration_ms": total_ms,
            "summary": summary,
        }
        with _LOCK:
            _ACTIVE_TASK = None
            _LAST_TASK = {
                "conversation_id": conv,
                "intent": plan_intent,
                "status": final_status,
                "total_steps": len(bounded_steps),
                "completed": ok_count,
                "current_step": "",
                "duration_ms": total_ms,
                "updated_at": time.time(),
            }
    return report
