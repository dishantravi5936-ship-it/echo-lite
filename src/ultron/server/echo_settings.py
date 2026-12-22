"""Settings shared by the existing desktop, HUD and assistant brain."""
from __future__ import annotations

import json
import os
import re
import threading
import time

import httpx

from ultron.core.paths import get_config_dir

_CONFIG = get_config_dir() / "echo-settings.json"
_LOCK = threading.Lock()
_DEFAULTS = {"mode": "offline", "browser": "chrome", "voice_id": "JBFqnCBsd6RMkjVDRZzb", "online_voice": True}
_APPROVED_SPEECH: dict[str, float] = {}


def get() -> dict:
    try:
        saved = json.loads(_CONFIG.read_text(encoding="utf-8"))
        return {**_DEFAULTS, **saved} if isinstance(saved, dict) else dict(_DEFAULTS)
    except (OSError, ValueError):
        return dict(_DEFAULTS)


def update(**values) -> dict:
    if "mode" in values and values["mode"] not in {"offline", "hybrid"}:
        raise ValueError("Choose offline or hybrid mode.")
    if "browser" in values and values["browser"] not in {"chrome", "edge"}:
        raise ValueError("Choose Chrome or Edge.")
    if "voice_id" in values and not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", values["voice_id"]):
        raise ValueError("Enter a valid authorized ElevenLabs voice ID.")
    with _LOCK:
        settings = {**get(), **{key: value for key, value in values.items() if key in _DEFAULTS or key == "gemini_model"}}
        _CONFIG.parent.mkdir(parents=True, exist_ok=True)
        temp = _CONFIG.with_suffix(".tmp")
        temp.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        temp.replace(_CONFIG)
        if settings["mode"] == "offline":
            _APPROVED_SPEECH.clear()
    if settings["mode"] == "offline":
        from ultron.server import browser_control
        worker = browser_control._worker
        if worker is not None and worker._ctx is not None:
            try:
                def close_owned(w):
                    w._ctx.close()
                    w._ctx = None
                worker.call(close_owned, timeout=8)
            except Exception:
                pass
    return settings


def key(name: str) -> str:
    from ultron.server.cloud_router import _load_keys
    return os.environ.get(name) or _load_keys().get(name, "")


def status() -> dict:
    return {**get(), "gemini_configured": bool(key("GEMINI_API_KEY")),
            "elevenlabs_configured": bool(key("ELEVENLABS_API_KEY")),
            "local_model": os.environ.get("OMNIROUTE_LOCAL_FALLBACK", "qwen3.5:4b")}


def discover_gemini() -> list[str]:
    if get()["mode"] != "hybrid":
        raise ValueError("Enable Hybrid mode to check online models.")
    token = key("GEMINI_API_KEY")
    if not token:
        raise ValueError("Gemini API key is missing. Run configure-cloud.cmd.")
    with httpx.Client(timeout=12, trust_env=False) as client:
        response = client.get("https://generativelanguage.googleapis.com/v1beta/models", headers={"x-goog-api-key": token}, params={"pageSize": 100})
        response.raise_for_status()
    return [m["name"].removeprefix("models/") for m in response.json().get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", []) and m["name"].startswith("models/gemini-")]


def public_reason(prompt: str) -> str:
    """Send only the explicitly entered public prompt, never the tool/history context."""
    from ultron.server import ultron_brain
    from ultron.server.ultron_safety import looks_secret, redact
    if get()["mode"] != "hybrid":
        return "Enable Hybrid mode to ask Gemini."
    if (not prompt or len(prompt) > 1800 or looks_secret(prompt) or redact(prompt) != prompt
        or re.search(r"\b(password|credential|private (?:file|document|memory)|my (?:file|screen|clipboard|password|address))\b|[A-Za-z]:\\", prompt, re.I)):
        return "Please enter a short public question without private or credential data."
    token = key("GEMINI_API_KEY")
    try:
        if not token:
            raise ValueError("Missing Gemini key")
        selected = get().get("gemini_model")
        if not selected:
            models = discover_gemini()
            choices = [model for model in models if "flash" in model and not any(word in model for word in ("image", "audio", "live", "tts", "preview", "experimental"))]
            if not choices:
                raise ValueError("No available text Flash model")
            selected = sorted(choices, reverse=True)[0]
            update(gemini_model=selected)
        base = ultron_brain.PROVIDERS["gemini"][0]
        with httpx.Client(timeout=20, trust_env=False) as client:
            r = client.post(f"{base}/chat/completions", headers={"Authorization": f"Bearer {token}"},
                            json={"model": selected, "messages": [{"role": "system", "content": "You are ECHO. Answer the public question concisely in professional English."}, {"role": "user", "content": prompt}], "max_tokens": 450})
            r.raise_for_status()
            answer = r.json()["choices"][0]["message"]["content"].strip()
        if not answer:
            raise ValueError("Empty online response")
        with _LOCK:
            now = time.monotonic()
            for text in list(_APPROVED_SPEECH):
                if _APPROVED_SPEECH[text] < now:
                    _APPROVED_SPEECH.pop(text, None)
            for sentence in re.split(r"(?<=[.!?])\s+", answer):
                if sentence.strip() and not looks_secret(sentence) and redact(sentence) == sentence:
                    _APPROVED_SPEECH[sentence.strip()] = now + 90
            if not looks_secret(answer) and redact(answer) == answer:
                _APPROVED_SPEECH[answer] = now + 90
        return answer
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        try:
            local = ultron_brain._chat([{"role": "user", "content": prompt}], False).get("content", "")
        except Exception:
            local = "Local reasoning is unavailable right now."
        return f"Gemini unavailable. Local fallback: {local}"


def online_speech(text: str, preview: bool = False) -> bytes | None:
    """Cloud speech is restricted to an explicitly public answer or fixed preview."""
    config = get()
    if config["mode"] != "hybrid" or not config["online_voice"]:
        return None
    text = text.strip()
    if preview:
        text = "Hello. I am ECHO, your personal desktop assistant. How may I help you today?"
    else:
        with _LOCK:
            if _APPROVED_SPEECH.pop(text, 0) < time.monotonic():
                return None
    from ultron.speech.elevenlabs_tts import ElevenLabsTTSBackend
    token = key("ELEVENLABS_API_KEY")
    if not token:
        return None
    try:
        return ElevenLabsTTSBackend(api_key=token, model="eleven_flash_v2_5", voice_id=config["voice_id"]).synthesize(text, output_format="wav").audio
    except (RuntimeError, ValueError):
        return None
