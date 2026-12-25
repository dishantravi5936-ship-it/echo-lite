"""Pydantic-validated typed tool registry with post-condition verification for ECHO."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any, Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ultron.core.paths import get_config_dir
from ultron.server import echo_settings

_WORKSPACE = get_config_dir() / "demo-workspace"


class ToolResult(BaseModel):
    """Structured outcome returned by every typed ECHO tool."""
    model_config = ConfigDict(extra="forbid")

    tool: str
    ok: bool
    output: str
    verified: bool
    verification_detail: str = ""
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


class ArithmeticArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    left: int
    op: Literal["plus", "minus", "times", "divided by"]
    right: int


class EmptyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BrowserSearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    browser: Literal["chrome", "edge"]
    site: Literal["google", "youtube"]
    query: str = Field(min_length=1, max_length=200)


class _RegisteredTool:
    def __init__(
        self,
        name: str,
        description: str,
        schema: type[BaseModel],
        handler: Callable[[BaseModel], tuple[bool, str, bool, str, dict[str, Any]]],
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
    candidate = (_WORKSPACE / name.strip()).resolve()
    if candidate.parent != _WORKSPACE.resolve() or name.strip() in {".", ".."}:
        return None
    return candidate


@_register("set_mode", "Switch ECHO between offline and hybrid mode with persisted verification.", SetModeArgs)
def _tool_set_mode(args: SetModeArgs):
    echo_settings.update(mode=args.mode)
    actual = echo_settings.get().get("mode")
    ok = actual == args.mode
    return ok, f"{args.mode.title()} mode enabled." if ok else "Failed to persist mode change.", ok, f"persisted mode={actual}", {"mode": actual}


@_register("set_mic", "Enable or disable the global microphone switch with persisted verification.", SetBoolSettingArgs)
def _tool_set_mic(args: SetBoolSettingArgs):
    echo_settings.update(mic_enabled=args.enabled)
    actual = bool(echo_settings.get().get("mic_enabled"))
    ok = actual is args.enabled
    label = "on" if args.enabled else "off"
    return ok, f"Microphone is now {label}." if ok else "Failed to update microphone state.", ok, f"persisted mic_enabled={actual}", {"mic_enabled": actual}


@_register("set_dnd", "Enable or disable Do Not Disturb with persisted verification.", SetBoolSettingArgs)
def _tool_set_dnd(args: SetBoolSettingArgs):
    echo_settings.update(dnd=args.enabled)
    actual = bool(echo_settings.get().get("dnd"))
    ok = actual is args.enabled
    label = "enabled" if args.enabled else "disabled"
    return ok, f"Do Not Disturb {label}." if ok else "Failed to update DND state.", ok, f"persisted dnd={actual}", {"dnd": actual}


@_register("set_speaking", "Enable or disable spoken responses with persisted verification.", SetBoolSettingArgs)
def _tool_set_speaking(args: SetBoolSettingArgs):
    echo_settings.update(speaking_enabled=args.enabled)
    actual = bool(echo_settings.get().get("speaking_enabled"))
    ok = actual is args.enabled
    label = "enabled" if args.enabled else "muted"
    return ok, f"Spoken responses {label}." if ok else "Failed to update speaking state.", ok, f"persisted speaking_enabled={actual}", {"speaking_enabled": actual}


@_register("create_folder", "Create a folder inside the scoped ECHO demo workspace and verify existence.", CreateFolderArgs)
def _tool_create_folder(args: CreateFolderArgs):
    dest = _safe_ws_path(args.name)
    if dest is None:
        return False, "Choose a simple folder name inside the demo workspace.", False, "path rejected", {}
    dest.mkdir(parents=True, exist_ok=True)
    exists = dest.is_dir()
    return exists, f"Created folder {dest.name} in the demo workspace." if exists else "Folder creation could not be verified.", exists, f"is_dir={exists}", {"path": str(dest)}


@_register("write_file", "Write a text file inside the scoped demo workspace and verify content SHA-256.", WriteFileArgs)
def _tool_write_file(args: WriteFileArgs):
    dest = _safe_ws_path(args.filename)
    if dest is None:
        return False, "Choose a simple filename inside the demo workspace.", False, "path rejected", {}
    _WORKSPACE.mkdir(parents=True, exist_ok=True)
    expected = hashlib.sha256(args.content.encode("utf-8")).hexdigest()
    dest.write_text(args.content, encoding="utf-8")
    actual = hashlib.sha256(dest.read_bytes()).hexdigest() if dest.is_file() else ""
    verified = actual == expected
    return verified, f"Saved {dest.name} in the demo workspace." if verified else f"Write verification failed for {dest.name}.", verified, f"sha256_match={verified}", {"path": str(dest), "sha256": actual}


@_register("read_file", "Read a plain-text file inside the scoped demo workspace.", ReadFileArgs, risk="read_only")
def _tool_read_file(args: ReadFileArgs):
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
def _tool_rename_file(args: RenameFileArgs):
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


@_register("arithmetic", "Compute exact integer arithmetic deterministically without calling an LLM.", ArithmeticArgs, risk="read_only")
def _tool_arithmetic(args: ArithmeticArgs):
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
def _tool_system_status(_args: EmptyArgs):
    from ultron.server import echo_resources
    snap = echo_resources.snapshot()
    gpu_part = (
        f" GPU: {snap['gpu_name']}, {snap['vram_used_mb']}/{snap['vram_total_mb']} MiB VRAM, {snap['gpu_util_percent']}% util."
        if snap["gpu_name"]
        else " GPU: not detected."
    )
    msg = f"RAM: {snap['ram_available_mb']} MiB free of {snap['ram_total_mb']} MiB ({snap['pressure_level']}).{gpu_part} Recommended backend: {snap['recommended_backend']}."
    return True, msg, True, "live_snapshot", snap


def list_tools() -> list[str]:
    return sorted(_REGISTRY)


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


def execute(name: str, raw_args: dict[str, Any]) -> ToolResult:
    """Validate arguments strictly with Pydantic, execute, and verify post-conditions."""
    t0 = time.perf_counter()
    tool = _REGISTRY.get(name)
    if tool is None:
        return ToolResult(
            tool=name,
            ok=False,
            output=f"Unknown typed tool: {name}.",
            verified=False,
            verification_detail="unregistered_tool",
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
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )
    ok, output, verified, detail, data = tool.handler(parsed)
    return ToolResult(
        tool=name,
        ok=ok,
        output=output,
        verified=verified,
        verification_detail=detail,
        llm_calls=0,
        duration_ms=int((time.perf_counter() - t0) * 1000),
        data=data,
    )
