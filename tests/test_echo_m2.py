"""Milestone 2 tests: SpeechSessionManager, streaming TTS, mic policy, migrated tools, Gemini config, browser_nav."""
from __future__ import annotations

import statistics
import threading
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ultron.server import browser_control, echo_actions, echo_settings, echo_tools, ultron_brain
from ultron.speech import elevenlabs_tts
from ultron.speech.session import SpeechSessionManager, split_sentences


def test_split_sentences_preserves_order_and_splits_long():
    parts = split_sentences("First sentence. Second sentence! Third one?")
    assert parts == ["First sentence.", "Second sentence!", "Third one?"]

    long_text = ", ".join(f"clause number {i} with several words" for i in range(15)) + "."
    chunks = split_sentences(long_text, max_chunk_chars=120)
    assert len(chunks) >= 3
    assert all(len(c) <= 120 for c in chunks)


def test_speech_session_replacement_abort_and_cancel_latency():
    mgr = SpeechSessionManager()
    latencies = []
    for i in range(20):
        s1 = mgr.start("elevenlabs-stream", f"utterance {i}")
        closed = {"flag": False}
        s1.add_abort_hook(lambda f=closed: f.__setitem__("flag", True))
        assert mgr.is_current(s1.session_id)
        cancelled, ms = mgr.cancel()
        assert cancelled is True and closed["flag"] is True and not mgr.is_current(s1.session_id)
        latencies.append(ms)

    ordered = sorted(latencies)
    p50 = statistics.median(ordered)
    p95 = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]
    assert p50 < 300.0 and p95 < 300.0

    # New utterance cleanly invalidates prior session (no stale audio overlap).
    a = mgr.start("sapi", "first")
    aborted = {"a": False}
    a.add_abort_hook(lambda: aborted.__setitem__("a", True))
    b = mgr.start("elevenlabs-stream", "second")
    assert a.cancelled and aborted["a"] and not mgr.is_current(a.session_id)
    assert mgr.is_current(b.session_id)
    mgr.finish(b.session_id)
    assert not mgr.status()["active"]


def test_elevenlabs_synthesize_stream_chunks_and_cancels(monkeypatch):
    chunks_in = [b"\x01\x00" * 100, b"\x02\x00" * 100, b"\x03\x00" * 100]
    cancel = threading.Event()
    closed = {"called": False}

    class FakeResp:
        status_code = 200

        def raise_for_status(self):
            pass

        def close(self):
            closed["called"] = True

        def iter_bytes(self, chunk_size=4096):
            for c in chunks_in:
                yield c

    class FakeStreamCtx:
        def __enter__(self):
            return FakeResp()

        def __exit__(self, *_a):
            pass

    monkeypatch.setattr(elevenlabs_tts.httpx, "stream", lambda *a, **kw: FakeStreamCtx())
    backend = elevenlabs_tts.ElevenLabsTTSBackend(api_key="fake-key", model="eleven_flash_v2_5", voice_id="XrExE9yKIg1WjnnlVkGX")

    # Full stream
    got = list(backend.synthesize_stream("hello world"))
    assert len(got) == 3

    # Cancelled mid-stream stops immediately
    got_cancel = []
    for chunk in backend.synthesize_stream("hello world", cancel_event=cancel):
        got_cancel.append(chunk)
        cancel.set()
    assert len(got_cancel) == 1


