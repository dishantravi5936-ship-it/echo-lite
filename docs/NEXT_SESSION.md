# ECHO Lite — Next Session Handoff

Last updated: **2026-12-25** (Milestone 1 core architecture integration complete)

## 1. Current Verified Checkpoint

- **Repository**: `D:\echo-lite` (`D:\echo` is separate, read-only, untouched at `d4a1d45`)
- **Branch**: `echo-lite-development`
- **Base commit**: `915c9fa` (M0 baseline revalidation; M1 commit `M1: Integrate ECHO core routing tools and planner` sits immediately on top of `915c9fa`, not pushed)
- **Isolated runtime config**: `D:\echo-lite-config` (never commit secrets or runtime DBs)
- **Python environment**: `D:\echo-lite\.venv` (`Python 3.12.16`, `uv`-managed)
- **Pre-existing dirty files preserved (not staged)**: `configure-cloud.cmd` (LF/CRLF warning only), `frontend/tsconfig.tsbuildinfo`

## 2. Current Project State

- **Live runtime pipeline integrated**:
  `User input → ultron_brain._instant() → echo_actions.execute_routed() → IntentRouter (Layer 1) → echo_planner.execute_plan() → Guardian (requires_approval + owner_lock + risk gates) → echo_tools.execute() / delegated run_tool → ContextStore + LiveEchoMemory (ultron.db + FTS5) → ToolResult`.
- **Hardware / runtime baseline**:
  - Windows 11 (`10.0.26200`), `15,599 MiB` RAM (`2,885–2,989 MiB` free during M1 benchmarks/live acceptance)
  - NVIDIA GeForce RTX 3050 6GB Laptop GPU (`6,144 MiB` VRAM, `0 MiB` used / `6,001 MiB` free idle, `vram_owner=""`)
  - Ollama `0.40.16` (`qwen3.5:4b` + `qwen2.5-coder:7b` installed, idle)
  - Isolated config: `mode=hybrid`, `browser=chrome`, `voice_id=XrExE9yKIg1WjnnlVkGX` (Matilda), `gemini_model=gemini-3.1-flash-lite`, `gemini_configured=true`, `elevenlabs_configured=true`
- **Verification summary (2026-12-25)**:
  - ECHO & desktop pytest (20 files incl. `test_echo_m1_integration.py`): **136 passed, 1 skipped, 0 failed** (`16.30 s`)
  - Post-honesty-fix targeted pytest (5 files): **32 passed, 0 failed** (`10.05 s`)
  - `tests/server` + `speech` + `security` + `engine` (`-k "not TestGemmaCppLive"`): **1,999 passed, 176 skipped, 4 deselected, 0 failed** (`130.55 s`)
  - Frontend Vitest (`frontend`): **32 files, 164 passed, 0 failed** (`3.29 s`) + Vite production build **PASS** (`1.99 s`, `src/ultron/server/static/`)
  - Live acceptance (A–F): A/B/C/D/F **PASS**, E **PASS** on YouTube (`3.93 s`, 2/2 steps, real Result 1) & **PARTIAL** on fresh Google tab (redirect off `/search`, now reported honestly as `ok=False`).
  - Planner overhead (`n=20`): `median=0.0093 ms`, `avg=0.0235 ms`, `p95=0.0268 ms`.

## 3. Completed Work in M1

