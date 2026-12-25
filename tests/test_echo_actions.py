"""Regression tests for deterministic ECHO command routing."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from ultron.server import browser_control, echo_actions, echo_settings


def test_play_youtube_video_phrases_normalize_to_positional_target(monkeypatch):
    calls = []
    monkeypatch.setattr(echo_actions, "_browser_job", lambda action, query="", browser=None: calls.append((action, query, browser)) or "ok")
    monkeypatch.setattr(browser_control, "_worker", SimpleNamespace(_ctx=object()))

    assert echo_actions.handle("c1", "Play the first YouTube video", "Play the first YouTube video", lambda *a: "") == "ok"
    assert echo_actions.handle("c1", "Play the second YouTube video", "Play the second YouTube video", lambda *a: "") == "ok"
    assert echo_actions.handle("c1", "Play first", "Play first", lambda *a: "") == "ok"
    assert calls == [
        ("play", "first video", None),
        ("play", "second video", None),
        ("play", "first", None),
    ]


def test_pause_and_resume_youtube_video_phrases(monkeypatch):
    calls = []
    monkeypatch.setattr(echo_actions, "_browser_job", lambda action, query="", browser=None: calls.append((action, query, browser)) or "ok")

    monkeypatch.setattr(browser_control, "_worker", None)
    assert echo_actions.handle("c1", "Pause the YouTube video", "", lambda *a: "") == "I don't have an active selected YouTube video."
    assert echo_actions.handle("c1", "Resume the YouTube video", "", lambda *a: "") == "I don't have an active selected YouTube video."

    monkeypatch.setattr(browser_control, "_worker", SimpleNamespace(_ctx=object()))
    assert echo_actions.handle("c1", "Pause the YouTube video", "", lambda *a: "") == "ok"
    assert echo_actions.handle("c1", "Resume the YouTube video", "", lambda *a: "") == "ok"
    assert calls == [("pause", "", None), ("resume", "", None)]


def test_open_chrome_and_search_youtube_routes_explicit_browser(monkeypatch):
    calls = []
    monkeypatch.setattr(echo_actions, "_browser_job", lambda action, query="", browser=None: calls.append((action, query, browser)) or "ok")

    result = echo_actions.handle(
        "c1",
        "Open Chrome and search YouTube for machine learning tutorials",
        "",
        lambda *a: "",
    )
    assert result == "ok"
    assert calls == [("youtube", "machine learning tutorials", "chrome")]


def test_deterministic_arithmetic_and_open_app(monkeypatch):
    assert echo_actions.handle("c1", "12 plus 30", "", lambda *a: "") == "12 plus 30 is 42."
    assert echo_actions.handle("c1", "10 divided by 0", "", lambda *a: "") == "Division by zero is undefined."

    tool_calls = []
    result = echo_actions.handle("c1", "Open Notepad", "Open Notepad", lambda conv, name, args, said: tool_calls.append((conv, name, args, said)) or "Opened Notepad")
    assert result == "Opened Notepad"
    assert tool_calls == [("c1", "open_app", {"name": "Notepad"}, "Open Notepad")]


def test_mode_switch_uses_echo_settings(monkeypatch):
    saved = {"mode": "offline"}
    monkeypatch.setattr(echo_settings, "update", lambda **kw: saved.update(kw) or dict(saved))
    monkeypatch.setattr(echo_settings, "get", lambda: dict(saved))
    assert echo_actions.handle("c1", "Switch to offline mode", "", lambda *a: "") == "Offline mode enabled."
    assert saved["mode"] == "offline"
    assert echo_actions.handle("c1", "Enable hybrid mode", "", lambda *a: "") == "Hybrid mode enabled."
    assert saved["mode"] == "hybrid"


def test_mic_dnd_and_speech_controls(monkeypatch):
    saved = {"mic_enabled": True, "dnd": False, "speaking_enabled": True}
    monkeypatch.setattr(echo_settings, "update", lambda **kw: saved.update(kw) or dict(saved))
    monkeypatch.setattr(echo_settings, "get", lambda: dict(saved))

    assert "off" in echo_actions.handle("c1", "Stop listening", "", lambda *a: "").lower()
    assert saved["mic_enabled"] is False
    assert "on" in echo_actions.handle("c1", "Start listening", "", lambda *a: "").lower()
    assert saved["mic_enabled"] is True
    assert "do not disturb" in echo_actions.handle("c1", "Be quiet", "", lambda *a: "").lower()
    assert saved["dnd"] is True
    assert "disabled" in echo_actions.handle("c1", "Disable do not disturb", "", lambda *a: "").lower()
    assert saved["dnd"] is False
    assert "muted" in echo_actions.handle("c1", "Mute voice", "", lambda *a: "").lower()
    assert saved["speaking_enabled"] is False
    assert "enabled" in echo_actions.handle("c1", "Unmute voice", "", lambda *a: "").lower()
    assert saved["speaking_enabled"] is True


def test_create_folder_and_system_status(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_actions, "_WORKSPACE", tmp_path)
    out = echo_actions.handle("c1", "Create folder cuda-demo", "", lambda *a: "")
    assert "cuda-demo" in out
    assert (tmp_path / "cuda-demo").is_dir()

    status = echo_actions.handle("c1", "System status", "", lambda *a: "")
    assert "RAM:" in status and "Recommended backend:" in status