def test_speak_stream_endpoint_muted_stream_and_sapi_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("ECHO_LITE", "1")
    monkeypatch.setattr(echo_settings, "_CONFIG", tmp_path / "echo-settings.json")
    echo_settings.update(mode="hybrid", online_voice=True, dnd=True, speaking_enabled=True)

    app = FastAPI()
    app.include_router(ultron_brain.ultron_router)
    client = TestClient(app, base_url="http://127.0.0.1")

    # DND returns HTTP 204 muted
    r_dnd = client.post("/v1/ultron/speak/stream", json={"text": "Hello"})
    assert r_dnd.status_code == 204 and r_dnd.headers["X-ECHO-Speech-Provider"] == "muted"

    # Speaking OFF returns HTTP 204 muted
    echo_settings.update(dnd=False, speaking_enabled=False)
    r_mute = client.post("/v1/ultron/speak/stream", json={"text": "Hello"})
    assert r_mute.status_code == 204 and r_mute.headers["X-ECHO-Speech-Provider"] == "muted"

    # ElevenLabs approved stream returns chunked PCM headers
    echo_settings.update(dnd=False, speaking_enabled=True)
    monkeypatch.setattr(echo_settings, "online_speech_stream", lambda *a, **kw: iter([b"\x01\x00" * 64, b"\x02\x00" * 64]))
    r_stream = client.post("/v1/ultron/speak/stream", json={"text": "Public answer."})
    assert r_stream.status_code == 200
    assert r_stream.headers["X-ECHO-Speech-Provider"] == "elevenlabs-stream"
    assert r_stream.headers["X-ECHO-Audio-Format"] == "pcm_s16le_24000_mono"
    assert len(r_stream.content) == 256

    # Fallback to SAPI WAV when cloud stream returns None
    monkeypatch.setattr(echo_settings, "online_speech_stream", lambda *a, **kw: None)
    from ultron import ultron_voice
    monkeypatch.setattr(ultron_voice, "sapi_wav", lambda _t: b"RIFF" + b"\x00" * 60)
    r_sapi = client.post("/v1/ultron/speak/stream", json={"text": "Offline answer."})
    assert r_sapi.status_code == 200 and r_sapi.headers["X-ECHO-Speech-Provider"] == "sapi"

    # Stop endpoint reports cancellation cleanly
    r_stop = client.post("/v1/echo/stop", json={})
    assert r_stop.status_code == 200 and "cancel_ms" in r_stop.json() and r_stop.json()["cancel_ms"] < 300.0


def test_migrated_tools_registry_and_guardian_gates(monkeypatch):
    tools = set(echo_tools.list_tools())
    assert {"open_app", "remember", "set_reminder", "list_reminders", "recall", "observe_window", "browser_nav"}.issubset(tools)
    assert len(tools) >= 25

    # Shell/admin blocked even on direct typed invocation.
    for shell_name in ("powershell", "cmd.exe", "regedit", "task manager"):
        res = echo_tools.execute("open_app", {"name": shell_name})
        assert not res.ok and res.verification_detail == "guardian_blocked_shell"

    # Unexpected fields rejected.
    bad = echo_tools.execute("open_app", {"name": "Notepad", "extra": 1})
    assert not bad.ok and "validation_error" in bad.verification_detail

    # Secret blocked on remember and set_reminder.
    r_sec = echo_tools.execute("remember", {"fact": "my password: hunter2value"})
    assert not r_sec.ok and r_sec.verification_detail == "secret_blocked"
    rem_sec = echo_tools.execute("set_reminder", {"text": "API key: AIzaSy1234567890abcdefghijklmnopqrs", "in_minutes": 10})
    assert not rem_sec.ok and rem_sec.verification_detail == "secret_blocked"

    # Reminder bounds enforced.
    assert not echo_tools.execute("set_reminder", {"text": "stretch", "in_minutes": 0}).ok

    # browser_nav rejects unknown actions.
    assert not echo_tools.execute("browser_nav", {"action": "eval_js"}).ok


def test_single_authoritative_gemini_default(monkeypatch):
    assert ultron_brain.PROVIDERS["gemini"][2] == echo_settings.DEFAULT_GEMINI_MODEL
    assert echo_settings.DEFAULT_GEMINI_MODEL == "gemini-3.1-flash-lite"
    assert "gemini-3.8-flash" not in str(ultron_brain.PROVIDERS)

    monkeypatch.setenv("ULTRON_PROVIDER", "gemini")
    monkeypatch.delenv("ULTRON_API_BASE", raising=False)
    monkeypatch.delenv("ULTRON_BRAIN_MODEL", raising=False)
    url, _headers, model = ultron_brain._endpoint(ultron_brain.CLOUD_MODEL)
    assert "generativelanguage.googleapis.com" in url
    assert model == echo_settings.DEFAULT_GEMINI_MODEL
    assert echo_settings.status()["gemini_default_model"] == echo_settings.DEFAULT_GEMINI_MODEL


