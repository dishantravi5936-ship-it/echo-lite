"""Pydantic-validated typed tool registry with Guardian gates and post-condition verification for ECHO."""
from __future__ import annotations

import hashlib
import time
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Callable, Iterator, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ultron.core.paths import get_config_dir
from ultron.server import echo_settings

_WORKSPACE = get_config_dir() / "demo-workspace"
_WORKSPACE_OVERRIDE: ContextVar[Path | None] = ContextVar("echo_ws_override", default=None)


def active_workspace() -> Path:
    return _WORKSPACE_OVERRIDE.get() or _WORKSPACE


@contextmanager
def workspace_scope(path: Path) -> Iterator[None]:
    """Thread-safe workspace override used by echo_actions and tests."""
    tok = _WORKSPACE_OVERRIDE.set(path)
    try:
        yield
    finally:
        _WORKSPACE_OVERRIDE.reset(tok)


class ToolResult(BaseModel):
    """Structured outcome returned by every typed ECHO tool."""
    model_config = ConfigDict(extra="forbid")

    tool: str
    ok: bool
    output: str
    verified: bool
    verification_detail: str = ""
    error_code: str = ""
    llm_calls: int = 0
    duration_ms: int = 0
    data: dict[str, Any] = Field(default_factory=dict)


class SetModeArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["offline", "hybrid"]


class SetBoolSettingArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


class CreateFolderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80, pattern=r"^[\w .-]+$")


class ReadFileArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(min_length=1, max_length=100, pattern=r"^[\w .-]+$")


class WriteFileArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(min_length=1, max_length=100, pattern=r"^[\w .-]+$")
    content: str = Field(max_length=20000)


class RenameFileArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    src: str = Field(min_length=1, max_length=100, pattern=r"^[\w .-]+$")
    dst: str = Field(min_length=1, max_length=100, pattern=r"^[\w .-]+$")


class MoveFileArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    src: str = Field(min_length=1, max_length=100, pattern=r"^[\w .-]+$")
    folder: str = Field(min_length=1, max_length=80, pattern=r"^[\w .-]+$")


class FindFileArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=120)


class ArithmeticArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    left: int
    op: Literal["plus", "minus", "times", "divided by"]
    right: int


class EmptyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BrowserSearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    browser: Literal["chrome", "edge", ""] = ""
    site: Literal["google", "youtube", "search"] = "search"
    query: str = Field(min_length=1, max_length=200)


class BrowserOpenUrlArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(min_length=4, max_length=500)
    browser: Literal["chrome", "edge", ""] = ""


class BrowserTabsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["list", "new", "switch"]
    target: str = Field(default="", max_length=20)
    browser: Literal["chrome", "edge", ""] = ""


class BrowserNavArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["back", "forward", "reload", "page_info", "identity"]
    browser: Literal["chrome", "edge", ""] = ""


class BrowserYoutubeArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["play", "pause", "resume", "list_results", "first_result"]
    target: str = Field(default="", max_length=160)


class DeleteGuardArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: str = Field(min_length=1, max_length=200)


class OpenAppArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=60)


class RememberArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fact: str = Field(min_length=1, max_length=300)


class SetReminderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=200)
    in_minutes: int = Field(ge=1, le=525600)


class ObserveWindowArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    read_text: bool = False


class _RegisteredTool:
    def __init__(
        self,
        name: str,
        description: str,
        schema: type[BaseModel],
        handler: Callable[..., tuple[bool, str, bool, str, dict[str, Any]]],
        risk: Literal["read_only", "reversible", "sensitive", "destructive"] = "reversible",
    ) -> None:
        self.name = name
        self.description = description
        self.schema = schema
        self.handler = handler
        self.risk = risk


_REGISTRY: dict[str, _RegisteredTool] = {}


def _register(
    name: str,
    description: str,
    schema: type[BaseModel],
    risk: Literal["read_only", "reversible", "sensitive", "destructive"] = "reversible",
):
    def wrap(fn):
        _REGISTRY[name] = _RegisteredTool(name, description, schema, fn, risk)
        return fn
    return wrap


def _safe_ws_path(name: str) -> Path | None:
    ws = active_workspace().resolve()
    raw = name.strip().strip(".")
    if not raw or name.strip() in {".", ".."} or "/" in name or "\\" in name:
        return None
    candidate = (ws / name.strip()).resolve()
    if candidate.parent != ws:
        return None
    return candidate


