# ECHO Lite — Next Session Handoff

Last updated: **2026-12-25** (Milestone 2 complete)

## 1. Current Verified Checkpoint

- **Repository**: `D:\echo-lite` (`D:\echo` is separate, read-only, untouched at `d4a1d45`)
- **Branch**: `echo-lite-development`
- **Base commit**: `c99fef8` (M1 core integration); M2 commits `39e3524` + follow-up `M2: voice performance and browser reliability` sit on top (not pushed)
- **Isolated runtime config**: `D:\echo-lite-config` (never commit secrets or runtime DBs)
- **Pre-existing dirty files preserved (not staged)**: `configure-cloud.cmd` (LF/CRLF warning only), `frontend/tsconfig.tsbuildinfo`

## 2. Completed Work in M2

- **TTS benchmark ([TTS_BENCH.md](file:///d:/echo-lite/docs/TTS_BENCH.md))**:
  - **Windows SAPI** offline: cold `791.3 ms`; warm median short `73.6 ms`, medium `92.2 ms`, long `147.4 ms` (`< 1 s` PASS).
  - **ElevenLabs Matilda** (`XrExE9yKIg1WjnnlVkGX`, `eleven_flash_v2_5`): added true chunked PCM streaming (`synthesize_stream()` + `POST /v1/ultron/speak/stream`), dropping long TTFA from `11,270.5 ms` → **`523.6 ms`** (**21.5× faster**), medium `1,228.5 ms`, short `1,421.4 ms` (`< 2.5 s` PASS across all 3!).
  - **Kokoro 0.9.4**: **BLOCKED** offline (only `config.json` + 0-byte `.incomplete` blob in `C:\Users\Admin\.cache\huggingface\hub\models--hexgrad--Kokoro-82M`; no download performed).
- **Authoritative speech session (`src/ultron/speech/session.py`)**: `SpeechSessionManager` + `split_sentences()`, abort hooks closing active HTTP streams on interrupt, wired into `/v1/echo/stop`, `/v1/echo/cancel`, `/v1/ultron/speak`, `/v1/ultron/speak/stream`, and desktop `Mouth` (`sd.RawOutputStream`). Cancellation latency (`n=50`): **`p50=0.002 ms`, `p95=0.006 ms`, `worst=0.013 ms`**.
- **HUD DND / muted speech leak fix**: `UltronPage.tsx` now handles HTTP 204 (`'muted'`) without decoding an empty blob or falling back to `playBrowser()`.
- **Chrome & Edge live reliability**: diagnosed Edge 15 s YouTube click-to-watch timeout root cause (YouTube SPA `history.pushState` never fired Playwright's default `load` event!). Fixed via `wait_for_function` matching `location.pathname === '/watch'` and `v=<expected_v>` + `scroll_into_view_if_needed()`. Added `identity` (browser/profile/tab), `back`, `forward`, `reload`, and `page_info`. **Live-verified 14/14 checks on BOTH Chrome and Edge** (incl. tab switching & recovery).
- **Typed tool registry (`echo_tools.py`)**: expanded from 18 → **25 tools** (migrated `open_app`, `remember`, `set_reminder`, `list_reminders`, `recall`, `observe_window`, `browser_nav`) with Pydantic `extra="forbid"`, Guardian shell/secret gates, and `ToolResult`.
- **Single Gemini config source**: defined `echo_settings.DEFAULT_GEMINI_MODEL = "gemini-3.1-flash-lite"`, removed `"gemini-3.8-flash"` placeholder from `ultron_brain.py`. Live health HTTP 200 (`639 ms`).
- **Stale upstream tests aligned**: updated `test_edge_stand_in.py` and `test_vision_mode.py` to match the intentional `50e823a` contracts.
- **Verification**: 23 ECHO/M2/aligned suites **153 passed, 1 skipped** (`9.76 s`); `server + speech + security + non-gemma engine` **1,999 passed, 176 skipped, 4 deselected** (`153.02 s`); Frontend Vitest **164 passed** (`7.34 s`); Vite build **PASS** (`1.82 s`).

## 3. Remaining Limitations & Owner Checks

- **Kokoro 0.9.4 offline weights**: missing (`0`-byte `.incomplete` blob). Owner must authorize ~327 MB download if offline neural TTS beyond Windows SAPI is desired.
- **Edge YouTube pre-roll ad playback**: click-to-watch & URL/title verify pass cleanly, and ECHO honestly reports `"Playback is not verified"` while a pre-roll ad is playing.
- **Google fresh-tab `/search` redirect**: automated fresh Google tab redirected off `/search`; ECHO reports `ok=False` honestly (no anti-bot bypass attempted).
- **Remaining non-registry wrappers**: `visual_window`, `click_control`, `write_ai_intro`, `write_draft`, `save_draft`.
- **Owner physical checks (`OWNER TEST REQUIRED`)**:
  - [ ] Matilda voice is audible (Hybrid preview & spoken public answer).
  - [ ] Kokoro voice is audible (**BLOCKED** until owner approves downloading ~327 MB `Kokoro-82M` weights).
  - [ ] Hey ECHO wake word activates.
  - [ ] Stop listening releases the microphone.
  - [ ] DND prevents interruptions.
  - [ ] Speaking can be switched off.
  - [ ] Speech interruption works during playback.
  - [ ] Settings persist after restart.
- **Optional blocked tests (unchanged)**: 4 `TestGemmaCppLive` (Kaggle weights), 50 `openjarvis_rust` (optional Rust extension absent per `AGENTS.md`).

## 4. Recommended Next Milestone — Milestone 3: Physical Qualification & Polish

1. Owner-supervised physical acceptance checklist (Matilda PCM streaming audio, barge-in cutoff, physical mic handle release, taskbar orb, Settings drawer walkthrough, 1-hour ambient wake word).
2. Decide whether to download cached `Kokoro-82M` weights (~327 MB) or keep Windows SAPI + ElevenLabs streaming as the permanent dual-stack.
3. Optional: migrate remaining 5 wrappers (`visual_window`, `click_control`, `write_ai_intro`, `write_draft`, `save_draft`) into `echo_tools._REGISTRY` and inspect whether `openwakeword` should replace or stay secondary to `tiny.en` wake bursts.
4. Prepare clean owner-approved release notes and optional GitHub push decision.

## 5. Resume Commands

```powershell
cd D:\echo-lite
git branch --show-current
git status --short
git log --oneline -5

# Run ECHO M2 test suites
.\.venv\Scripts\python.exe -m pytest -q tests/test_echo_m2.py tests/test_echo_m1_integration.py tests/test_intent_router.py tests/test_echo_tools.py tests/test_echo_planner.py tests/test_echo_resources.py tests/test_echo_settings.py tests/test_echo_actions.py tests/test_echo_context_and_memory.py tests/test_desktop_hud_launch.py tests/test_pilot_mode.py tests/test_ultron_echo.py tests/test_pc_browser_choice.py tests/test_brain_providers.py tests/test_edge_stand_in.py tests/test_vision_mode.py

# Frontend tests & static HUD build
Push-Location frontend; npm.cmd test; npm.cmd run build; Pop-Location

# Launch ECHO Lite
.\launch-echo.cmd
```
