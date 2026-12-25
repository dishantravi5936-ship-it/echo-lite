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

DEFAULT_GEMINI_MODEL = "gemini-3.1-flash-lite"
_CONFIG = get_config_dir() / "echo-settings.json"
_LOCK = threading.Lock()
_DEFAULTS = {
    "mode": "offline",
    "browser": "chrome",
    "voice_id": "XrExE9yKIg1WjnnlVkGX",  # Matilda (verified female account voice)
    "online_voice": True,
    "voice_speed": 1.0,
    "voice_stability": 0.5,
    "voice_similarity": 0.75,
    "mic_enabled": True,
    "wake_word_enabled": True,
    "dnd": False,
    "speaking_enabled": True,
}
_EDITABLE_KEYS = set(_DEFAULTS) | {"gemini_model", "gemini_backup_model"}
_APPROVED_SPEECH: dict[str, float] = {}
_VOICES_CACHE: tuple[float, list[dict]] = (0.0, [])
_VOICES_TTL_S = 300.0
_TRANSIENT_STATUSES = (408, 429, 500, 502, 503, 504)
_NON_RETRYABLE_STATUSES = (401, 403)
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
    if "voice_id" in values and not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", str(values["voice_id"])):
        raise ValueError("Enter a valid authorized ElevenLabs voice ID.")
    if "voice_speed" in values:
        speed = float(values["voice_speed"])
        if not 0.7 <= speed <= 1.2:
            raise ValueError("Voice speed must be between 0.7 and 1.2.")
        values["voice_speed"] = round(speed, 2)
    if "voice_stability" in values:
        stability = float(values["voice_stability"])
        if not 0.0 <= stability <= 1.0:
            raise ValueError("Voice stability must be between 0.0 and 1.0.")
        values["voice_stability"] = round(stability, 2)
    if "voice_similarity" in values:
        sim = float(values["voice_similarity"])
        if not 0.0 <= sim <= 1.0:
            raise ValueError("Voice similarity must be between 0.0 and 1.0.")
        values["voice_similarity"] = round(sim, 2)
    for bkey in ("mic_enabled", "wake_word_enabled", "dnd", "speaking_enabled", "online_voice"):
        if bkey in values:
            values[bkey] = bool(values[bkey])

    with _LOCK:
        settings = {**get(), **{k: v for k, v in values.items() if k in _EDITABLE_KEYS}}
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
    from ultron.server import ultron_brain
    brain_state = getattr(ultron_brain, "_BRAIN", {})
    return {
        **get(),
        "gemini_configured": bool(key("GEMINI_API_KEY")),
        "elevenlabs_configured": bool(key("ELEVENLABS_API_KEY")),
        "gemini_default_model": DEFAULT_GEMINI_MODEL,
        "local_model": os.environ.get("OMNIROUTE_LOCAL_FALLBACK", "qwen3.5:4b"),
        "active_provider": brain_state.get("provider", "ollama"),
        "active_model": brain_state.get("model", os.environ.get("OMNIROUTE_LOCAL_FALLBACK", "qwen3.5:4b")),
        "last_latency_ms": brain_state.get("ms", 0),
    }


def discover_gemini() -> list[str]:
    if get()["mode"] != "hybrid":
        raise ValueError("Enable Hybrid mode to check online models.")
    token = key("GEMINI_API_KEY")
    if not token:
        raise ValueError("Gemini API key is missing. Run configure-cloud.cmd.")
    with httpx.Client(timeout=12, trust_env=False) as client:
        response = client.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            headers={"x-goog-api-key": token},
            params={"pageSize": 100},
        )
        response.raise_for_status()
    return [
        m["name"].removeprefix("models/")
        for m in response.json().get("models", [])
        if "generateContent" in m.get("supportedGenerationMethods", [])
        and m["name"].startswith("models/gemini-")
    ]


def _pick_gemini_text_models(models: list[str]) -> list[str]:
    """Rank available text Flash models, preferring stable fast non-preview ones."""
    choices = [
        model for model in models
        if re.fullmatch(r"gemini-\d+(?:\.\d+)?-flash(?:-lite)?(?:-preview)?", model)
    ]
    if not choices:
        raise ValueError("No available text Flash model")

    def priority(model: str):
        version = tuple(int(part) for part in model.split("-")[1].split("."))
        # Prefer stable (non-preview) models first; higher version next.
        return ("preview" not in model, version, "lite" in model)

    return sorted(choices, key=priority, reverse=True)


