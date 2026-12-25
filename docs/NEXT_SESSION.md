# ECHO Lite — Next Session Handoff

Last updated: **2026-12-25** (Milestone 0 baseline revalidation complete)

## 1. Current Verified Checkpoint

- **Repository**: `D:\echo-lite` (`D:\echo` is separate, read-only, untouched at `d4a1d45`)
- **Branch**: `echo-lite-development`
- **Verified base commit**: `59dd457` (confirms `bd85fa8` is an ancestor; M0 documentation commit sits immediately on top of `59dd457`)
- **Isolated runtime config**: `D:\echo-lite-config` (never commit secrets or runtime DBs)
- **Python environment**: `D:\echo-lite\.venv` (`Python 3.12.16`, `uv`-managed)
- **Pre-existing dirty files preserved (not staged in M0)**: `configure-cloud.cmd` (LF/CRLF warning only), `frontend/tsconfig.tsbuildinfo`

## 2. Current Project State

- **Milestone 0 verdict**: **GO for Milestone 1**
- **Hardware / runtime baseline**:
  - Windows 11 (`10.0.26200`), `15,599 MiB` RAM (`2,659–3,064 MiB` free during M0 validation)
  - NVIDIA GeForce RTX 3050 6GB Laptop GPU (driver `591.80`, `6,144 MiB` VRAM, `0 MiB` used / `6,001 MiB` free idle)
  - Ollama `0.40.16` (`ollama ps` empty idle; `qwen3.5:4b` and `qwen2.5-coder:7b` installed)
  - CUDA capabilities: Ollama GPU offload supported; PyTorch CPU-only; CTranslate2 sees 1 CUDA device but `cublas64_12.dll` is absent (Whisper remains CPU/int8)
- **Isolated settings status** (`echo-settings.json`, key presence booleans only):
  - `mode=hybrid`, `browser=chrome`, `voice_id=XrExE9yKIg1WjnnlVkGX` (Matilda), `gemini_model=gemini-3.1-flash-lite`, `gemini_backup_model=gemini-3-flash-preview`, `local_model=qwen3.5:4b`, `gemini_configured=true`, `elevenlabs_configured=true`
- **Automated validation (2026-12-25)**:
  - ECHO / desktop top-level (19 files): **125 passed, 1 skipped, 0 failed** (`16.16 s`)
  - `tests/server`: **530 passed, 0 failed** (`92.85 s`)
  - Remaining top-level + `speech` + `engine` + `security`: **1,546 passed, 176 skipped, 6 failed** (`58.33 s`)
  - Remaining 35 upstream subdirs (non-live/non-hub/non-slow markers): **7,676 passed, 150 skipped, 62 failed, 67 deselected** (`519.96 s`)
  - Frontend Vitest (`frontend`): **32 files, 164 passed, 0 failed** (`4.54 s`)
- **Benchmarks (2026-12-25, 0 LLM calls)**:
  - `open_notepad`: `total=180.179 ms`, `router=0.122 ms`, `exec=149.819 ms`, `verify=0.015 ms`, RSS `44 → 50 MiB`
  - `chrome_youtube_search` (route-only): `total=0.178 ms`, `router=0.092 ms`
  - `arithmetic`: `total=0.235 ms`, `router=0.139 ms`
  - `file_roundtrip`: `total=20.235 ms`, `sha256_match=True`
  - `scripts/echo_benchmark.py -n 10`: 6/6 tools `ok_rate=1.0`, `verified_rate=1.0`, medians `0.002–2.036 ms`, RSS `44–45 MiB`, private `32 MiB`

## 3. Completed Work

