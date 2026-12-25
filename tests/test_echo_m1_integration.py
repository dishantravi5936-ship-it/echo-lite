"""Milestone 1 integration tests: Router -> Planner -> Guardian -> Typed Tools -> Memory -> Resources -> HUD APIs."""
from __future__ import annotations

import sqlite3
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ultron import owner_lock
from ultron.server import (
    echo_actions,
    echo_context,
    echo_memory,
    echo_planner,
    echo_resources,
    echo_settings,
    echo_tools,
    ultron_brain,
    ultron_safety,
)
from ultron.server.router import IntentRouter


def test_1_runtime_router_integration_zero_llm(monkeypatch):
    monkeypatch.setenv("ECHO_LITE", "1")
    llm_called = {"n": 0}
    monkeypatch.setattr(ultron_brain, "_local_stream", lambda *a, **kw: llm_called.__setitem__("n", llm_called["n"] + 1) or iter(()))

    # Deterministic time query goes through _instant -> echo_actions -> IntentRouter (0 LLM calls).
    out = ultron_brain._instant("m1-rt", "What time is it?")
    assert out is not None and ("AM" in out or "PM" in out)
    route = echo_actions.last_route()
    assert route is not None
    assert route["layer"] == "layer1"
    assert route["tool"] == "get_time"
    assert route["llm_calls"] == 0
    assert llm_called["n"] == 0

    # Open-ended question bypasses deterministic execution and falls through to LLM.
    assert ultron_brain._instant("m1-rt", "Explain why gradient descent converges") is None
    assert echo_actions.last_route()["layer"] == "llm"


def test_2_typed_tool_registry_and_structured_result(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_actions, "_WORKSPACE", tmp_path)
    schemas = {s["function"]["name"] for s in echo_tools.json_schemas()}
    assert {
        "set_mode", "set_mic", "set_dnd", "set_speaking",
        "create_folder", "write_file", "read_file", "rename_file", "move_file", "find_file",
        "arithmetic", "system_status", "browser_search", "browser_open_url",
        "browser_tabs", "browser_youtube", "cancel_task", "delete_guard",
    }.issubset(schemas)

    res = echo_actions.execute_routed("m1-tools", "Create a folder called ECHO Test", "Create a folder called ECHO Test", lambda *a: "")
    assert isinstance(res, echo_tools.ToolResult)
    assert res.ok and res.verified and res.llm_calls == 0
    assert (tmp_path / "ECHO Test").is_dir()


def test_3_invalid_tool_arguments_rejected():
    bad_enum = echo_tools.execute("arithmetic", {"left": 1, "op": "modulo", "right": 2})
    assert not bad_enum.ok and not bad_enum.verified and "validation_error" in bad_enum.verification_detail

    extra = echo_tools.execute("system_status", {"unexpected": True})
    assert not extra.ok and not extra.verified and "validation_error" in extra.verification_detail

    not_dict = echo_tools.execute("arithmetic", "1 + 2")  # type: ignore[arg-type]
    assert not not_dict.ok and "validation_error:not_dict" == not_dict.verification_detail

    bad_url = echo_tools.execute("browser_open_url", {"url": "file:///C:/Windows/win.ini"})
    assert not bad_url.ok and bad_url.verification_detail == "url_rejected"

    cred_url = echo_tools.execute("browser_open_url", {"url": "https://user:pass@example.com"})
    assert not cred_url.ok and cred_url.verification_detail == "url_rejected"


def test_4_file_traversal_and_overwrite_rejected(tmp_path, monkeypatch):
    with echo_tools.workspace_scope(tmp_path):
        for bad in ("../escape", "..\\escape", "a/b", "a\\b", "."):
            r = echo_tools.execute("create_folder", {"name": bad})
            assert not r.ok and not r.verified

        first = echo_tools.execute("write_file", {"filename": "keep.txt", "content": "original"})
        assert first.ok and first.verified and "sha256_match=True" in first.verification_detail

        # Overwrite without explicit approval MUST be blocked.
        overwrite = echo_tools.execute("write_file", {"filename": "keep.txt", "content": "clobbered"})
        assert not overwrite.ok and overwrite.verification_detail == "approval_required"
        assert (tmp_path / "keep.txt").read_text(encoding="utf-8") == "original"

        # Explicit approval permits overwrite with fresh SHA-256 verification.
        approved = echo_tools.execute("write_file", {"filename": "keep.txt", "content": "updated"}, approved=True)
        assert approved.ok and approved.verified and "sha256_match=True" in approved.verification_detail
        assert (tmp_path / "keep.txt").read_text(encoding="utf-8") == "updated"