def _validate_public_url(raw: str) -> str | None:
    parsed = urlparse(raw.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        return None
    return raw.strip()


@_register("set_mode", "Switch ECHO between offline and hybrid mode with persisted verification.", SetModeArgs)
def _tool_set_mode(args: SetModeArgs, **_kw):
    echo_settings.update(mode=args.mode)
    actual = echo_settings.get().get("mode")
    ok = actual == args.mode
    return ok, f"{args.mode.title()} mode enabled." if ok else "Failed to persist mode change.", ok, f"persisted mode={actual}", {"mode": actual}


@_register("set_mic", "Enable or disable the global microphone switch with persisted verification.", SetBoolSettingArgs)
def _tool_set_mic(args: SetBoolSettingArgs, **_kw):
    echo_settings.update(mic_enabled=args.enabled)
    actual = bool(echo_settings.get().get("mic_enabled"))
    ok = actual is args.enabled
    msg = (
        "Microphone is now on."
        if args.enabled
        else "Microphone is now off. Re-enable it in settings or HUD when you want voice input."
    )
    return ok, msg if ok else "Failed to update microphone state.", ok, f"persisted mic_enabled={actual}", {"mic_enabled": actual}


@_register("set_dnd", "Enable or disable Do Not Disturb with persisted verification.", SetBoolSettingArgs)
def _tool_set_dnd(args: SetBoolSettingArgs, **_kw):
    echo_settings.update(dnd=args.enabled)
    actual = bool(echo_settings.get().get("dnd"))
    ok = actual is args.enabled
    msg = "Do Not Disturb enabled. Text chat remains available." if args.enabled else "Do Not Disturb disabled."
    return ok, msg if ok else "Failed to update DND state.", ok, f"persisted dnd={actual}", {"dnd": actual}


@_register("set_speaking", "Enable or disable spoken responses with persisted verification.", SetBoolSettingArgs)
def _tool_set_speaking(args: SetBoolSettingArgs, **_kw):
    echo_settings.update(speaking_enabled=args.enabled)
    actual = bool(echo_settings.get().get("speaking_enabled"))
    ok = actual is args.enabled
    msg = "Spoken responses enabled." if args.enabled else "Spoken responses muted."
    return ok, msg if ok else "Failed to update speaking state.", ok, f"persisted speaking_enabled={actual}", {"speaking_enabled": actual}


@_register("create_folder", "Create a folder inside the scoped ECHO demo workspace and verify existence.", CreateFolderArgs)
def _tool_create_folder(args: CreateFolderArgs, **_kw):
    dest = _safe_ws_path(args.name)
    if dest is None:
        return False, "Choose a simple folder name inside the demo workspace.", False, "path rejected", {}
    dest.mkdir(parents=True, exist_ok=True)
    exists = dest.is_dir()
    return exists, f"Created folder {dest.name} in the demo workspace." if exists else "Folder creation could not be verified.", exists, f"is_dir={exists}", {"path": str(dest)}


@_register("write_file", "Write a new text file inside the scoped demo workspace and verify content SHA-256 (refuses overwrite without approval).", WriteFileArgs)
def _tool_write_file(args: WriteFileArgs, *, approved: bool = False, **_kw):
    dest = _safe_ws_path(args.filename)
    if dest is None:
        return False, "Choose a simple filename inside the demo workspace.", False, "path rejected", {}
    if dest.exists() and not approved:
        return False, f"Overwriting {dest.name} requires explicit owner approval. No changes were made.", True, "approval_required", {}
    ws = active_workspace()
    ws.mkdir(parents=True, exist_ok=True)
    expected = hashlib.sha256(args.content.encode("utf-8")).hexdigest()
    dest.write_text(args.content, encoding="utf-8")
    actual = hashlib.sha256(dest.read_bytes()).hexdigest() if dest.is_file() else ""
    verified = actual == expected
    return verified, f"Saved {dest.name} in the demo workspace." if verified else f"Write verification failed for {dest.name}.", verified, f"sha256_match={verified}", {"path": str(dest), "sha256": actual}


@_register("read_file", "Read a plain-text file inside the scoped demo workspace.", ReadFileArgs, risk="read_only")
def _tool_read_file(args: ReadFileArgs, **_kw):
    from ultron.server.ultron_safety import looks_secret, redact
    target = _safe_ws_path(args.filename)
    if target is None or not target.is_file():
        return False, f"File {args.filename} was not found in the demo workspace.", False, "not_found", {}
    if target.suffix.lower() not in {".txt", ".md", ".json", ".csv", ".log"}:
        return False, "Only plain text files (.txt, .md, .json, .csv, .log) can be read directly.", False, "unsupported_suffix", {}
    content = target.read_text(encoding="utf-8", errors="replace")[:1500].strip()
    if looks_secret(content):
        return False, f"{target.name} may contain sensitive data, so I did not display it.", True, "secret_blocked", {}
    return True, f"Contents of {target.name}: {redact(content)}" if content else f"{target.name} is empty.", True, f"read_bytes={len(content)}", {"filename": target.name}


@_register("rename_file", "Rename a file inside the scoped demo workspace without overwriting.", RenameFileArgs)
def _tool_rename_file(args: RenameFileArgs, **_kw):
    src = _safe_ws_path(args.src)
    dst = _safe_ws_path(args.dst)
    if src is None or dst is None:
        return False, "Rename is restricted to simple filenames inside the demo workspace.", False, "path rejected", {}
    if not src.is_file():
        return False, f"File {args.src} was not found in the demo workspace.", False, "src_missing", {}
    if dst.exists():
        return False, f"{dst.name} already exists. Choose a different name.", False, "dst_exists", {}
    src.rename(dst)
    verified = (not src.exists()) and dst.is_file()
    return verified, f"Renamed {src.name} to {dst.name}." if verified else "Rename verification failed.", verified, f"src_gone={not src.exists()},dst_exists={dst.is_file()}", {"src": src.name, "dst": dst.name}


@_register("move_file", "Move a file into a subfolder inside the scoped demo workspace without overwriting.", MoveFileArgs)
def _tool_move_file(args: MoveFileArgs, **_kw):
    src = _safe_ws_path(args.src)
    folder = _safe_ws_path(args.folder)
    if src is None or folder is None:
        return False, "Move is restricted to the demo workspace.", False, "path rejected", {}
    if not src.is_file():
        return False, f"File {args.src} was not found in the demo workspace.", False, "src_missing", {}
    folder.mkdir(parents=True, exist_ok=True)
    dst = folder / src.name
    if dst.exists():
        return False, f"{dst.name} already exists in {folder.name}.", False, "dst_exists", {}
    src.rename(dst)
    verified = (not src.exists()) and dst.is_file()
    return verified, f"Moved {src.name} to {folder.name}." if verified else "Move verification failed.", verified, f"src_gone={not src.exists()},dst_exists={dst.is_file()}", {"src": src.name, "folder": folder.name}


@_register("find_file", "Find files by name inside the scoped demo workspace or Documents (capped at 5 matches).", FindFileArgs, risk="read_only")
def _tool_find_file(args: FindFileArgs, **_kw):
    from ultron.server.ultron_safety import looks_secret, redact
    needle = args.query.strip().strip('"').casefold()
    if not needle:
        return False, "Tell me which filename to search for.", True, "empty_query", {}
    ws = active_workspace()
    matches: list[str] = []
    for root in (ws, Path.home() / "Documents"):
        if not root.exists():
            continue
        for item in root.rglob("*"):
            if item.is_file() and needle in item.name.casefold() and not looks_secret(item.name):
                matches.append(redact(str(item)))
                if len(matches) >= 5:
                    break
        if len(matches) >= 5:
            break
    if not matches:
        return True, f"No files matching {args.query.strip()} were found in the demo workspace or Documents.", True, "matches=0", {"matches": []}
    return True, "Found: " + "; ".join(matches), True, f"matches={len(matches)}", {"matches": matches}


@_register("arithmetic", "Compute exact integer arithmetic deterministically without calling an LLM.", ArithmeticArgs, risk="read_only")
def _tool_arithmetic(args: ArithmeticArgs, **_kw):
    if args.op == "divided by" and args.right == 0:
        return False, "Division by zero is undefined.", True, "division_by_zero", {}
    val = {
        "plus": lambda: args.left + args.right,
        "minus": lambda: args.left - args.right,
        "times": lambda: args.left * args.right,
        "divided by": lambda: args.left / args.right,
    }[args.op]()
    text = str(val) if isinstance(val, int) else f"{val:.12g}"
    return True, f"{args.left} {args.op} {args.right} is {text}.", True, "deterministic_exact", {"result": text}


@_register("system_status", "Report live system RAM, GPU VRAM, and recommended inference backend.", EmptyArgs, risk="read_only")
def _tool_system_status(_args: EmptyArgs, **_kw):
    from ultron.server import echo_resources
    snap = echo_resources.snapshot()
    gpu_part = (
        f" GPU: {snap['gpu_name']}, {snap['vram_used_mb']}/{snap['vram_total_mb']} MiB VRAM, {snap['gpu_util_percent']}% util."
        if snap["gpu_name"]
        else " GPU: not detected."
    )
    msg = f"RAM: {snap['ram_available_mb']} MiB free of {snap['ram_total_mb']} MiB ({snap['pressure_level']}).{gpu_part} Recommended backend: {snap['recommended_backend']}."
    return True, msg, True, "live_snapshot", snap


@_register("browser_search", "Search Google or YouTube in the configured Playwright browser (Hybrid mode only).", BrowserSearchArgs, risk="read_only")
def _tool_browser_search(args: BrowserSearchArgs, **_kw):
    from ultron.server import echo_actions
    out = echo_actions._browser_job(args.site, args.query, args.browser or None)
    ok = "requires Hybrid mode" not in out and "is not installed" not in out and "could not be verified" not in out and "too low" not in out
    return ok, out, ok, f"browser={args.browser or 'default'},site={args.site}", {"browser": args.browser, "site": args.site, "query": args.query}


@_register("browser_open_url", "Open a validated public HTTP/HTTPS URL in the configured Playwright browser (Hybrid mode only).", BrowserOpenUrlArgs, risk="read_only")
def _tool_browser_open_url(args: BrowserOpenUrlArgs, **_kw):
    safe = _validate_public_url(args.url)
    if safe is None:
        return False, "Please provide a public web address.", True, "url_rejected", {}
    from ultron.server import echo_actions
    out = echo_actions._browser_job("open", safe, args.browser or None)
    ok = "requires Hybrid mode" not in out and "could not be verified" not in out and "too low" not in out
    return ok, out, ok, "public_url_validated", {"url": safe}


@_register("browser_tabs", "List, open, or switch tabs in the controlled Playwright browser.", BrowserTabsArgs, risk="reversible")
def _tool_browser_tabs(args: BrowserTabsArgs, **_kw):
    from ultron.server import echo_actions
    action_map = {"list": "list_tabs", "new": "tab", "switch": "switch_tab"}
    out = echo_actions._browser_job(action_map[args.action], args.target, args.browser or None)
    ok = "requires Hybrid mode" not in out and "could not be verified" not in out and "between 1 and" not in out
    return ok, out, ok, f"tab_action={args.action}", {"action": args.action, "target": args.target}


@_register("browser_nav", "Navigate back/forward, reload, inspect active tab identity, or extract visible page info in the controlled browser.", BrowserNavArgs, risk="read_only")
def _tool_browser_nav(args: BrowserNavArgs, **_kw):
    from ultron.server import echo_actions
    out = echo_actions._browser_job(args.action, "", args.browser or None)
    ok = "requires Hybrid mode" not in out and "could not be verified" not in out and "too low" not in out
    return ok, out, ok, f"nav_action={args.action}", {"action": args.action}


@_register("browser_youtube", "Control YouTube playback or inspect visible search results in the controlled Playwright browser.", BrowserYoutubeArgs, risk="reversible")
def _tool_browser_youtube(args: BrowserYoutubeArgs, **_kw):
    from ultron.server import echo_actions
    out = echo_actions._browser_job(args.action, args.target)
    ok = "could not be verified" not in out and "requires Hybrid mode" not in out and "don't have an active" not in out
    return ok, out, ok, f"youtube_action={args.action}", {"action": args.action, "target": args.target}


@_register("cancel_task", "Cancel the currently running multi-step planner task immediately.", EmptyArgs, risk="reversible")
def _tool_cancel_task(_args: EmptyArgs, **_kw):
    from ultron.server import echo_planner
    had_task = echo_planner.cancel_active()
    msg = "Stopped the current task." if had_task else "No active task was running; cancel signal set."
    return True, msg, True, f"had_task={had_task}", {"cancelled_task": had_task}


@_register("delete_guard", "Destructive deletion request gate — always requires explicit owner approval.", DeleteGuardArgs, risk="destructive")
def _tool_delete_guard(args: DeleteGuardArgs, **_kw):
    return False, f"Deleting '{args.target}' requires explicit owner confirmation. No changes were made.", True, "approval_required", {"target": args.target}


@_register("open_app", "Open or focus an approved desktop application (blocks shell/admin tools).", OpenAppArgs, risk="reversible")
def _tool_open_app(args: OpenAppArgs, *, runner: Callable | None = None, conv: str = "", said: str = "", **_kw):
    import re
    if re.search(r"\b(cmd|powershell|terminal|command prompt|regedit|registry|task manager)\b", args.name, re.I):
        return False, "Shell and system administration windows are disabled.", True, "guardian_blocked_shell", {}
    if runner is not None:
        out = str(runner(conv, "open_app", {"name": args.name}, said))
        ok = "couldn't" not in out.lower() and "disabled" not in out.lower() and "not allowed" not in out.lower()
        return ok, out, ok, "delegated_run_tool", {"name": args.name}
    from ultron.server import pc_control
    out = str(pc_control.run("open_app", {"name": args.name}, said or f"open {args.name}"))
    ok = "couldn't" not in out.lower() and "not found" not in out.lower()
    return ok, out, ok, "pc_control_open_app", {"name": args.name}


@_register("remember", "Store an explicitly requested non-sensitive fact in existing ultron.db memory.", RememberArgs, risk="reversible")
def _tool_remember(args: RememberArgs, *, runner: Callable | None = None, conv: str = "", said: str = "", **_kw):
    from ultron.server.ultron_safety import looks_secret
    if looks_secret(args.fact):
        return False, "I don't store passwords, codes or keys. Keep those in a password manager.", True, "secret_blocked", {}
    if runner is not None:
        out = str(runner(conv, "remember", {"fact": args.fact}, said or f"remember {args.fact}"))
        ok = out.startswith("Remembered:")
        return ok, out, ok, "delegated_run_tool", {"fact_len": len(args.fact)}
    from ultron.server import assistant_tools
    out = str(assistant_tools.run("remember", {"fact": args.fact}, said or f"remember {args.fact}"))
    ok = out.startswith("Remembered:")
    return ok, out, ok, "assistant_tools_remember", {"fact_len": len(args.fact)}


@_register("set_reminder", "Schedule a future reminder in existing ultron.db reminders.", SetReminderArgs, risk="reversible")
def _tool_set_reminder(args: SetReminderArgs, *, runner: Callable | None = None, conv: str = "", said: str = "", **_kw):
    from ultron.server.ultron_safety import looks_secret
    if looks_secret(args.text):
        return False, "I don't store passwords, codes or keys in reminders.", True, "secret_blocked", {}
    payload = {"text": args.text, "in_minutes": args.in_minutes}
    if runner is not None:
        out = str(runner(conv, "set_reminder", payload, said or f"remind me {args.text}"))
        ok = out.startswith("Reminder set")
        return ok, out, ok, "delegated_run_tool", payload
    from ultron.server import assistant_tools
    out = str(assistant_tools.run("set_reminder", payload, said or f"remind me {args.text}"))
    ok = out.startswith("Reminder set")
    return ok, out, ok, "assistant_tools_reminder", payload


@_register("list_reminders", "List pending reminders from existing ultron.db.", EmptyArgs, risk="read_only")
def _tool_list_reminders(_args: EmptyArgs, *, runner: Callable | None = None, conv: str = "", said: str = "", **_kw):
    if runner is not None:
        out = runner(conv, "list_reminders", {}, said or "list reminders")
        return True, str(out), True, "delegated_run_tool", {}
    from ultron.server import assistant_tools
    data = assistant_tools.run("list_reminders", {}, said or "list reminders")
    items = data.get("reminders", []) if isinstance(data, dict) else []
    msg = (
        "Pending reminders: " + " | ".join(f"{r['when']}: {r['text']}" for r in items)
        if items
        else "No pending reminders."
    )
    return True, msg, True, f"count={len(items)}", {"count": len(items)}


@_register("recall", "List user-saved facts from existing ultron.db memory.", EmptyArgs, risk="read_only")
def _tool_recall(_args: EmptyArgs, *, runner: Callable | None = None, conv: str = "", said: str = "", **_kw):
    if runner is not None:
        out = runner(conv, "recall", {}, said or "recall")
        return True, str(out), True, "delegated_run_tool", {}
    from ultron.server import assistant_tools
    data = assistant_tools.run("recall", {}, said or "recall")
    facts = data.get("remembered", []) if isinstance(data, dict) else []
    msg = "Remembered: " + "; ".join(facts) if facts else "I have nothing saved yet."
    return True, msg, True, f"count={len(facts)}", {"count": len(facts)}


@_register("observe_window", "Observe visible controls (and optional single readable document text) in the active window via UI Automation.", ObserveWindowArgs, risk="read_only")
def _tool_observe_window(args: ObserveWindowArgs, *, conv: str = "", **_kw):
    from ultron.server import echo_actions
    try:
        out = echo_actions.observe_window(read_text=args.read_text, conv=conv)
        ok = "cannot find an active desktop window" not in out.lower()
        return ok, out, ok, "uia_observation", {"read_text": args.read_text}
    except Exception as exc:
        return False, f"Active-window observation failed ({type(exc).__name__}).", False, type(exc).__name__, {}


def list_tools() -> list[str]:
    return sorted(_REGISTRY)


def tool_risk(name: str) -> str | None:
    tool = _REGISTRY.get(name)
    return tool.risk if tool else None


def json_schemas() -> list[dict[str, Any]]:
    """Export strict OpenAI/Ollama-compatible JSON schemas for all registered tools."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.schema.model_json_schema(),
            },
        }
        for tool in _REGISTRY.values()
    ]


def execute(
    name: str,
    raw_args: dict[str, Any],
    *,
    approved: bool = False,
    runner: Callable | None = None,
    conv: str = "",
    said: str = "",
    cancel_event: Any = None,
) -> ToolResult:
    """Validate arguments strictly with Pydantic, enforce Guardian gates, execute, and verify post-conditions."""
    from ultron import owner_lock
    from ultron.server.ultron_safety import redact

    t0 = time.perf_counter()
    if cancel_event is not None and cancel_event.is_set():
        return ToolResult(
            tool=name,
            ok=False,
            output="Cancelled before execution.",
            verified=True,
            verification_detail="cancelled",
            error_code="cancelled",
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )
    tool = _REGISTRY.get(name)
    if tool is None:
        return ToolResult(
            tool=name,
            ok=False,
            output=f"Unknown typed tool: {name}.",
            verified=False,
            verification_detail="unregistered_tool",
            error_code="unregistered_tool",
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )
    if not isinstance(raw_args, dict):
        return ToolResult(
            tool=name,
            ok=False,
            output=f"Invalid arguments for {name}.",
            verified=False,
            verification_detail="validation_error:not_dict",
            error_code="validation_error",
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )
    if not owner_lock.allowed(name):
        return ToolResult(
            tool=name,
            ok=False,
            output="Owner lock is on: only you can run this action.",
            verified=True,
            verification_detail="owner_lock_denied",
            error_code="permission_denied",
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )
    try:
        parsed = tool.schema.model_validate(raw_args)
    except ValidationError as exc:
        return ToolResult(
            tool=name,
            ok=False,
            output=f"Invalid arguments for {name}.",
            verified=False,
            verification_detail=f"validation_error:{exc.error_count()}",
            error_code="validation_error",
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )
    if tool.risk in {"sensitive", "destructive"} and not approved:
        return ToolResult(
            tool=name,
            ok=False,
            output=f"Action '{name}' requires explicit owner confirmation. No changes were made.",
            verified=True,
            verification_detail="approval_required",
            error_code="approval_required",
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )
    ok, output, verified, detail, data = tool.handler(
        parsed,
        approved=approved,
        runner=runner,
        conv=conv,
        said=said,
    )
    err_code = ""
    if not ok:
        if detail in {"approval_required", "secret_blocked", "guardian_blocked_shell", "owner_lock_denied"}:
            err_code = detail
        elif detail in {"not_found", "src_missing", "dst_exists", "unsupported_suffix", "url_rejected", "path rejected"}:
            err_code = detail
        else:
            err_code = "execution_failed"
    return ToolResult(
        tool=name,
        ok=ok,
        output=redact(output),
        verified=verified,
        verification_detail=detail,
        error_code=err_code,
        llm_calls=0,
        duration_ms=int((time.perf_counter() - t0) * 1000),
        data=data,
    )
