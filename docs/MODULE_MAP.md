# ECHO Lite — Module Map (R0-1)

Branch: `echo-lite-development` · Checkpoints verified: `6e73f7f`, `4ad7e7b`, `37a7e7b`, `eedb14c`.

## 1. Functional Areas & Actual File Paths

| Area | Primary File(s) | Key Entry Points |
| --- | --- | --- |
| **Desktop / Bootstrap** | `launch-echo.cmd`, `src/ultron/ultron_desktop.py` | `ensure_services()`, `_ensure_echo_ollama()`, `Ears.run()` / `_loop()`, `Mouth` |
| **FastAPI Server & Routes** | `src/ultron/server/ultron_brain.py`, `src/ultron/server/app.py` | `@ultron_router` (35 routes incl. `/v1/ultron/reply`, `/v1/ultron/reply/stream`, `/v1/ultron/speak`, `/v1/ultron/events`, `/v1/echo/*`) |
| **Intent Router (T1-1)** | `src/ultron/server/router.py` | `IntentRouter.route(text) -> RouteDecision` (Layer 1 regex/alias + Layer 2 keyword scorer, zero LLM calls on action path) |
| **Bounded Planner (Phase 1)** | `src/ultron/server/echo_planner.py` | `classify_intent()`, `split_steps()`, `requires_approval()`, `execute_plan()`, `cancel_active()` |
| **Typed Tool Registry (T1-2)** | `src/ultron/server/echo_tools.py` | `ToolResult`, Pydantic schemas (`extra="forbid"`), `execute(name, raw_args)`, `json_schemas()` |
| **Deterministic Action Handler** | `src/ultron/server/echo_actions.py` | `handle(conv, text, said, run_tool)`, `_browser_job()`, `observe_window()`, `visual_window()` |
| **Desktop / Windows Automation** | `src/ultron/server/pc_control.py`, `src/ultron/server/desktop_control.py` | `pc_control.run("open_app", ...)`, `desktop_control.focus()`, `calculator_display()`, `_snapshot()` |
| **Browser Automation** | `src/ultron/server/browser_control.py` | `_Worker`, `installed_browser()`, `close_browser()`, Playwright context |
| **Settings, Gemini & ElevenLabs** | `src/ultron/server/echo_settings.py` | `get()`, `update()`, `status()`, `gemini_health()`, `public_reason()`, `list_elevenlabs_voices()`, `online_speech()` |
| **TTS Backends** | `src/ultron/speech/elevenlabs_tts.py`, `src/ultron/ultron_voice.py` | `ElevenLabsTTSBackend.synthesize()`, `sapi_wav()` |
| **STT / Wake Word** | `src/ultron/speech/faster_whisper.py`, `src/ultron/ultron_desktop.py` | `FasterWhisperBackend` (CPU/int8, in-memory `io.BytesIO`), `Ears._loop()` (`_WAKE_ALIAS`, `_echo_policy()`) |
| **Resource Manager** | `src/ultron/server/echo_resources.py` | `snapshot()`, `cuda_capabilities()`, `can_admit()`, `track_inference()`, `vram_slot()` |
| **Safety & Redaction** | `src/ultron/server/ultron_safety.py` | `looks_secret()`, `redact()`, `log_action()`, `recent_actions()` |
| **Frontend HUD** | `frontend/src/pages/UltronPage.tsx`, `frontend/src/lib/api.ts` | Static compiled HUD served from `src/ultron/server/static/` when `ULTRON_STATIC_HUD=1` |

## 2. FastAPI Route Surface (`@ultron_router`)

- **Conversation**: `POST /v1/ultron/reply`, `POST /v1/ultron/reply/stream`, `GET/POST /v1/ultron/history`, `GET /v1/ultron/events`
- **ECHO Control & Telemetry**: `POST /v1/echo/stop`, `POST /v1/echo/cancel`, `POST /v1/echo/quit`, `GET/POST /v1/echo/settings`, `GET /v1/echo/resources`, `GET /v1/echo/gemini-health`, `GET /v1/echo/voices`, `POST /v1/echo/voice-preview`
- **Speech & Voice ID**: `POST /v1/ultron/speak`, `GET/POST/DELETE /v1/ultron/voice`, `POST /v1/ultron/voice/check`
- **Desktop / Modes**: `GET /v1/ultron/apps`, `GET /v1/ultron/actions`, `POST /v1/ultron/vision`, `POST /v1/ultron/pilot`, `POST /v1/ultron/sentinel`, `GET /v1/ultron/stats`

## 3. End-to-End Request Traces

### Trace A: `"open notepad"`
1. HUD / voice submits `POST /v1/ultron/reply` (or `/reply/stream`) with `messages=[{role: "user", content: "open notepad"}]`.
2. `echo_actions.handle(conv, "open notepad", said, run_tool)` matches `^(?:open|launch|...) (notepad|...)$` deterministically (**0 LLM calls**).
3. Calls `run_tool(conv, "open_app", {"name": "Notepad"}, said)` → `pc_control.run("open_app", ...)` → `open_path("notepad.exe")`.
4. Polls `_running("notepad")` up to 15×0.2 s and returns `"Opened Notepad."` (or honest unverified status).
5. HUD optionally requests `POST /v1/ultron/speak` (returns HTTP 204 when muted/DND, ElevenLabs WAV for approved public speech, or Windows SAPI WAV offline).

### Trace B: `"what time is it"`
1. Voice (`Ears._loop()` → `FasterWhisperBackend` CPU/int8) or HUD sends `POST /v1/ultron/reply`.
2. Matches instant deterministic time routine in `ultron_brain._INSTANT` (**0 LLM calls**).
3. Returns formatted local system time directly without invoking Ollama or Gemini.

## 4. Unused / Legacy Notes
- OmniRoute port `20128` is skipped when `ECHO_LITE=1` points `ULTRON_PROVIDER=custom` directly to local Ollama `11434`.
- `src/ultron/engine/gemma_cpp.py` is upstream optional code (4 live tests blocked by unconfigured Kaggle weights; unused by ECHO Lite).