def gemini_health() -> dict:
    """Bounded, secret-safe health check for the configured Gemini API."""
    config = get()
    if config["mode"] != "hybrid":
        return {"status": "offline_mode", "configured": bool(key("GEMINI_API_KEY")), "model": config.get("gemini_model", ""), "latency_ms": 0, "detail": "Offline mode is active."}
    token = key("GEMINI_API_KEY")
    if not token:
        return {"status": "missing_key", "configured": False, "model": "", "latency_ms": 0, "detail": "Gemini API key is missing."}
    started = time.monotonic()
    try:
        models = discover_gemini()
        ranked = _pick_gemini_text_models(models)
        selected = config.get("gemini_model") if config.get("gemini_model") in models else ranked[0]
        return {
            "status": "ok",
            "configured": True,
            "model": selected,
            "available_flash_models": ranked[:8],
            "latency_ms": int((time.monotonic() - started) * 1000),
            "detail": f"Connected ({len(models)} models available).",
        }
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        state = "auth_error" if code in _NON_RETRYABLE_STATUSES else ("quota_exceeded" if code == 429 else "unavailable")
        return {
            "status": state,
            "configured": True,
            "model": config.get("gemini_model", ""),
            "latency_ms": int((time.monotonic() - started) * 1000),
            "detail": f"Gemini returned HTTP {code}.",
        }
    except (httpx.HTTPError, ValueError) as exc:
        return {
            "status": "unavailable",
            "configured": True,
            "model": config.get("gemini_model", ""),
            "latency_ms": int((time.monotonic() - started) * 1000),
            "detail": f"Gemini check failed ({type(exc).__name__}).",
        }


def list_elevenlabs_voices(force: bool = False, gender: str = "") -> list[dict]:
    """Return available ElevenLabs voices from the configured account without leaking credentials."""
    global _VOICES_CACHE
    token = key("ELEVENLABS_API_KEY")
    if not token:
        return []
    now = time.monotonic()
    cached_at, cached = _VOICES_CACHE
    if not force and cached and (now - cached_at) < _VOICES_TTL_S:
        voices = cached
    else:
        with httpx.Client(timeout=12, trust_env=False) as client:
            response = client.get(
                "https://api.elevenlabs.io/v1/voices",
                headers={"xi-api-key": token},
            )
            response.raise_for_status()
            raw = response.json().get("voices", [])
        voices = []
        for item in raw:
            if not isinstance(item, dict) or not item.get("voice_id"):
                continue
            labels = item.get("labels") or {}
            voices.append({
                "voice_id": str(item["voice_id"]),
                "name": str(item.get("name") or item["voice_id"]),
                "gender": str(labels.get("gender") or "").lower(),
                "accent": str(labels.get("accent") or "").lower(),
                "category": str(item.get("category") or ""),
                "preview_url": str(item.get("preview_url") or ""),
            })
        _VOICES_CACHE = (now, voices)
    if gender:
        wanted = gender.strip().lower()
        return [v for v in voices if v["gender"] == wanted]
    return list(voices)


def public_reason(prompt: str) -> str:
    """Send only the explicitly entered public prompt, never the tool/history context."""
    from ultron.server import ultron_brain
    from ultron.server.ultron_safety import looks_secret, redact
    if get()["mode"] != "hybrid":
        return "Enable Hybrid mode to ask Gemini."
    if (
        not prompt
        or len(prompt) > 1800
        or looks_secret(prompt)
        or redact(prompt) != prompt
        or re.search(
            r"\b(password|credential|private (?:file|document|memory)|my (?:file|screen|clipboard|password|address))\b|[A-Za-z]:\\",
            prompt,
            re.I,
        )
    ):
        return "Please enter a short public question without private or credential data."
    token = key("GEMINI_API_KEY")
    try:
        if not token:
            raise ValueError("Missing Gemini key")
        config = get()
        selected = config.get("gemini_model")
        discovered: list[str] = []
        if not selected:
            discovered = _pick_gemini_text_models(discover_gemini())
            selected = discovered[0]
        base = ultron_brain.PROVIDERS["gemini"][0]
        started = time.monotonic()
        with httpx.Client(timeout=httpx.Timeout(18, connect=5), trust_env=False) as client:
            def request_model(model: str) -> str:
                last_err: Exception | None = None
                for attempt in range(2):
                    try:
                        response = client.post(
                            f"{base}/chat/completions",
                            headers={"Authorization": f"Bearer {token}"},
                            json={
                                "model": model,
                                "messages": [
                                    {"role": "system", "content": "You are ECHO. Answer the public question in one to three short spoken English sentences, with no markdown, lists or code."},
                                    {"role": "user", "content": prompt},
                                ],
                                "max_tokens": 450,
                            },
                        )
                        response.raise_for_status()
                        answer = (response.json()["choices"][0]["message"].get("content") or "").strip()
                        if not answer:
                            raise ValueError("Empty online response")
                        return answer
                    except httpx.HTTPStatusError as err:
                        code = err.response.status_code
                        if code in _NON_RETRYABLE_STATUSES:
                            raise
                        if code == 429 or code not in _TRANSIENT_STATUSES or attempt == 1:
                            raise
                        last_err = err
                        time.sleep(0.4 * (2 ** attempt))
                    except (httpx.TimeoutException, httpx.TransportError) as err:
                        if attempt == 1:
                            raise
                        last_err = err
                        time.sleep(0.4 * (2 ** attempt))
                raise last_err or RuntimeError("Gemini request failed")

            actual = selected
            try:
                answer = request_model(selected)
            except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as first_error:
                code = first_error.response.status_code if isinstance(first_error, httpx.HTTPStatusError) else None
                # Do not retry invalid API keys or permanently unauthorized accounts.
                if code in _NON_RETRYABLE_STATUSES:
                    raise
                if get()["mode"] != "hybrid":
                    raise
                backup = config.get("gemini_backup_model")
                if not backup or backup == selected:
                    options = discovered or _pick_gemini_text_models(discover_gemini())
                    backup = next((model for model in options if model != selected), None)
                if not backup:
                    raise
                log.warning(
                    "Gemini %s unavailable (%s%s); trying %s",
                    selected,
                    type(first_error).__name__,
                    f", HTTP {code}" if code else "",
                    backup,
                )
                answer = request_model(backup)
                actual = backup
                update(gemini_backup_model=backup)

        if not config.get("gemini_model"):
            update(gemini_model=actual)
        ultron_brain._BRAIN.update(
            provider="gemini",
            model=actual,
            ms=int((time.monotonic() - started) * 1000),
        )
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
        if status_code in _NON_RETRYABLE_STATUSES:
            reason = f" (HTTP {status_code}: check API key)"
        elif status_code == 429:
            reason = " (HTTP 429: quota exceeded)"
        elif status_code:
            reason = f" (HTTP {status_code})"
        else:
            reason = f" ({type(exc).__name__})"
        log.warning("Gemini unavailable%s; local fallback", reason)
        try:
            local = ultron_brain._chat([{"role": "user", "content": prompt}], False).get("content", "")
            ultron_brain._BRAIN.update(provider="ollama", model=os.environ.get("OMNIROUTE_LOCAL_FALLBACK", "qwen3.5:4b"))
        except Exception:
            local = "Local reasoning is unavailable right now."
        return f"Gemini unavailable{reason}. Local fallback: {local}"