- Verified repository state, branch, `bd85fa8` ancestry, and all 5 audit/benchmark docs (`MODULE_MAP.md`, `DEP_AUDIT.md`, `ACCEPTANCE_RESULTS.md`, `RESOURCE_BENCHMARKS.md`, `RAM_PROFILE.md`).
- Audited actual code implementation and cross-module wiring across all 14 architectural areas.
- Re-ran ECHO/desktop tests, `tests/server`, `tests/speech`, `tests/engine`, `tests/security`, remaining non-live upstream subdirectories, and frontend Vitest.
- Re-ran all 4 `benchmarks.run` scenarios and `scripts/echo_benchmark.py -n 10`, plus GPU/RAM/Ollama/CUDA capability snapshots.
- Verified `D:\echo` remained untouched (`d4a1d45`, clean status).
- Updated [ACCEPTANCE_RESULTS.md](file:///d:/echo-lite/docs/ACCEPTANCE_RESULTS.md) with fresh M0 evidence and created this handoff file.

## 4. Outstanding Problems & Gaps

### Architectural Wiring Gaps (implemented & tested, NOT yet live-wired)
1. `src/ultron/server/router.py` (`IntentRouter`) is not imported by `ultron_brain.py` or `echo_actions.py`; live routing still uses regexes inside `echo_actions.handle()`.
2. `src/ultron/server/echo_tools.py` (10 registered Pydantic tools; `BrowserSearchArgs` schema unregistered) is not imported by `ultron_brain.py` or `echo_actions.py`.
3. `src/ultron/server/echo_planner.py`: only `cancel_active()` is wired (`POST /v1/echo/cancel`); `classify_intent`, `split_steps`, `requires_approval`, and `execute_plan` are unused at runtime.
4. `src/ultron/server/echo_memory.py`: not wired at runtime (`D:\echo-lite-config\echo-memory.db` does not exist); live memory/reminders remain on `ultron_safety.db()` (`ultron.db`).
5. `src/ultron/server/echo_context.py`: not wired at runtime; live screen reading calls `echo_actions.observe_window()`.
6. `src/ultron/server/echo_resources.py`: `vram_slot()` and `can_unload_idle()` are not wired into `ultron_brain._local_stream()` or `echo_actions.visual_window()`; `can_admit("local_inference")` / `can_admit("vision")` are duplicated inline.
7. `frontend/src/pages/UltronPage.tsx` does not yet call `/v1/echo/resources`, `/v1/echo/gemini-health`, `/v1/echo/voices`, or `/v1/echo/cancel`.
8. `src/ultron/server/ultron_brain.py:59` still lists upstream placeholder `"gemini-3.8-flash"` in `PROVIDERS["gemini"]` (overridden at runtime by `echo_settings.py`).

### Test / Environment Failures (no ECHO Lite runtime regressions)
- 4 `BLOCKED`: `tests/engine/test_gemma_cpp.py::TestGemmaCppLive` (optional Kaggle weights).
- 50 `BLOCKED`: optional `openjarvis_rust` extension intentionally absent per `AGENTS.md`.
- 2 stale upstream tests (intentional `50e823a` changes): `tests/test_edge_stand_in.py::test_window_lookup_for_edge_looks_for_brave`, `tests/test_vision_mode.py::test_reply_stream_looks_first_then_brain_sees_the_view`.
- 5 Windows host/OS constraints: `cli/test_model_convert.py` (2, symlink privilege), `deploy/test_render_blueprint.py` (2, POSIX script), `install/test_version_history.py` (1, PowerShell shallow clone).
- 7 non-ECHO upstream/timing issues: `learning/routing/test_complexity.py` (2, timeout under load), `learning/test_device_selection.py` (1, expects `torch` absent), `pearl/test_model_converter.py` (2), `bench/test_throughput.py` (1, `0.0 > 0`), `agents/test_manager.py` (1, checkpoint order).

### Live Integration & Owner Tests Pending
- Edge Playwright YouTube click-to-watch timeout (`15 s`).
- ElevenLabs full-WAV synthesis latency (`9.9 s`, misses `< 2.5 s` Class F budget).
- Kokoro `0.9.4` offline benchmark against cached `models--hexgrad--Kokoro-82M` weights.
- Physical owner checks: Matilda female voice playback, `"Hey ECHO, stop listening"` physical mic handle release, transparent circular ECHO orb in taskbar/title bar, barge-in interruption, and 1-hour ambient wake-word test.
- No dedicated local OCR engine installed (uses UIA + opt-in local Qwen vision).

## 5. Exact Next Milestone — Milestone 1: Live Runtime Integration

Scope Milestone 1 cleanly (no large downloads, keep existing architecture):
1. Wire `IntentRouter` → `echo_tools.execute()` → `echo_planner.execute_plan()` into the `ECHO_LITE=1` path in `ultron_brain._instant()` / `echo_actions.handle()`, eliminating duplicate regex/file handlers while preserving all existing verified behaviors.
2. Enforce `echo_resources.vram_slot("llm" | "vision")` and `echo_resources.can_admit(...)` consistently in `_local_stream()` and `visual_window()`.
3. Decide single SQLite persistence path: wire `EchoMemory` (`echo-memory.db`) or unify with `ultron_safety.db()` (`ultron.db`) without losing existing preferences/reminders.
4. Wire `echo_context.ContextStore` + `suggest_next_step()` into active conversation turns (respecting DND and `mic_enabled`).
5. Surface `/v1/echo/resources`, `/v1/echo/gemini-health`, `/v1/echo/voices`, and `/v1/echo/cancel` in `UltronPage.tsx` and rebuild static HUD.
6. Update stale upstream tests (`test_edge_stand_in.py`, `test_vision_mode.py`) to match `50e823a`, investigate Edge YouTube click-to-watch timeout, and benchmark offline Kokoro `0.9.4` (`HF_HUB_OFFLINE=1`).

## 6. Exact Commands to Resume

```powershell
cd D:\echo-lite
git branch --show-current
git status --short
git log --oneline -5

# Verify isolated runtime config status (secret-safe booleans only)
$env:OPENJARVIS_HOME = 'D:\echo-lite-config'
.\.venv\Scripts\python.exe -c "import json; from ultron.server import echo_resources, echo_settings; print(json.dumps(echo_settings.status())); print(json.dumps(echo_resources.snapshot(force_gpu=True)))"

# Re-run ECHO unit & server regression gates
.\.venv\Scripts\python.exe -m pytest -q tests/test_intent_router.py tests/test_echo_tools.py tests/test_echo_planner.py tests/test_echo_resources.py tests/test_echo_settings.py tests/test_echo_actions.py tests/test_echo_context_and_memory.py tests/test_desktop_hud_launch.py tests/test_pilot_mode.py tests/test_ultron_echo.py tests/test_pc_browser_choice.py tests/test_brain_providers.py

# Run benchmarks
.\.venv\Scripts\python.exe -m benchmarks.run --scenario open_notepad
.\.venv\Scripts\python.exe scripts/echo_benchmark.py -n 10

# Frontend tests
Push-Location frontend; npm.cmd test; Pop-Location

# Launch desktop app
.\launch-echo.cmd
```