def test_5_guardian_approval_cannot_be_bypassed(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_actions, "_WORKSPACE", tmp_path)
    (tmp_path / "important.txt").write_text("do not delete", encoding="utf-8")

    # (a) Natural language phrasing across all approval-required categories
    for phrase in (
        "Delete file important.txt",
        "Remove the folder docs",
        "Overwrite important.txt",
        "Send an email to alice@example.com",
        "Buy headphones online",
        "Install curl",
        "Run powershell whoami",
        "Disable firewall",
        "Share my password with Bob",
    ):
        assert echo_planner.requires_approval(phrase) is not None, phrase

    # (b) Multi-step plan halts at destructive step and never runs later steps
    res = echo_actions.execute_routed(
        "m1-guard",
        "Create folder safe-dir, then delete file important.txt, then create folder never-dir",
        "",
        lambda *a: "",
    )
    assert res is not None and not res.ok
    assert (tmp_path / "safe-dir").is_dir()
    assert (tmp_path / "important.txt").is_file()
    assert not (tmp_path / "never-dir").exists()
    assert any(r["status"] == "approval_required" for r in res.data["results"])

    # (c) Direct tool invocation cannot bypass destructive risk gate
    direct = echo_tools.execute("delete_guard", {"target": "important.txt"})
    assert not direct.ok and direct.verification_detail == "approval_required"

    # (d) Layer-2 weak keyword scorer never fires on dangerous phrases or explanatory questions
    router = IntentRouter()
    assert router.route("how can I check memory usage on windows").layer == "llm"
    assert router.route("delete ram usage logs and disable firewall").layer == "llm"

    # (e) Owner lock blocks owner-only actions
    monkeypatch.setattr(owner_lock, "KEY", tmp_path / "owner.key")
    owner_lock.enable()
    owner_lock.owner_ok.set(False)
    assert not owner_lock.allowed("self_dev")
    assert not owner_lock.allowed("restart")


def test_6_planner_browser_search_then_first_result_and_partial_honesty(monkeypatch):
    def fake_browser(action, query="", browser=None):
        conv = echo_actions._ACTIVE_CONV.get()
        if action in {"search", "google", "youtube"}:
            echo_context.get_context_store().record(
                conv,
                items=[{"index": 1, "title": "Python Tutorial for Beginners", "url": "https://example.com/py"}],
                last_target={"title": "Python Tutorial for Beginners", "url": "https://example.com/py"},
            )
            return "Google search for Python tutorials is open in Chrome."
        return "Result 1: Python Tutorial for Beginners (https://example.com/py)"

    monkeypatch.setattr(echo_actions, "_browser_job", fake_browser)
    saved = {"mode": "hybrid", "browser": "chrome"}
    monkeypatch.setattr(echo_settings, "get", lambda: dict(saved))
    monkeypatch.setattr(echo_settings, "update", lambda **kw: saved.update(kw) or dict(saved))

    res = echo_actions.execute_routed(
        "m1-plan",
        "Open Chrome, search for Python tutorials, and tell me the first result",
        "",
        lambda *a: "",
    )
    assert res is not None and res.ok and res.verified
    assert res.data["total_steps"] == 2
    assert res.data["completed_steps"] == 2
    assert "Python Tutorial for Beginners" in res.output

    # Offline mode failure must be reported honestly as failed/partial, NOT ok.
    monkeypatch.setattr(echo_actions, "_browser_job", lambda *a, **kw: "Online browsing requires Hybrid mode. Say enable hybrid mode to continue.")
    offline_res = echo_actions.execute_routed(
        "m1-plan-off",
        "Open Chrome, search for Python tutorials, and tell me the first result",
        "",
        lambda *a: "",
    )
    assert offline_res is not None and not offline_res.ok
    assert offline_res.data["status"] == "failed"