def test_microphone_off_policy_persists_and_releases_loop(tmp_path, monkeypatch):
    from ultron import ultron_desktop
    monkeypatch.setattr(echo_settings, "_CONFIG", tmp_path / "echo-settings.json")
    echo_settings.update(mic_enabled=False, wake_word_enabled=False, dnd=True, speaking_enabled=False)

    reloaded = echo_settings.get()
    assert reloaded["mic_enabled"] is False
    assert reloaded["wake_word_enabled"] is False
    assert reloaded["dnd"] is True
    assert reloaded["speaking_enabled"] is False

    monkeypatch.setattr(ultron_desktop, "ECHO_LITE", True)
    fake_app = SimpleNamespace(s={"listening": True}, hud_listening=False, mouth=None, set_state=lambda _s: None)
    ears = ultron_desktop.Ears(fake_app)
    assert ears._echo_policy() == (False, False, True)
    assert ears._echo_mic_enabled() is False

    # When mic_enabled=False, _loop returns immediately without reading from InputStream.
    class FailIfReadStream:
        def read(self, _n):
            raise AssertionError("InputStream.read() must not be called when mic_enabled=False")

    ears._loop(FailIfReadStream(), None, None)

    # Re-enabling restores policy.
    echo_settings.update(mic_enabled=True, wake_word_enabled=True, dnd=False, speaking_enabled=True)
    ears._policy_cache = (0.0, (False, False, True))
    assert ears._echo_policy() == (True, True, False)


def test_browser_identity_distinguishes_browser_profile_tab():
    w = browser_control._Worker.__new__(browser_control._Worker)
    p1 = SimpleNamespace(url="https://example.com/", title=lambda: "Example", is_closed=lambda: False)
    p2 = SimpleNamespace(url="https://www.youtube.com/", title=lambda: "YouTube", is_closed=lambda: False)
    w._ctx = SimpleNamespace(pages=[p1, p2])
    w._active = p2
    w._selected_browser = "edge"
    ident = w.identity()
    assert ident["browser"] == "edge"
    assert "echo-edge-profile" in ident["profile"]
    assert ident["tab_index"] == 2 and ident["tab_count"] == 2
    assert ident["url"] == "https://www.youtube.com/"


def test_kokoro_synthesize_stream_chunks_and_cancels():
    import numpy as np
    from ultron.speech.kokoro_tts import KokoroTTSBackend

    backend = KokoroTTSBackend(device="cpu")
    segments = [
        ("gs1", "ps1", np.full(240, 0.25, dtype=np.float32)),
        ("gs2", "ps2", np.full(240, -0.25, dtype=np.float32)),
        ("gs3", "ps3", np.full(240, 0.5, dtype=np.float32)),
    ]
    backend._pipelines["a"] = lambda _text, voice, speed: iter(segments)

    chunks = list(backend.synthesize_stream("One. Two. Three.", voice_id="af_heart"))
    assert len(chunks) == 3
    assert all(len(c) == 480 for c in chunks)  # 240 int16 samples * 2 bytes

    cancel = threading.Event()
    got = []
    for c in backend.synthesize_stream("One. Two. Three.", voice_id="af_heart", cancel_event=cancel):
        got.append(c)
        cancel.set()
    assert len(got) == 1


def test_tool_result_error_code_and_cancel_event():
    cancel = threading.Event()
    cancel.set()
    r_cancel = echo_tools.execute("arithmetic", {"left": 1, "op": "plus", "right": 2}, cancel_event=cancel)
    assert not r_cancel.ok and r_cancel.error_code == "cancelled"

    r_unreg = echo_tools.execute("nonexistent_tool", {})
    assert not r_unreg.ok and r_unreg.error_code == "unregistered_tool"

    r_val = echo_tools.execute("arithmetic", {"left": 1, "op": "pow", "right": 2})
    assert not r_val.ok and r_val.error_code == "validation_error"

    r_shell = echo_tools.execute("open_app", {"name": "powershell"})
    assert not r_shell.ok and r_shell.error_code == "guardian_blocked_shell"

    r_del = echo_tools.execute("delete_guard", {"target": "x.txt"})
    assert not r_del.ok and r_del.error_code == "approval_required"
