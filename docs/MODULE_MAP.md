# ECHO Lite — Module Map (R0-1)

Branch: `echo-lite-development` · Checkpoints verified: `6e73f7f`, `4ad7e7b`, `37a7e6d`, `eedb14c`, `bd85fa8`, `59dd457`, `915c9fa`, `c99fef8` (M2 voice streaming, browser reliability & tool integration applied on top of `c99fef8`).

## 1. Functional Areas & Actual File Paths

| Area | Primary File(s) | Key Entry Points |
| --- | --- | --- |
| **Desktop / Bootstrap** | `launch-echo.cmd`, `src/ultron/ultron_desktop.py` | `ensure_services()`, `_ensure_echo_ollama()`, `Ears.run()` / `_loop()`, `Mouth` |
| **FastAPI Server & Routes** | `src/ultron/server/ultron_brain.py`, `src/ultron/server/app.py` | `@ultron_router` (38 routes incl. `/v1/ultron/reply`, `/v1/ultron/reply/stream`, `/v1/ultron/speak`, `/v1/ultron/events`, `/v1/echo/*`) |
| **Intent Router (T1-1)** | `src/ultron/server/router.py` | `IntentRouter.route(text) -> RouteDecision` (**live-wired** in `echo_actions.py`; Layer 1 deterministic + read-only safety-guarded Layer 2, zero LLM calls on action path) |
| **Bounded Planner (Phase 1)** | `src/ultron/server/echo_planner.py` | `classify_intent()`, `split_steps()`, `requires_approval()`, `execute_plan()`, `cancel_active()`, `active_task()`, `last_task()` (**live-wired** for ASSIST/EXECUTE + `/v1/echo/cancel` + `/v1/echo/task`) |
| **Typed Tool Registry (T1-2)** | `src/ultron/server/echo_tools.py` | 25 Pydantic-validated tools (`extra="forbid"`, incl. `open_app`, `remember`, `set_reminder`, `list_reminders`, `recall`, `observe_window`, `browser_nav`), Guardian risk/approval + `owner_lock` + shell/secret gates, `workspace_scope()`, SHA-256 + overwrite guard, `ToolResult`, `json_schemas()` |
| **Speech Session & Streaming** | `src/ultron/speech/session.py`, `src/ultron/speech/elevenlabs_tts.py` | `SpeechSessionManager` (authoritative active session, abort hooks, stale-chunk rejection), `split_sentences()`, `ElevenLabsTTSBackend.synthesize_stream()` (`pcm_s16le_24000_mono`) |
| **Deterministic Action Handler** | `src/ultron/server/echo_actions.py` | `execute_routed() -> ToolResult | None`, `handle()`, `last_route()`, `_browser_job()` (`_ACTIVE_CONV` ContextVar + `actual.path != "/search"` honesty check), `observe_window()`, `visual_window()` |
| **Screen Context & Memory** | `src/ultron/server/echo_context.py`, `src/ultron/server/echo_memory.py` | `ContextStore` (browser result + screen context + reference resolution, **live-wired**), `LiveEchoMemory` (`ultron.db` `echo_*` tables + SQLite **FTS5**, **live-wired** via `/v1/echo/memory`) |
| **Desktop / Windows Automation** | `src/ultron/server/pc_control.py`, `src/ultron/server/desktop_control.py` | `pc_control.run("open_app", ...)`, `desktop_control.focus()`, `calculator_display()`, `_snapshot()` |
| **Browser Automation** | `src/ultron/server/browser_control.py` | `_Worker`, `installed_browser()`, `close_browser()`, Playwright context |
| **Settings, Gemini & ElevenLabs** | `src/ultron/server/echo_settings.py` | `get()`, `update()`, `status()`, `gemini_health()`, `public_reason()`, `list_elevenlabs_voices()`, `online_speech()` |
| **TTS Backends** | `src/ultron/speech/elevenlabs_tts.py`, `src/ultron/ultron_voice.py` | `ElevenLabsTTSBackend.synthesize()`, `sapi_wav()` |
| **STT / Wake Word** | `src/ultron/speech/faster_whisper.py`, `src/ultron/ultron_desktop.py` | `FasterWhisperBackend` (CPU/int8, in-memory `io.BytesIO`), `Ears._loop()` (`_WAKE_ALIAS`, `_echo_policy()`) |
| **Resource Manager** | `src/ultron/server/echo_resources.py` | `snapshot()` (incl. `vram_owner`), `cuda_capabilities()`, `can_admit()` (**live-wired** for `local_inference`, `browser`, `vision`), `track_inference()`, `vram_slot()` (**live-wired** for `llm` & `vision`) |
| **Safety & Redaction** | `src/ultron/server/ultron_safety.py`, `src/ultron/owner_lock.py` | `looks_secret()`, `redact()`, `log_action()`, `recent_actions()`, `owner_lock.allowed()` |
| **Frontend HUD** | `frontend/src/pages/UltronPage.tsx`, `frontend/src/lib/api.ts` | Static compiled HUD served from `src/ultron/server/static/` when `ULTRON_STATIC_HUD=1`; connected to `/v1/echo/{settings,resources,gemini-health,voices,voice-preview,stop,cancel,quit}` |

