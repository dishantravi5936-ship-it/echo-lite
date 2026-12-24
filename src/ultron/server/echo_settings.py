"""Settings shared by the existing desktop, HUD and assistant brain."""
from __future__ import annotations

import json
import logging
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
log = logging.getLogger(__name__)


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
        settings = {**get(), **{key: value for key, value in values.items() if key in _DEFAULTS or key in {"gemini_model", "gemini_backup_model"}}}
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
                worker.call(lambda w: w.close_browser(), timeout=8)
            except Exception:
                pass
    return settings


def key(name: str) -> str:
    # configure-cloud.cmd can replace a key while the app is running. Prefer
    # the isolated runtime file over the inherited startup environment.
    try:
        for line in reversed((_CONFIG.parent / "cloud-keys.env").read_text(encoding="utf-8-sig").splitlines()):
            key_name, separator, value = line.partition("=")
            if separator and key_name.strip() == name:
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                    value = value[1:-1]
                return value
    except OSError:
        pass
    return os.environ.get(name, "")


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
        def text_models() -> list[str]:
            models = discover_gemini()
            # generateContent is also advertised by specialized Omni models.
            # Restrict automatic selection to the numbered text Flash family.
            choices = [model for model in models if re.fullmatch(
                r"gemini-\d+(?:\.\d+)?-flash(?:-lite)?(?:-preview)?", model
            )]
            if not choices:
                raise ValueError("No available text Flash model")
            def priority(model: str):
                version = tuple(int(part) for part in model.split("-")[1].split("."))
                return ("lite" not in model, "preview" not in model, version)
            return sorted(choices, key=priority, reverse=True)

        config = get()
        selected = config.get("gemini_model")
        discovered = [] if selected else text_models()
        selected = selected or discovered[0]
        base = ultron_brain.PROVIDERS["gemini"][0]
        started = time.monotonic()
        with httpx.Client(timeout=httpx.Timeout(12, connect=4), trust_env=False) as client:
            def request_model(model: str) -> str:
                response = client.post(
                    f"{base}/chat/completions",
                    headers={"Authorization": f"Bearer {token}"},
                    json={"model": model, "messages": [
                        {"role": "system", "content": "You are ECHO. Answer the public question in one to three short spoken English sentences, with no markdown, lists or code."},
                        {"role": "user", "content": prompt},
                    ], "max_tokens": 450},
                )
                response.raise_for_status()
                answer = (response.json()["choices"][0]["message"].get("content") or "").strip()
                if not answer:
                    raise ValueError("Empty online response")
                return answer

            actual = selected
            try:
                answer = request_model(selected)
            except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as first_error:
                code = first_error.response.status_code if isinstance(first_error, httpx.HTTPStatusError) else None
                if code is not None and code not in (400, 403, 404, 408, 429, 500, 502, 503, 504):
                    raise
                if get()["mode"] != "hybrid":
                    raise
                backup = config.get("gemini_backup_model")
                if not backup or backup == selected:
                    options = discovered or text_models()
                    backup = next((model for model in options if model != selected), None)
                if not backup:
                    raise
                log.warning("Gemini %s unavailable (%s%s); trying %s", selected,
                            type(first_error).__name__, f", HTTP {code}" if code else "", backup)
                answer = request_model(backup)
                actual = backup
                update(gemini_backup_model=backup)
        if not config.get("gemini_model"):
            update(gemini_model=actual)
        ultron_brain._BRAIN.update(model=actual, ms=int((time.monotonic() - started) * 1000))
        with _LOCK:
            now = time.monotonic()
            for text in list(_APPROVED_SPEECH):
                if _APPROVED_SPEECH[text] < now:
                    _APPROVED_SPEECH.pop(text, None)
            for sentence in re.split(r"(?<=[.!?…।])\s+", answer):
                if sentence.strip() and not looks_secret(sentence) and redact(sentence) == sentence:
                    _APPROVED_SPEECH[sentence.strip()] = now + 90
            if not looks_secret(answer) and redact(answer) == answer:
                _APPROVED_SPEECH[answer] = now + 90
        log.warning("Gemini public answer received from %s", actual)
        return answer
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        status_code = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        log.warning("Gemini unavailable (%s%s); local fallback", type(exc).__name__,
                 f", HTTP {status_code}" if status_code else "")
        try:
            local = ultron_brain._chat([{"role": "user", "content": prompt}], False).get("content", "")
        except Exception:
            local = "Local reasoning is unavailable right now."
        reason = f" (HTTP {status_code})" if status_code else ""
        return f"Gemini unavailable{reason}. Local fallback: {local}"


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
        result = ElevenLabsTTSBackend(api_key=token, model="eleven_flash_v2_5", voice_id=config["voice_id"]).synthesize(text, output_format="wav")
        if len(result.audio) <= 44:
            return None
        log.warning("ElevenLabs synthesis received (%d bytes)", len(result.audio))
        return result.audio
    except (RuntimeError, ValueError):
        return None