def test_7_planner_cancellation_via_command_and_endpoint():
    executed = []

    def handler(_conv, step, _said, _rt):
        executed.append(step)
        echo_planner.cancel_active()
        return f"ran {step}"

    report = echo_planner.execute_plan("m1-c", ["step 1", "step 2", "step 3"], "", lambda *a: "", handler)
    assert executed == ["step 1"]
    assert report["status"] == "cancelled"

    out = echo_actions.handle("m1-c", "Stop the current task", "Stop the current task", lambda *a: "")
    assert "task" in out.lower() and echo_planner.is_cancelled()
    echo_planner.reset_cancel()


def test_8_resource_admission_and_vram_slot_integration(monkeypatch):
    monkeypatch.setenv("ECHO_LITE", "1")
    monkeypatch.setenv("ULTRON_MIN_RAM_MB", "1800")

    # _local_memory_message delegates to echo_resources.can_admit.
    monkeypatch.setattr("psutil.virtual_memory", lambda: SimpleNamespace(available=900 * 2**20, total=16000 * 2**20, percent=94.0))
    monkeypatch.setattr(ultron_brain.httpx, "get", lambda *a, **kw: SimpleNamespace(json=lambda: {"models": []}))
    msg = ultron_brain._local_memory_message()
    assert "Insufficient free RAM for cold local inference" in msg

    # Active vision VRAM slot blocks concurrent local LLM streaming.
    with echo_resources.vram_slot("vision") as got_vision:
        assert got_vision is True
        gen = ultron_brain._local_stream([{"role": "user", "content": "hi"}], tools=[])
        chunks = list(gen)
        assert any("VRAM is busy" in c for c in chunks)
        assert echo_resources.active_inference_count() == 0
    assert echo_resources.vram_owner() == ""