## 2. FastAPI Route Surface (`@ultron_router`)

- **Conversation**: `POST /v1/ultron/reply`, `POST /v1/ultron/reply/stream`, `GET/POST /v1/ultron/history`, `GET /v1/ultron/events`
- **ECHO Control & Telemetry**: `POST /v1/echo/stop`, `POST /v1/echo/cancel`, `POST /v1/echo/quit`, `GET/POST /v1/echo/settings`, `GET /v1/echo/resources` (incl. `vram_owner`, `active_task`, `last_task`, `last_route`), `GET /v1/echo/task`, `GET /v1/echo/memory`, `DELETE /v1/echo/memory/{kind}/{item_id}`, `GET /v1/echo/gemini-health`, `GET /v1/echo/voices`, `POST /v1/echo/voice-preview`
- **Speech & Voice ID**: `POST /v1/ultron/speak`, `POST /v1/ultron/speak/stream`, `GET/POST/DELETE /v1/ultron/voice`, `POST /v1/ultron/voice/check`
- **Desktop / Modes**: `GET /v1/ultron/apps`, `GET /v1/ultron/actions`, `POST /v1/ultron/vision`, `POST /v1/ultron/pilot`, `POST /v1/ultron/sentinel`, `GET /v1/ultron/stats`

## 3. End-to-End Request Traces

### Trace A: `"open notepad"`
1. HUD / voice submits `POST /v1/ultron/reply` (or `/reply/stream`) with `messages=[{role: "user", content: "open notepad"}]`.
2. `ultron_brain._instant()` invokes `echo_actions.handle()` → `execute_routed()` → `echo_planner.classify_intent("open notepad")` (`EXECUTE`) → `IntentRouter.route()` (`layer1`, `l1:open_app`, **0 LLM calls**) → `echo_planner.execute_plan()`.
3. Guardian `requires_approval()` checks the step, then `run_tool(conv, "open_app", {"name": "Notepad"}, said)` → `pc_control.run("open_app", ...)` focuses an existing window or launches `notepad.exe`.
4. Result is wrapped in `ToolResult`, redacted + logged in `ultron.db` (`actions` + `echo_task_history`), and exposed via `GET /v1/echo/resources` and `GET /v1/echo/task`.
5. HUD optionally requests `POST /v1/ultron/speak` (HTTP 204 when muted/DND, ElevenLabs WAV for approved public speech, or Windows SAPI WAV offline).

### Trace B: `"what time is it"`
1. Voice (`Ears._loop()` → `FasterWhisperBackend` CPU/int8) or HUD sends `POST /v1/ultron/reply`.
2. `ultron_brain._instant()` → `echo_actions.execute_routed()` → `IntentRouter.route()` (`layer1`, `l1:time_query`, **0 LLM calls**) → `echo_planner.execute_plan()` → formatted local system time in `ToolResult`.

## 4. Unused / Legacy Notes
- OmniRoute port `20128` is skipped when `ECHO_LITE=1` points `ULTRON_PROVIDER=custom` directly to local Ollama `11434`.
- `src/ultron/engine/gemma_cpp.py` is upstream optional code (4 live tests blocked by unconfigured Kaggle weights; unused by ECHO Lite).
- `src/ultron/server/ultron_brain.py:59` still lists upstream `"gemini-3.8-flash"` placeholder (overridden at runtime by `echo_settings.py`).