- Wired `IntentRouter` into live `echo_actions.execute_routed()` / `ultron_brain._instant()` with `"what time is it"`, `"stop the current task"`, `"first result"`, `delete_guard`, and safety-guarded read-only Layer-2 fallback.
- Connected `echo_tools` (18 Pydantic `extra="forbid"` tools) with `workspace_scope()`, Guardian `owner_lock` + `risk` gates, overwrite refusal on `write_file`, and browser/cancel/delete-guard tools.
- Wired `echo_planner.execute_plan()` for bounded ≤ 5-step execution, approval enforcement across all 8 required categories, cancellation, timeout, `active_task`/`last_task` tracking, and honest partial/failed status reporting.
- Integrated `echo_resources.can_admit("local_inference")` into `ultron_brain._local_memory_message()` and `echo_resources.vram_slot("llm" | "vision")` into `_local_stream()` and `visual_window()`.
- Connected `LiveEchoMemory` directly to `ultron_safety.DB_PATH` (`ultron.db`) using non-conflicting `echo_*` tables + SQLite **FTS5**, preserving existing `memory`/`reminders` rows verbatim, plus `GET /v1/echo/memory` and `DELETE /v1/echo/memory/{kind}/{item_id}`.
- Connected `ContextStore` into browser search/results and `observe_window()`.
- Connected HUD (`frontend/src/pages/UltronPage.tsx`) to `/v1/echo/resources`, `/v1/echo/gemini-health`, `/v1/echo/voices?gender=female`, `/v1/echo/cancel`, `mic_enabled`, `dnd`, `speaking_enabled`, active provider/model, and live task progress; rebuilt static HUD.
- Added [test_echo_m1_integration.py](file:///d:/echo-lite/tests/test_echo_m1_integration.py) covering all 12 required M1 integration categories.

## 4. Outstanding Problems & Remaining Gaps

- **Not yet migrated into `echo_tools._REGISTRY`**: `open_app`, `remember`, `set_reminder`, `list_reminders`, `recall`, `observe_window`, `visual_window`, `click_control`, `write_ai_intro`, `write_draft`, `save_draft` (currently wrapped in `ToolResult` via `echo_actions._execute_tool_call`).
- **Google automated search redirect**: fresh Google `/search` in Playwright Chrome redirected off `/search` (no anti-bot bypass attempted; ECHO now reports `ok=False` honestly). Consider DuckDuckGo/YouTube fallback only with owner approval.
- **Edge YouTube click-to-watch timeout (`15 s`)**: still open from prior sprint.
- **TTS latency**: ElevenLabs full-WAV synthesis (`9.9 s`) misses `< 2.5 s` Class F budget; offline `kokoro 0.9.4` load benchmark against cached `models--hexgrad--Kokoro-82M` weights pending.
- **Stale upstream / blocked tests (unchanged)**: 4 `TestGemmaCppLive`, 50 `openjarvis_rust`, 2 stale upstream tests (`test_edge_stand_in.py`, `test_vision_mode.py`), 5 Windows OS constraints, 7 non-ECHO upstream/timing issues.
- **Minor upstream leftover**: `ultron_brain.py:59` lists `"gemini-3.8-flash"` placeholder (overridden at runtime by `echo_settings.py`).
- **Owner physical checks pending**: Matilda audible voice playback, `"Hey ECHO, stop listening"` physical mic handle release, transparent circular ECHO orb taskbar/title-bar appearance, updated Settings drawer visual walkthrough, barge-in interruption, and 1-hour ambient wake-word test.

## 5. Exact Next Milestone — Milestone 2: Voice Latency, Browser Reliability & Physical Qualification

1. Benchmark offline `kokoro 0.9.4` (`HF_HUB_OFFLINE=1`, cached `models--hexgrad--Kokoro-82M`) and implement sentence-chunked streaming playback for ElevenLabs / Kokoro to hit `< 2.5 s` cloud / `< 1 s` local TTFA.
2. Debug and fix Edge Playwright YouTube click-to-watch `15 s` timeout without bypassing any consent/anti-bot gate.
3. Promote remaining `open_app`, `remember`, `set_reminder`, and `observe_window` wrappers directly into `echo_tools._REGISTRY` with Pydantic schemas and post-condition verification.
4. Align `test_edge_stand_in.py` and `test_vision_mode.py` to match the intentional `50e823a` contracts, and replace the unused `"gemini-3.8-flash"` placeholder in `ultron_brain.py:59`.
5. Run owner-supervised physical desktop acceptance (Matilda audio, mic release, HUD Settings drawer, barge-in, 1-hour ambient wake word).

## 6. Exact Commands to Resume

```powershell
cd D:\echo-lite
git branch --show-current
git status --short
git log --oneline -5

# Run ECHO M1 & desktop test suites
.\.venv\Scripts\python.exe -m pytest -q tests/test_echo_m1_integration.py tests/test_intent_router.py tests/test_echo_tools.py tests/test_echo_planner.py tests/test_echo_resources.py tests/test_echo_settings.py tests/test_echo_actions.py tests/test_echo_context_and_memory.py tests/test_desktop_hud_launch.py tests/test_pilot_mode.py tests/test_ultron_echo.py tests/test_pc_browser_choice.py tests/test_brain_providers.py

# Run benchmarks
.\.venv\Scripts\python.exe -m benchmarks.run --scenario open_notepad
.\.venv\Scripts\python.exe scripts/echo_benchmark.py -n 10

# Frontend tests & static HUD build
Push-Location frontend; npm.cmd test; npm.cmd run build; Pop-Location

# Launch ECHO Lite
.\launch-echo.cmd
```