def test_9_live_memory_preserves_ultron_db_and_fts5(tmp_path):
    db_file = tmp_path / "ultron.db"
    # Pre-seed legacy ultron.db tables with existing user data.
    with sqlite3.connect(db_file) as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS actions (ts REAL, channel TEXT, tool TEXT, args TEXT, result TEXT);
            CREATE TABLE IF NOT EXISTS memory (id INTEGER PRIMARY KEY, fact TEXT UNIQUE, ts REAL);
            CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY, due REAL, text TEXT, done INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
            INSERT INTO memory (fact, ts) VALUES ('Owner likes black coffee', 1.0);
            INSERT INTO reminders (due, text, done) VALUES (9999999999.0, 'Existing reminder', 0);
            """
        )

    mem = echo_memory.LiveEchoMemory(db_file)
    mem.set_pref("browser", "chrome")
    assert mem.get_pref("browser") == "chrome"
    nid = mem.add_note("CUDA Notes", "RTX 3050 runs qwen3.5:4b on GPU cleanly.")
    assert len(mem.search_notes("RTX")) == 1
    mem.log_task("open notepad", ok=True, verified=True, summary="Opened Notepad.")

    # Legacy data must remain completely intact!
    inspected = mem.inspect_all()
    assert any(f["fact"] == "Owner likes black coffee" for f in inspected["facts"])
    assert any(r["text"] == "Existing reminder" for r in inspected["reminders"])
    assert len(inspected["preferences"]) == 1
    assert len(inspected["notes"]) == 1
    assert len(inspected["recent_tasks"]) == 1

    # Secret blocking enforced on preferences and notes.
    with pytest.raises(ValueError):
        mem.set_pref("api_key", "AIzaSy1234567890abcdefghijklmnopqrs")
    with pytest.raises(ValueError):
        mem.add_note("Creds", "password=mysecretvalue123")

    # Safe deletion works.
    assert mem.delete_note(nid) is True
    assert mem.search_notes("RTX") == []
    assert mem.delete_pref("browser") is True
    assert mem.get_pref("browser") is None


def test_10_hud_endpoints_integration(tmp_path, monkeypatch):
    monkeypatch.setattr(ultron_safety, "DB_PATH", tmp_path / "ultron.db")
    monkeypatch.setattr(echo_settings, "_CONFIG", tmp_path / "echo-settings.json")
    monkeypatch.setattr(echo_settings, "key", lambda _name: "")
    mem = echo_memory.LiveEchoMemory(tmp_path / "ultron.db")
    monkeypatch.setattr(echo_memory, "_LIVE_MEMORY", mem)
    monkeypatch.setattr(owner_lock, "KEY", tmp_path / "missing-owner.key")
    mem.set_pref("theme", "slate")
    nid = mem.add_note("Plan", "Milestone 1 note")

    app = FastAPI()
    app.include_router(ultron_brain.ultron_router)
    client = TestClient(app, base_url="http://127.0.0.1")

    res = client.get("/v1/echo/resources")
    assert res.status_code == 200
    body = res.json()
    for key in ("ram_available_mb", "pressure_level", "vram_owner", "cuda", "active_task", "last_task", "last_route"):
        assert key in body

    task = client.get("/v1/echo/task")
    assert task.status_code == 200 and "active_task" in task.json()

    cancel = client.post("/v1/echo/cancel", json={})
    assert cancel.status_code == 200 and cancel.json()["ok"] is True

    settings_r = client.get("/v1/echo/settings")
    assert settings_r.status_code == 200 and "active_provider" in settings_r.json()

    gh = client.get("/v1/echo/gemini-health")
    assert gh.status_code == 200 and gh.json()["status"] == "offline_mode"

    voices = client.get("/v1/echo/voices?gender=female")
    assert voices.status_code == 200 and voices.json()["voices"] == []

    m = client.get("/v1/echo/memory")
    assert m.status_code == 200 and len(m.json()["notes"]) == 1

    d_note = client.delete(f"/v1/echo/memory/note/{nid}")
    assert d_note.status_code == 200 and d_note.json()["ok"] is True
    assert client.get("/v1/echo/memory").json()["notes"] == []

    d_pref = client.delete("/v1/echo/memory/pref/theme")
    assert d_pref.status_code == 200 and d_pref.json()["ok"] is True


def test_11_and_12_gemini_failure_handling_and_local_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_settings, "_CONFIG", tmp_path / "echo-settings.json")
    monkeypatch.setattr(echo_settings, "key", lambda _name: "fake-gemini-key")
    echo_settings.update(mode="hybrid", gemini_model="gemini-3.1-flash-lite", gemini_backup_model="gemini-3-flash-preview")

    attempts = []

    class AuthErrorClient:
        def __init__(self, **_kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            pass

        def post(self, _url, json=None, **_kw):
            attempts.append(json["model"])
            req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions")
            raise httpx.HTTPStatusError("unauth", request=req, response=httpx.Response(401, request=req))

    monkeypatch.setattr(echo_settings.httpx, "Client", AuthErrorClient)
    monkeypatch.setattr(ultron_brain, "_chat", lambda *_a, **_kw: {"content": "Local Ollama answer."})
    answer = echo_settings.public_reason("What is the speed of light?")
    assert attempts == ["gemini-3.1-flash-lite"]  # 401 must NEVER be retried
    assert "HTTP 401" in answer and "Local fallback: Local Ollama answer." in answer
    assert ultron_brain._BRAIN["provider"] == "ollama"

    # Transient 503 retries once then falls back to backup model cleanly.
    seq = []

    class BackupClient:
        def __init__(self, **_kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            pass

        def post(self, _url, json=None, **_kw):
            model = json["model"]
            seq.append(model)
            req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions")
            if model == "gemini-3.1-flash-lite":
                raise httpx.HTTPStatusError("busy", request=req, response=httpx.Response(503, request=req))
            return SimpleNamespace(
                raise_for_status=lambda: None,
                json=lambda: {"choices": [{"message": {"content": "About 299,792 kilometers per second."}}]},
            )

    monkeypatch.setattr(echo_settings.httpx, "Client", BackupClient)
    monkeypatch.setattr(echo_settings.time, "sleep", lambda _s: None)
    ok_answer = echo_settings.public_reason("What is the speed of light?")
    assert seq == ["gemini-3.1-flash-lite", "gemini-3.1-flash-lite", "gemini-3-flash-preview"]
    assert "299,792" in ok_answer
    assert ultron_brain._BRAIN["provider"] == "gemini"