def _consume_approved_speech(text: str, *, preview: bool = False) -> str | None:
    """Return approved text for cloud speech if policy permits, else None."""
    config = get()
    if config["mode"] != "hybrid" or not config["online_voice"]:
        return None
    if not config.get("speaking_enabled", True) and not preview:
        return None
    if config.get("dnd", False) and not preview:
        return None
    if preview:
        return "Hello. I am ECHO, your personal desktop assistant. How may I help you today?"
    cleaned = text.strip()
    if not cleaned:
        return None
    with _LOCK:
        if _APPROVED_SPEECH.pop(cleaned, 0) < time.monotonic():
            return None
    return cleaned


def online_speech(text: str, preview: bool = False) -> bytes | None:
    """Cloud speech is restricted to an explicitly public answer or fixed preview."""
    approved = _consume_approved_speech(text, preview=preview)
    if approved is None:
        return None
    config = get()
    from ultron.speech.elevenlabs_tts import ElevenLabsTTSBackend
    token = key("ELEVENLABS_API_KEY")
    if not token:
        return None
    try:
        result = ElevenLabsTTSBackend(
            api_key=token,
            model="eleven_flash_v2_5",
            voice_id=config["voice_id"],
        ).synthesize(
            approved,
            output_format="wav",
            speed=float(config.get("voice_speed", 1.0)),
            stability=float(config.get("voice_stability", 0.5)),
            similarity_boost=float(config.get("voice_similarity", 0.75)),
        )
        if len(result.audio) <= 44:
            return None
        log.warning("ElevenLabs synthesis received (%d bytes)", len(result.audio))
        return result.audio
    except (RuntimeError, ValueError):
        return None


def online_speech_stream(
    text: str,
    *,
    preview: bool = False,
    cancel_event=None,
    on_response=None,
):
    """Stream raw 24 kHz 16-bit mono PCM chunks for an approved public utterance.

    Returns an iterator of bytes chunks, or None when cloud streaming is not permitted/configured.
    """
    approved = _consume_approved_speech(text, preview=preview)
    if approved is None:
        return None
    config = get()
    token = key("ELEVENLABS_API_KEY")
    if not token:
        return None
    from ultron.speech.elevenlabs_tts import ElevenLabsTTSBackend
    backend = ElevenLabsTTSBackend(
        api_key=token,
        model="eleven_flash_v2_5",
        voice_id=config["voice_id"],
    )
    return backend.synthesize_stream(
        approved,
        speed=float(config.get("voice_speed", 1.0)),
        stability=float(config.get("voice_stability", 0.5)),
        similarity_boost=float(config.get("voice_similarity", 0.75)),
        cancel_event=cancel_event,
        on_response=on_response,
    )
