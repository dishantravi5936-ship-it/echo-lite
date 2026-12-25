"""Tests for ECHO settings, Gemini reliability, DND/mic controls, and ElevenLabs voice selection."""
from __future__ import annotations

import httpx
import pytest

from ultron.server import echo_settings


def test_global_controls_and_voice_settings_persist(tmp_path, monkeypatch):
    cfg = tmp_path / "echo-settings.json"
    monkeypatch.setattr(echo_settings, "_CONFIG", cfg)

    saved = echo_settings.update(
        mode="hybrid",
        browser="chrome",
        voice_id="XrExE9yKIg1WjnnlVkGX",
        voice_speed=1.1,
        voice_stability=0.65,
        voice_similarity=0.8,
        mic_enabled=False,
        wake_word_enabled=False,
        dnd=True,
        speaking_enabled=False,
    )
    assert saved["mic_enabled"] is False
    assert saved["dnd"] is True
    assert saved["speaking_enabled"] is False
    assert saved["voice_speed"] == 1.1

    loaded = echo_settings.get()
    assert loaded["voice_id"] == "XrExE9yKIg1WjnnlVkGX"
    assert loaded["mic_enabled"] is False
    assert loaded["dnd"] is True


def test_voice_parameter_validation(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_settings, "_CONFIG", tmp_path / "echo-settings.json")
    with pytest.raises(ValueError):
        echo_settings.update(voice_speed=2.0)
    with pytest.raises(ValueError):
        echo_settings.update(voice_stability=1.5)
    with pytest.raises(ValueError):
        echo_settings.update(voice_similarity=-0.1)


def test_pick_gemini_text_models_prefers_stable_over_preview():
    ranked = echo_settings._pick_gemini_text_models([
        "gemini-3-flash-preview",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-preview-tts",
        "gemini-2.5-flash",
    ])
    assert ranked[0] == "gemini-3.1-flash-lite"
    assert "gemini-2.5-flash-preview-tts" not in ranked


def test_gemini_health_offline_and_missing_key(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_settings, "_CONFIG", tmp_path / "echo-settings.json")
    monkeypatch.setattr(echo_settings, "key", lambda _name: "")

    echo_settings.update(mode="offline")
    assert echo_settings.gemini_health()["status"] == "offline_mode"

    echo_settings.update(mode="hybrid")
    assert echo_settings.gemini_health()["status"] == "missing_key"


def test_gemini_health_handles_auth_and_quota(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_settings, "_CONFIG", tmp_path / "echo-settings.json")
    monkeypatch.setattr(echo_settings, "key", lambda _name: "fake-test-key")
    echo_settings.update(mode="hybrid")

    def make_err(code):
        req = httpx.Request("GET", "https://generativelanguage.googleapis.com/v1beta/models")
        resp = httpx.Response(code, request=req)
        raise httpx.HTTPStatusError("err", request=req, response=resp)

    monkeypatch.setattr(echo_settings, "discover_gemini", lambda: make_err(401))
    assert echo_settings.gemini_health()["status"] == "auth_error"

    monkeypatch.setattr(echo_settings, "discover_gemini", lambda: make_err(429))
    assert echo_settings.gemini_health()["status"] == "quota_exceeded"


def test_online_speech_respects_dnd_and_speaking_muted(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_settings, "_CONFIG", tmp_path / "echo-settings.json")
    monkeypatch.setattr(echo_settings, "key", lambda _name: "fake-key")
    echo_settings.update(mode="hybrid", online_voice=True, dnd=True, speaking_enabled=True)
    assert echo_settings.online_speech("Hello world", preview=False) is None

    echo_settings.update(dnd=False, speaking_enabled=False)
    assert echo_settings.online_speech("Hello world", preview=False) is None


def test_list_elevenlabs_voices_filters_female(monkeypatch):
    monkeypatch.setattr(echo_settings, "key", lambda _name: "fake-key")
    monkeypatch.setattr(echo_settings, "_VOICES_CACHE", (0.0, []))

    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "voices": [
                    {"voice_id": "v1", "name": "Matilda", "labels": {"gender": "female", "accent": "american"}},
                    {"voice_id": "v2", "name": "Daniel", "labels": {"gender": "male", "accent": "british"}},
                ]
            }

    class FakeClient:
        def __init__(self, **_kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            pass

        def get(self, *_a, **_kw):
            return FakeResp()

    monkeypatch.setattr(echo_settings.httpx, "Client", FakeClient)
    female = echo_settings.list_elevenlabs_voices(force=True, gender="female")
    assert len(female) == 1
    assert female[0]["voice_id"] == "v1"
    assert female[0]["name"] == "Matilda"
