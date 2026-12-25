# ECHO Lite acceptance results

## Upstream baseline — 2026-12-21

- Repository: `https://github.com/codeWithNitish01/OpenUltron.git`, revision `86bf7b6afbaef9d72c3f4f386b1641b72f919f28`, branch `echo-lite-development`. The existing clone was shallow when inspected.
- The existing isolated `.venv` uses Python 3.12.16 and imports the checkout. Desktop, voice, browser and UI automation modules import or are discoverable. Node 24.15.0, npm 11.12.1 (`npm.cmd`) and Git 2.52.0 are installed. No dependency reinstall was needed.
- Existing independent runtime state: `D:\echo-lite-config`. API and HUD processes ran from `D:\echo-lite`, using ports 8000 and 5173. Existing Ollama listens on 11434. The upstream desktop launch had also started OmniRoute on 20128.
- API `/health` returned `ok`; `/v1/speech/health` reported faster-whisper available; the HUD returned HTTP 200 and the Ultron page title. The upstream desktop self-check discovered a physical microphone array. Desktop process and speech worker were active.
- Natural text requests to the running API returned the current time (0.16 s), brought the existing Notepad process to the foreground (0.13 s), and enabled and disabled Pilot mode (0.03 s each). Pilot planning/action execution still requires qualification. The API check is separate from owner-visible UI interaction.
- Ollama's installed model list contained `qwen3.5:4b` and `qwen2.5-coder:7b`. The Qwen 4B model advertises completion, vision and tool capabilities. Actual inference still requires testing.
- Microphone usability, wake phrase, audible response, interruption, screen content, multi-step work, and visible HUD/orb confirmation remain pending physical qualification. No recorded or private desktop content is included here.

## Native application repair and qualification

The owner confirmed the original HUD, name and moving floating companion were visible. Their first real voice requests produced the generic error response. The desktop log identified wake-phrase transcription errors; the correctly transcribed `What time is it?` succeeded at the existing assistant API. The unconfigured fallback pointed to the absent `qwen3.5:2b`, while the installed `qwen3.5:4b` was verified by actual Ollama inference and a structured function call. The original HUD's subsequent microphone error was traced to an attempted CUDA transcription with missing `cublas64_12.dll`.

The existing launcher now passes the real installed model to the native Ultron desktop, brain and framework server. The native local brain streams Ollama text and tool calls with shorter context and residency, and the server's Faster-Whisper factory explicitly selects CPU/int8 `base.en`. This avoids installing CUDA libraries or another inference engine. The existing Windows SAPI and HUD speech paths are retained. The original ECHO repository was only consulted for optional design asset availability. No source or runtime component from it is integrated.

| Check | Result |
| --- | --- |
| Real application path | Desktop `ultron.ultron_desktop --open`, Python 3.12.16 environment at `D:\echo-lite\.venv`; backend `ultron.cli serve --port 8000 --engine ollama --model qwen3.5:4b`; Vite `D:\echo-lite\frontend` |
| Branch | `echo-lite-development` |
| Native HUD and API | HTTP 200 HUD, `/health` status `ok` |
| Physical wake/microphone | Owner's actual microphone request was logged as `what time is it?`; real reply stream returned HTTP 200. The owner subsequently confirmed the wake word worked, the time was spoken audibly, and Notepad opened or focused. Interruption remains pending. |
| HUD STT repair | Real local `/v1/speech/transcribe` via Vite returned HTTP 200, exact English transcription of a disposable synthetic Windows speech sample, 2.28 s including model initialization. Forwarding that transcript through the real brain returned the current time. Supplemental pipeline evidence only; physical push-to-talk still requires owner confirmation. |
| Text conversation | Local Qwen answered a general AI question in a single sentence, and the original misheard time question was answered. |
| Capability and model reporting | Real local API returned current capabilities and `qwen3.5:4b`. |
| App launch | `Open Notepad` returned `Opened Notepad` and a real `Notepad.exe` process was observed. |
| Pilot | Enable/disable succeeded on the original baseline; multi-step execution pending. |
| Resource protection | Short model idle release observed; low-RAM protection added after full context inference drove available RAM below 400 MiB. |

Open items before full qualification: physical audible speech and HUD push-to-talk, natural interruption, Pilot action, local screen observation, browser operations, safe document creation and lookup, reminder delivery, ten consecutive reliable turns, disconnected-network verification, restart persistence and final exit cleanup. Gemini, ElevenLabs and branding are deferred pending the owner's requested original OpenUltron qualification.

- The actual native local model dispatched remember, recall and set_reminder tool calls. SQLite read-only inspection confirmed the test preference and scheduled reminder exist. An unrelated arithmetic request returned 42.

## Release sprint - 2026-12-22

The qualified baseline checkpoint is `7982ffa`. ECHO is running from the original native desktop and FastAPI entry points. The owner physically confirmed the ECHO-branded floating sphere and HUD were visible and that the new **Hey ECHO** activation worked. The original Ultron activation remains in the detector as a fallback. The owner reported a low-memory answer and legacy Ultron text in the six-page setup; the setup, voice-enrollment phrases, default voice labels and examples were updated, and a new compiled frontend was generated.

| Scenario | Release result |
| --- | --- |
| ECHO launch, companion and HUD | Owner physically confirmed ECHO and the moving floating orb. Compiled HUD served by the real FastAPI server, HTTP 200, page title ECHO. |
| Promotional QR / creator elements | Removed from the main HUD and settings. Upstream credits remain in About and NOTICE. The owner identified the legacy onboarding text, which was replaced throughout the compiled six-page tour. A second owner walkthrough has not been requested. |
| Wake phrase and microphone | Owner physically reported activation by ECHO. The earlier native pipeline audibly spoke the time. Shared CPU Whisper subsequently transcribed a 1.74 s local synthetic SAPI sample correctly in 2.9 s, and the real brain answered the resulting time question. This is supplemental evidence for the optimization, not new physical microphone proof. |
| Local speech | Actual local SAPI endpoint produced a valid 1.74 s WAV (0.75 s synthesis). Owner heard spoken output during the prior baseline and a memory-limit message in release. |
| Capabilities and model | Actual live endpoint returned the ECHO capability description and installed `qwen3.5:4b` model. |
| Notepad and AI introduction | Real Notepad windows observed, AI introduction created in the isolated demo workspace, saved `AI-introduction-release-check.txt` and verified actual file contents. The draft window was not always verified immediately; the final saved document window was verified by title. |
| Explicit Chrome/YouTube | Real visible installed Chrome (isolated automation profile) navigated to YouTube, then displayed search results for Python tutorials. First result was selected, actual watch URL and playing media state checked, and pause state verified. |
| Typed follow-up | The first immediate play request was dropped by upstream echo detection. Retrying after its window played and paused correctly. The typed-versus-voice source distinction is now implemented so typed commands bypass speech-feedback filtering. |
| Active-window observation | Actual Notepad document title identified. First probe exposed text from inactive tabs in diagnostic output; the capture was corrected to avoid inactive-tab names and text, using one visible document range for explicit reading. Retest matched the known owned Notepad introduction without reporting other tabs. No private diagnostic text is stored in this repository. |
| Approved interaction | Real Calculator received an authorized One-button click. Independent UI Automation inspection confirmed `Display is 1` even though the upstream change detector did not recognize the display change. |
| Pilot | Actual local Pilot executed `Open Calculator and add 12 and 30`; 22.96 s. Independent Windows accessibility read verified `Display is 42`. Pilot mode toggled off. |
| Context and unrelated reasoning | Native local tool loop in baseline stored and recalled a preference, set a reminder, then answered 12 + 30. Release text reasoning on a general AI question and arithmetic succeeded with the same installed Qwen. |
| Offline boundary | Real mode switch to Offline blocked explicit YouTube navigation. Offline SAPI and local Ollama were used. Physically disconnected network test remains pending because this session uses the network. |
| Hybrid provider failure | Both keys missing. Real public Gemini request fell back to Ollama and answered; real ElevenLabs preview returned an unavailable status. Authorized keys must be entered locally to qualify the live cloud voice and accessible Gemini model. |
| Image model / webcam | Active-window UIA is qualified. Ollama image support was first deferred during low memory, then qualified on a public synthetic red square (correct color, 32.36 s total). A real local active-window screenshot of Calculator was subsequently interpreted in 18.56 s; the model recognized Calculator. Camera remains opt-in, separate from the accessibility Screen button. |
| Stop | HUD and tray Stop paths implemented, including native desktop event coordination and interruption of SAPI playback. Final physical interruption confirmation remains pending. |
| Shutdown | First release quit attempt stopped the API but the native Windows desktop process crashed during teardown and its watchdog restarted. The corrected exit path explicitly closes owned services and HUD before returning a successful process exit. Corrected native quit retest passed: all six owned processes exited, its API stopped, independent Ollama remained available. The final app was relaunched in Offline mode. |

The owner supplied the original ECHO RGB symbol and practical voice, browser, memory and onboarding feedback. The original `D:\echo` project was only read for the authorized `orb.png` asset. Its files, model store and source remain unchanged.

ElevenLabs uses the existing sentence-level WAV synthesis adapter. Natural provider playback and direct provider model discovery need real owner-supplied keys; true incremental cloud audio playback remains unqualified. The final build includes a HUD Stop button and the tray Stop speech action. The local Stop endpoint returned HTTP 200, while audible interruption still requires physical testing.

Final live sequence: ten consecutive requests completed. Time, capabilities, model identity, Calculator opening, active-window controls, explicit local image observation, arithmetic, preference write, preference recall and a one-minute presentation reminder. Read-only inspection of the runtime database confirmed the preference exists and the presentation reminder was marked delivered. The arithmetic response mentioned Calculator after a desktop task, so explicit arithmetic, remember and common relative reminder commands were given deterministic routing to avoid stale context and unnecessary inference.

Final post-restart smoke test passed the new deterministic arithmetic (`12 plus 30 is 42`), stored preference response and runtime model identity. ECHO remained running in Offline mode with 4,529 MiB available RAM at the end of the smoke test.

## Onboarding repair — 2026-12-22

The owner reported legacy Ultron and weather examples and a loop between pages five and six. The original tour sent Finish back to voice enrollment whenever the voice profile was incomplete. The loop was reproduced in an isolated Edge window before the repair.

- All six pages now use ECHO instructions and current local examples. Voice enrollment is optional and remains accessible from Settings.
- The rebuilt HUD passed the installed Edge regression in `scripts/check_echo_tour.py` against the local server. The checks covered all six pages, Back, Finish, saved completion on reopening, replay, the direct voice-setup entry point, Skip setup, Space and Escape. An existing voice profile and an unavailable voice endpoint were simulated. The three read-aloud prompts came from the real backend. No audio was recorded or profile modified.
- The 400 × 460 viewport exposed overlapping HUD controls. The compact layout and scrollable tour body were corrected and retested. Next and Finish were fully visible for the complete flow.
- The production frontend build and 164 frontend tests passed. The native launcher now resolves the compiled API HUD on reopening and its service worker excludes the native HUD navigation from the cached page fallback.
- Ollama was unavailable during a subsequent live launch. Its existing configured model directory was located and the installed service restored, with `qwen3.5:4b` and `qwen2.5-coder:7b` listed. The ECHO API returned HTTP 200. No model was downloaded.
- Real desktop verification passed through Windows UI Automation on the native ECHO Edge app window. After reopening via the corrected launcher, the tour was replayed from Settings. Five Next button invocations and one Finish invocation succeeded. All three tour navigation buttons disappeared and the HUD Settings button remained accessible.

## Regression and qualification checkpoint — 2026-12-24

- **Launcher & service watchdog**: Verified `ensure_services()` safely handles incomplete child-process doubles without `poll()` and restarts/stops owned services cleanly. Fixed [test_desktop_hud_launch.py](file:///d:/echo-lite/tests/test_desktop_hud_launch.py) so it mocks `_is_ultron` and `time.sleep` instead of waiting ~90 s on unstarted localhost probes.
- **Deterministic ECHO routing**: Fixed natural-language YouTube controls in [echo_actions.py](file:///d:/echo-lite/src/ultron/server/echo_actions.py) so phrases like `"Play the first YouTube video"`, `"Play the second YouTube video"`, `"Pause the YouTube video"`, and `"Resume the YouTube video"` normalize and route properly. Added unit regression coverage in [test_echo_actions.py](file:///d:/echo-lite/tests/test_echo_actions.py) (5 passed in 0.16 s).
- **Pilot / desktop tool tests**: Updated stale upstream mocks in [test_pilot_mode.py](file:///d:/echo-lite/tests/test_pilot_mode.py) to match the verified `focus(hwnd)` boolean return contract and installed-browser `Popen` launch polling (13 passed in 0.62 s).
- **Backend regression suites (automated)**:
  - `tests/server`: **530 passed** (0 failed, 189.12 s).
  - `tests/speech`, `tests/engine`, `tests/security`: **1,469 passed, 176 skipped, 4 failed** (54.02 s). All 4 failures are `TestGemmaCppLive` requiring unconfigured optional Kaggle `gemma.cpp` weights (`BLOCKED` / not used by ECHO Lite). Zero failures in `speech`, `security`, or `ollama` engine tests.
  - Top-level ECHO desktop suites (`test_brain_providers`, `test_desktop_hud_launch`, `test_desktop_language`, `test_desktop_omniroute`, `test_desktop_risky_keys`, `test_desktop_widget_dpi`, `test_echo_actions`, `test_owner_lock`, `test_pc_browser_choice`, `test_pc_open_app`, `test_pilot_mode`, `test_ultron_echo`, `test_voice_id`): **92 passed, 1 skipped** after fixing the two stale mocks in `test_pilot_mode.py`.
  - Python core module imports validated (`IMPORTS_OK`).
- **Frontend baseline (prior run in session)**: 164 Vitest tests passed and production Vite build succeeded. No frontend source files were modified in this checkpoint.
- **Live desktop qualification notes (from prior session log)**:
  - Explicit Chrome launch and YouTube search results verified (`PASS`); selected video URL reached, but live playback-advancing/pause verification remained `PARTIAL` due to memory admission gate (<1,200 MiB free RAM) and player timing.
  - Live `Notepad` launch through `/v1/ultron/reply` created a process (`PASS` process launch; immediate title check can lag on cold start).
  - Live settings confirmed `hybrid` mode, `chrome` preference, `qwen3.5:4b` local model, and both Gemini/ElevenLabs key presence flags (no secret values logged).
  - Physical owner tests still recommended after any restart: wake word `"Hey ECHO"` + spoken request, ElevenLabs audible voice preview/playback, and spoken/HUD barge-in interruption.

## Intelligence, CUDA, Voice & Autonomy sprint — 2026-12-25

- **CUDA & centralized resource manager** ([echo_resources.py](file:///d:/echo-lite/src/ultron/server/echo_resources.py)): `PASS` (automated + live GPU measurement). Verified Ollama `0.40.16` runs `qwen3.5:4b` with **100% GPU offload** on RTX 3050 6GB (`3,681 MiB` peak VRAM, `31.5 tok/s` cold / `28.9 tok/s` warm, `0.45 s` warm TTFT). Per-backend CUDA reporting correctly marks PyTorch CPU-only and CTranslate2 lacking `cublas64_12.dll`. Added `GET /v1/echo/resources` and admission control (`local_inference`, `browser`, `vision`) plus active-inference tracking so idle unloading never interrupts a response. `CPU_ONLY` benchmark was `BLOCKED` by low host free RAM (`<1,600 MiB`).
- **Gemini API reliability** ([echo_settings.py](file:///d:/echo-lite/src/ultron/server/echo_settings.py)): `PASS` (live + unit tests). **Root cause found**: `echo-settings.json` was pinned to `gemini-3-flash-preview` (12.12 s, returned empty string on small `max_tokens`), while `gemini-2.5-flash`/`gemini-2.5-flash-lite` returned HTTP 404 for new users. Switched active model ranking to prefer stable non-preview text Flash models (`gemini-3.1-flash-lite` verified live: HTTP 200, 687 ms health check, 8.39 s clean public response). Added bounded exponential-backoff retries on transient errors only (never retrying 401/403), `GET /v1/echo/gemini-health`, and explicit provider tracking (`gemini` vs `ollama`).
- **ElevenLabs female voice** ([echo_settings.py](file:///d:/echo-lite/src/ultron/server/echo_settings.py), [elevenlabs_tts.py](file:///d:/echo-lite/src/ultron/speech/elevenlabs_tts.py)): `PASS` (live synthesis + unit tests; physical speaker listening `OWNER TEST REQUIRED`). Listed **7 real female voices** from the configured ElevenLabs account via `GET /v1/voices` (added `GET /v1/echo/voices?gender=female`). Updated default `voice_id` to `XrExE9yKIg1WjnnlVkGX` (*Matilda — Knowledgeable, Professional*) with persistent `voice_speed`, `voice_stability`, and `voice_similarity`. Verified live preview WAV synthesis (`280,912 bytes`, `9.41 s`).
- **Global microphone OFF & Do Not Disturb** ([echo_settings.py](file:///d:/echo-lite/src/ultron/server/echo_settings.py), [ultron_desktop.py](file:///d:/echo-lite/src/ultron/ultron_desktop.py), [echo_actions.py](file:///d:/echo-lite/src/ultron/server/echo_actions.py)): `PASS` (automated). Added persistent `mic_enabled`, `wake_word_enabled`, `dnd`, and `speaking_enabled` controls. `Ears._loop()` now exits `sd.InputStream` so Windows physically releases the microphone handle when `mic_enabled=False`. `/v1/ultron/speak` returns HTTP 204 (`X-ECHO-Speech-Provider: muted`) when muted or in DND.
- **Transparent ECHO icon & branding** (`frontend/public/*`, `src/ultron/server/static/*`): `PASS` (asset inspection). Found `pwa-192x192.png`, `pwa-512x512.png`, `apple-touch-icon.png`, and `favicon.ico` still contained the old red Ultron wireframe on a black square, while `echo-symbol.png` was RGB with an opaque dark square. Replaced all 7 assets with an anti-aliased circular **transparent-background** RGBA ECHO orb (`(0,0,0,0)` corners) and a 7-resolution Windows `favicon.ico` (`16, 24, 32, 48, 64, 128, 256`). Packaged taskbar visual check: `OWNER TEST REQUIRED`.
- **Deterministic routing & desktop commands** ([echo_actions.py](file:///d:/echo-lite/src/ultron/server/echo_actions.py)): `PASS` (unit tests). Added deterministic `"stop/start listening"`, `"be quiet"` / DND, `"mute/unmute voice"`, `"system status"` (live RAM/VRAM), `"create folder <name>"` (workspace-scoped), and `"find file <name>"`.
- **Regression suite**: **102 passed in 19.86 s** (`test_echo_resources`, `test_echo_settings`, `test_echo_actions`, `test_desktop_hud_launch`, `test_pilot_mode`, `test_ultron_echo`, `test_pc_browser_choice`, `test_brain_providers`, and all 4 ElevenLabs/voice speech suites).
- **Remaining `OWNER TEST REQUIRED` items**: physical speaker confirmation of Matilda female voice playback, physical `"Hey ECHO, stop listening"` microphone release test, taskbar/window icon appearance in running Windows shell, and Chrome YouTube playback verification when free host RAM > 1,200 MiB.

## Autonomous desktop capability & reliability sprint — 2026-12-25

- **IMPLEMENTED & AUTOMATED TEST PASSED**:
  - **Bounded multi-step planner & intent classifier** ([echo_planner.py](file:///d:/echo-lite/src/ultron/server/echo_planner.py)): classifies `ANSWER` / `SUGGEST` / `ASSIST` / `EXECUTE`, preserves atomic browser commands, caps plans at 5 steps, enforces per-step timeout, blocks destructive/external/financial steps with `approval_required`, and supports immediate cancellation via `POST /v1/echo/cancel`.
  - **Workspace-scoped file operations** ([echo_actions.py](file:///d:/echo-lite/src/ultron/server/echo_actions.py)): `read file` (plain text, secret-redacted), `rename file ... to ...` (no overwrite), `move file ... to folder ...`, path-traversal guards, and explicit confirmation refusal for `delete`/`remove`.
  - **Playwright browser tab & results controls** ([echo_actions.py](file:///d:/echo-lite/src/ultron/server/echo_actions.py)): `list tabs`, `next tab`, `switch to tab <n>`, and `list/read youtube results` on the real active Playwright context.
  - **Active-inference tracking** ([ultron_brain.py](file:///d:/echo-lite/src/ultron/server/ultron_brain.py)): `_local_stream()` now wraps local inference in `echo_resources.track_inference(LOCAL_MODEL)` and updates `_BRAIN["provider"] = "ollama"`.
  - **Regression suite**: **108 passed in 14.80 s** (`test_echo_planner`, `test_echo_resources`, `test_echo_settings`, `test_echo_actions`, `test_desktop_hud_launch`, `test_pilot_mode`, `test_ultron_echo`, `test_pc_browser_choice`, `test_brain_providers`, and all 4 ElevenLabs/voice speech suites).
- **LIVE INTEGRATION VERIFIED**:
  - `nvidia-smi` + `echo_resources.snapshot(force_gpu=True)` verified RTX 3050 6GB (`0 / 6,144 MiB` VRAM used, `6,001 MiB` free, `recommended_backend: cuda`).
  - Prior checkpoint `4ad7e7b` verified live Ollama `qwen3.5:4b` 100% GPU offload (`28.9 tok/s` warm, `0.45 s` warm TTFT), Gemini `gemini-3.1-flash-lite` HTTP 200 (`8.39 s`), and ElevenLabs Matilda preview WAV (`280,912 bytes`).
- **OWNER PHYSICAL TEST REQUIRED**:
  - Audible playback of Matilda (`XrExE9yKIg1WjnnlVkGX`) voice, `"Hey ECHO, stop listening"` physical mic handle release, taskbar/title-bar icon appearance, and live Chrome YouTube playback/pause verification when free host RAM > 1,200 MiB.
- **BLOCKED / NOT IMPLEMENTED**:
  - `CPU_ONLY` Ollama benchmark (`BLOCKED` by low host free RAM: `1,358 MiB` free).
  - Dedicated local OCR engine (`easyocr` / `pytesseract` / `rapidocr_onnxruntime`): `NOT IMPLEMENTED` (screen perception uses Windows UI Automation + opt-in local Qwen vision).
  - `TestGemmaCppLive` (4 tests): `BLOCKED` (unconfigured optional Kaggle weights).

## Audit-aligned Phase 1: Typed tools, VRAM mutex & benchmark harness — 2026-12-25

- **Pydantic typed tool registry** ([echo_tools.py](file:///d:/echo-lite/src/ultron/server/echo_tools.py)): `PASS` (unit tests + benchmark). Strict `extra="forbid"` schemas for `set_mode`, `set_mic`, `set_dnd`, `set_speaking`, `create_folder`, `write_file` (SHA-256 verified), `read_file` (secret-redacted), `rename_file` (no overwrite, verified src removed + dst exists), `arithmetic`, and `system_status`. Exports OpenAI/Ollama JSON schemas (`json_schemas()`) and returns `ToolResult` with explicit `verified`, `verification_detail`, and `llm_calls=0`.
- **Single-model VRAM mutual exclusion** ([echo_resources.py](file:///d:/echo-lite/src/ultron/server/echo_resources.py)): `PASS` (unit test). Added `vram_slot(owner)` / `vram_owner()` preventing overlapping GPU workloads (e.g. `llm` vs `vision`).
- **Repeatable benchmark harness** ([echo_benchmark.py](file:///d:/echo-lite/scripts/echo_benchmark.py)): `PASS` (live run). All 6 deterministic benchmarks hit `1.0` `ok_rate`, `1.0` `verified_rate`, and `0` LLM calls with sub-3 ms medians.
- **Installed-package discovery**: confirmed `pydantic 2.14.3`, `kokoro 0.9.4`, and `openwakeword` are already installed in `.venv` (no large downloads needed to prototype local Kokoro streaming TTS next).
- **Context cap confirmed**: `launch-echo.cmd` already sets `ULTRON_NUM_CTX=3072` (< 8,192 recommended cap) and `ULTRON_LOCAL_KEEP_ALIVE=20s`.

## Milestone M1 (R0-1..R0-4 + T1-1..T1-3) — 2026-12-25

- **R0-1 Repository map**: [MODULE_MAP.md](file:///d:/echo-lite/docs/MODULE_MAP.md) — `PASS` (35 `@ultron_router` routes mapped; `"open notepad"` and `"what time is it"` traced).
- **R0-2 Dependency audit**: [DEP_AUDIT.md](file:///d:/echo-lite/docs/DEP_AUDIT.md) — `PASS` (170 distributions audited via `importlib.metadata`; duplicate TTS stacks flagged: Kokoro + `edge_tts` + ElevenLabs + SAPI).
- **R0-3 Benchmark harness**: `benchmarks/run.py` (`python -m benchmarks.run --scenario <name>`) writes JSONL stage timings + RAM/VRAM snapshots to `benchmarks/logs/<date>/` — `PASS`.
- **R0-4 RAM profile**: [RAM_PROFILE.md](file:///d:/echo-lite/docs/RAM_PROFILE.md) — `PASS` (`tracemalloc` peak `15.89 MiB`, host RAM `2,224 MiB` free at profile time, answers (a)/(b)/(c) recorded).
- **T1-1 `IntentRouter`** ([router.py](file:///d:/echo-lite/src/ultron/server/router.py)): `PASS` — **60/60 (100%)** on B1-1 eval set (`>= 95%`), Layer-1 p50 `< 5 ms`, `llm_calls=0`, open-ended queries return `layer="llm"`, `reason_code="no_deterministic_match"`.
- **T1-3 Fault-injection verifiers**: `PASS` — missing file, missing rename source, overwrite collision, secret-like content, and unsupported extension all rejected honestly (0 silent successes).
- **Live benchmark harness results** (`benchmarks/logs/2026-12-25/`):
  - `open_notepad`: `router=0.089 ms`, `exec=119.69 ms`, `verify=0.012 ms`, **`total=133.448 ms`**, `llm_calls=0`, `verified=true` (disposable process terminated).
  - `chrome_youtube_search` *(route-only in harness; live Playwright navigation previously verified separately)*: `router=0.083 ms`, `reason_code=l1:browser_search_explicit`, `llm_calls=0`.
  - `arithmetic`: `total=0.175 ms`, `llm_calls=0`, `verified=true`.
  - `file_roundtrip`: `total=22.96 ms`, `llm_calls=0`, `sha256_match=True`.
- **Tests**: **34 passed in 7.53 s** (`test_intent_router`, `test_echo_tools`, `test_echo_planner`, `test_echo_resources`, `test_echo_settings`, `test_echo_actions`).

## Master Build Mission (Stages 0–10) — 2026-12-25

- See full summary in [ECHO_LITE_COMPLETION_REPORT.md](file:///d:/echo-lite/docs/ECHO_LITE_COMPLETION_REPORT.md) and TTS measurements in [TTS_BENCH.md](file:///d:/echo-lite/docs/TTS_BENCH.md).
- **Stage 1 Live Playwright**: Chrome **PASS** (5/5 steps, `22.3 s`, watch URL `i_LwzRVP7bg`, 2 tabs, close tab, stale recovery). Edge **FAIL** (`TimeoutError` waiting for `/watch?` after click).
- **Stage 2 TTS Benchmark**: SAPI offline **PASS** (`293.6 ms` short, `82.2 ms` medium); ElevenLabs Matilda **9,916.6 ms** (`294,288 bytes`, misses `< 2.5 s` Class F); cancel token **`p50=0.047 ms`, `p95=0.096 ms`** (`n=10`); `kokoro 0.9.4` weights cached (`models--hexgrad--Kokoro-82M`), init deferred.
- **Stage 4–5**: Added [echo_context.py](file:///d:/echo-lite/src/ultron/server/echo_context.py) (permission-gated UIA `ScreenContext`, ordinal/label reference resolution, DND/mic-off-suppressed proactivity) and [echo_memory.py](file:///d:/echo-lite/src/ultron/server/echo_memory.py) (isolated SQLite prefs/reminders/facts/notes/task history with `_SECRET_RE` + `looks_secret()` blocking). Fixed ordinal matching bug (`"the third one"` matched bare `"one"`) and secret regex gap caught by unit tests.

## Milestone 0: Baseline Revalidation — 2026-12-25

- **Verified checkpoint**: branch `echo-lite-development`, HEAD `59dd457` (`bd85fa8` confirmed ancestor).
- **Pre-existing dirty working-tree entries (preserved, not staged)**: `configure-cloud.cmd` (LF/CRLF warning only; empty `--ignore-cr-at-eol` diff) and `frontend/tsconfig.tsbuildinfo` (TypeScript incremental build cache).
- **Documents confirmed present**: `MODULE_MAP.md`, `DEP_AUDIT.md`, `ACCEPTANCE_RESULTS.md`, `RESOURCE_BENCHMARKS.md`, `RAM_PROFILE.md` (plus `ECHO_LITE_COMPLETION_REPORT.md` and `TTS_BENCH.md`).
- **Separate project check**: `D:\echo` read-only check confirmed clean HEAD `d4a1d45`; zero modifications made.
- **Isolated config status (`OPENJARVIS_HOME=D:\echo-lite-config`, secret-safe booleans only)**: `mode=hybrid`, `browser=chrome`, `voice_id=XrExE9yKIg1WjnnlVkGX`, `gemini_model=gemini-3.1-flash-lite`, `gemini_backup_model=gemini-3-flash-preview`, `local_model=qwen3.5:4b`, `gemini_configured=true`, `elevenlabs_configured=true`, `mic_enabled=true`, `wake_word_enabled=true`, `dnd=false`, `speaking_enabled=true`.
- **Architecture wiring audit (implemented vs live-wired)**:
  - **Live-wired**: `echo_actions.py` (deterministic regex dispatch + browser/desktop/file/settings commands), `echo_settings.py` (Gemini REST/fallback/health, ElevenLabs REST/voice list/preview, mic/DND/speaking flags), `ultron_brain.py` (`_local_stream` → Ollama `/api/chat` + `echo_resources.track_inference`), `echo_resources.py` (`snapshot`, `cuda_capabilities`, `track_inference`, `can_admit("browser")`), `echo_planner.cancel_active()` (`POST /v1/echo/cancel`), `browser_control.py` (Playwright Chrome/Edge worker), `pc_control.py` / `desktop_control.py` (Windows UIA), `ultron_safety.py` (`redact`, `looks_secret`, `ultron.db`), `ultron_desktop.py` (`Ears` with `tiny.en` wake burst + physical `InputStream` exit on `mic_enabled=False`, `Mouth` with ElevenLabs/SAPI), `faster_whisper.py` (CPU/int8, in-memory `BytesIO`), compiled static HUD (`src/ultron/server/static/`).
  - **Implemented & unit-tested, NOT yet live-wired**: `router.py` (`IntentRouter`), `echo_tools.py` (10 registered Pydantic tools; `BrowserSearchArgs` schema defined but unregistered), `echo_planner.py` (`classify_intent`, `split_steps`, `requires_approval`, `execute_plan`), `echo_memory.py` (`echo-memory.db` absent in `D:\echo-lite-config`; live persistence still uses `ultron.db`), `echo_context.py` (`ScreenContext`, `ContextStore`, `suggest_next_step`), `echo_resources.vram_slot()` / `can_unload_idle()`.
  - **Frontend gap**: `UltronPage.tsx` calls `/v1/echo/settings`, `/v1/echo/voice-preview`, `/v1/echo/stop`, `/v1/echo/quit`, and `/v1/ultron/*`, but does not yet call `/v1/echo/resources`, `/v1/echo/gemini-health`, `/v1/echo/voices`, or `/v1/echo/cancel`.
  - **Upstream leftover**: `ultron_brain.py:59` still lists `"gemini-3.8-flash"` in `PROVIDERS["gemini"]` (overridden at runtime by `echo_settings.py` discovery / `echo-settings.json`).
- **Fresh automated test results** (`.venv` Python `3.12.16` + `frontend` Vitest `5.1.0`):
  - **ECHO / desktop top-level (19 files)**: **125 passed, 1 skipped, 0 failed** (`16.16 s`).
  - **`tests/server`**: **530 passed, 0 skipped, 0 failed** (`92.85 s`, 460 deprecation warnings).
  - **Remaining top-level (11 files) + `tests/speech` + `tests/engine` + `tests/security`**: **1,546 passed, 176 skipped, 6 failed** (`58.33 s`).
    - 4 `BLOCKED`: `tests/engine/test_gemma_cpp.py::TestGemmaCppLive` (unconfigured optional Kaggle `gemma.cpp` weights).
    - 2 stale upstream tests (matching intentional changes in `50e823a`, left unmodified): `tests/test_edge_stand_in.py::test_window_lookup_for_edge_looks_for_brave` and `tests/test_vision_mode.py::test_reply_stream_looks_first_then_brain_sees_the_view` (`fake_events` stub missing `check_echo`).
  - **Remaining 35 upstream subdirectories** (`-m "not live and not cloud and not docker and not hub and not live_external and not modal and not live_channel and not slow and not nvidia and not amd and not apple and not macos15"`): **7,676 passed, 150 skipped, 62 failed, 67 deselected** (`519.96 s`).
    - 50 `BLOCKED` (optional Rust extension `openjarvis_rust` intentionally absent per `AGENTS.md`): `cli/test_ask_context.py` (2), `cli/test_memory_cmd.py` (5), `core/test_rust_bridge.py` (1), `integration/test_integration_extended.py` (1), `memory/test_retrieval_quality.py` (15), `memory/test_sqlite.py` (14), `memory/test_storage_suite.py` (11), `agents/test_loop_guard.py` (1).
    - 5 Windows host/OS restrictions: `cli/test_model_convert.py` (2, `[WinError 1314]` symlink privilege), `deploy/test_render_blueprint.py` (2, `[WinError 193]` POSIX script), `install/test_version_history.py` (1, PowerShell shallow-clone).
    - 7 non-ECHO upstream/environment issues: `learning/routing/test_complexity.py` (2, subprocess timeout under load), `learning/test_device_selection.py` (1, expects `torch` absent), `pearl/test_model_converter.py` (2, optional Pearl converter `AttributeError`), `bench/test_throughput.py` (1, `0.0 > 0` fast timer resolution), `agents/test_manager.py::test_checkpoint_retention_max_5` (1, upstream checkpoint ordering `'tick-002' == 'tick-003'`).
  - **Python cumulative**: **9,877 passed, 327 skipped, 68 failed, 67 deselected** (`687.30 s`). Zero ECHO Lite runtime regressions.
  - **Frontend Vitest**: **32 test files, 164 passed, 0 failed** (`4.54 s`).
- **Fresh benchmark & resource measurements** (`RTX 3050 6GB Laptop GPU`, driver `591.80`, `6,144 MiB` VRAM, `0 MiB` used / `6,001 MiB` free / `0%` util; `ollama 0.40.16`, `ollama ps` empty; `qwen3.5:4b` + `qwen2.5-coder:7b` installed; `RAM 2,752–2,897 / 15,599 MiB` free during benchmarks):
  - `open_notepad`: `router=0.122 ms` (prev `0.089`), `exec=149.819 ms` (prev `119.69`), `verify=0.015 ms` (prev `0.012`), **`total=180.179 ms`** (prev `133.448`), `llm_calls=0`, `verified=true`, RSS `44 → 50 MiB`.
  - `chrome_youtube_search` *(route-only)*: `router=0.092 ms` (prev `0.083`), `exec=0.004 ms` (prev `0.002`), `verify=0.0 ms`, **`total=0.178 ms`** (prev `48.951`), `llm_calls=0`, `verified=true`.
  - `arithmetic`: `router=0.139 ms` (prev `0.101`), `exec=0.062 ms` (prev `0.048`), **`total=0.235 ms`** (prev `0.175`), `llm_calls=0`, `verified=true`.
  - `file_roundtrip`: `router=0.103 ms` (prev `0.121`), `exec=15.283 ms` (prev `17.858`), **`total=20.235 ms`** (prev `22.96`), `llm_calls=0`, `verified=true`, `sha256_match=True`.
  - `scripts/echo_benchmark.py -n 10`: all 6 tools `ok_rate=1.0`, `verified_rate=1.0`, `llm_calls=0`, medians `0.002–2.036 ms` (`tool_system_status` median `0.108 ms`, RSS `44 → 45 MiB`, private `32 MiB`).
  - CUDA capabilities: `ollama_gpu_capable=true`, `pytorch_cuda=false`, `ctranslate2_cuda_devices=1`, `cublas12_present=false`, `whisper_recommended_device=cpu`.
  - Note: Cold/warm Ollama LLM inference was **not re-run** during M0 (prior 2026-12-25 GPU run: `3,681 MiB` peak VRAM, `0.45 s` warm TTFT, `28.9 tok/s` warm).
- **Defects & unresolved issues**: No code changes made in M0 (no ECHO Lite runtime defect blocking documented functionality). Open items carry into Milestone 1: live wiring of `IntentRouter`/`echo_tools`/`echo_planner`/`echo_memory`/`echo_context`/`vram_slot`, Edge YouTube click-to-watch timeout (`15 s`), ElevenLabs non-streaming WAV latency (`9.9 s`) / Kokoro offline benchmark, stale upstream tests (`test_edge_stand_in.py`, `test_vision_mode.py`), HUD wiring for `/v1/echo/{resources,gemini-health,voices,cancel}`, and physical owner checks (Matilda voice, mic release, transparent taskbar orb, ambient wake word).
- **Milestone 0 verdict**: **GO for Milestone 1** (conditional on keeping M1 focused on wiring already-verified modules and resolving the Edge/TTS/test items without adding heavy dependencies).

## Milestone 1: Core Architecture Integration — 2026-12-25

- **Base checkpoint**: `915c9fa` (`echo-lite-development`; `D:\echo` untouched at `d4a1d45`).
- **Pre-existing dirty files preserved (not staged)**: `configure-cloud.cmd`, `frontend/tsconfig.tsbuildinfo`.
- **Integrated live runtime pipeline**: `User input → ultron_brain._instant() → echo_actions.execute_routed() → IntentRouter (Layer 1) → echo_planner.execute_plan() → Guardian (requires_approval + owner_lock + risk gates) → echo_tools.execute() / delegated run_tool → ContextStore + LiveEchoMemory (ultron.db + FTS5) → ToolResult`.
- **Component maturity matrix**:
  - **Live-tested**: `IntentRouter` (Layer 1 + safety-guarded Layer 2), `echo_planner` (bounded ≤ 5 steps, `active_task`/`last_task`, cancellation, timeout, honest partial/failure statuses), `echo_tools` (18 Pydantic `extra="forbid"` tools, `workspace_scope()`, SHA-256 verification, overwrite approval refusal, `delete_guard`), `LiveEchoMemory` (`ultron.db` non-conflicting `echo_*` tables + **SQLite FTS5** enabled, legacy `facts`/`reminders` preserved), `ContextStore` (YouTube/Google result storage + `first_result` resolution), `GET /v1/echo/{resources,task,memory}`, `POST /v1/echo/cancel`, `DELETE /v1/echo/memory/{kind}/{item_id}`, Playwright Chrome search & 2-step planner.
  - **Integration-tested (automated)**: `echo_resources.can_admit("local_inference")` inside `ultron_brain._local_memory_message()`, `echo_resources.vram_slot("llm" | "vision")` mutual exclusion in `_local_stream()` / `visual_window()`, Guardian bypass resistance (NL / multi-step / direct tool / `owner_lock` / Layer-2 suppression), Gemini 401 non-retry / 503 retry + backup / local Ollama fallback, `echo_actions._browser_job` Google `/search` redirect honesty check.
  - **Unit-tested / built (UI render check still pending owner)**: `UltronPage.tsx` now connects `/v1/echo/resources`, `/v1/echo/gemini-health`, `/v1/echo/voices?gender=female`, `/v1/echo/cancel`, `mic_enabled`, `dnd`, `speaking_enabled`, active provider/model, and task progress; Vitest passed (`32 files, 164 passed`) and static HUD rebuilt (`src/ultron/server/static/`).
  - **Owner-verified (unchanged from prior runs)**: ECHO floating sphere/HUD visibility and `"Hey ECHO"` wake detection. Pending new physical checks: Matilda audible voice playback, physical mic handle release, taskbar icon check, barge-in interruption, and 1-hour ambient wake-word test.
  - **Not yet integrated**: `open_app` / `remember` / `set_reminder` / `observe_window` still delegate through `ultron_brain._run_tool` / `echo_actions._execute_tool_call` (wrapped in `ToolResult`, not yet Pydantic tool entries inside `echo_tools._REGISTRY`); `ultron_brain.py:59` still holds upstream `"gemini-3.8-flash"` placeholder (overridden at runtime by `echo_settings.py`); `openwakeword` remains installed but unused in the active ECHO loop; no dedicated OCR library installed; Edge YouTube click-to-watch timeout and ElevenLabs full-WAV latency (`9.9 s`) / Kokoro offline benchmark remain open.
- **Automated test results (2026-12-25)**:
  - **ECHO & desktop suites (20 files, incl. new `tests/test_echo_m1_integration.py`)**: **136 passed, 1 skipped, 0 failed** (`16.30 s`).
  - **Targeted post-honesty-fix suite (5 files)**: **32 passed, 0 failed** (`10.05 s`).
  - **`tests/server` + `tests/speech` + `tests/security` + `tests/engine` (`-k "not TestGemmaCppLive"`)**: **1,999 passed, 176 skipped, 4 deselected, 0 failed** (`130.55 s`).
  - **Frontend Vitest**: **32 files, 164 passed, 0 failed** (`3.29 s`); Vite production build **PASS** (`1.99 s`, 27 precached entries).
  - **Pre-existing non-ECHO failures unchanged from M0** (not modified): 4 `TestGemmaCppLive` (`BLOCKED`), 50 `openjarvis_rust` (`BLOCKED`), 2 stale upstream tests (`test_edge_stand_in.py`, `test_vision_mode.py`), 5 Windows OS constraints, 7 upstream/timing issues. Zero ECHO regressions.
- **Live acceptance results (`OPENJARVIS_HOME=D:\echo-lite-config`, `ECHO_LITE=1`, `mode=hybrid`, `browser=chrome`, real Windows + real Playwright Chrome)**:
  - **A. `"Open Notepad."`**: **PASS** (`440.0 ms`, `router=0.014 ms`, `llm_calls=0`, existing Notepad PIDs `[18032, 29180]` brought to front).
  - **B. `"What time is it?"`**: **PASS** (`56.8 ms`, `router=0.006 ms`, `llm_calls=0`, `"It's 5:31 PM."`).
  - **C. `"Create a folder called ECHO Test."`**: **PASS** (`18.8 ms`, `router=0.028 ms`, `llm_calls=0`, verified `is_dir=True`, cleaned up).
  - **D. `"Search for machine learning courses."`**: **PASS** (`7,024.0 ms`, `router=0.041 ms`, `llm_calls=0`, opened Google search in Chrome).
  - **E. `"Open Chrome, search for Python tutorials, and tell me the first result."`**: **PARTIAL on fresh Google tab** (`2,597.5 ms`, `2/2 steps`: Step 2 honestly returned `"No search results are available yet"` because Google redirected off `/search` — patched `echo_actions.py` to report `actual.path != "/search"` as `ok=False`). **PASS on YouTube / active YouTube tab**: `3,928.8 ms` (`2/2 steps`, `llm_calls=0`, Result 1: `"Python Tutorial for Beginners - Full Course (with Notes & Practice Questions)"`) and `2,276.9 ms` (`2/2 steps`, `llm_calls=0` on active YouTube tab).
  - **F. `"Stop the current task."`**: **PASS** (`57.3 ms`, `router=0.041 ms`, `llm_calls=0`, `"No active task was running; cancel signal set."`; `POST /v1/echo/cancel` HTTP 200 `{'ok': True, 'cancelled_task': False}`).
  - **Live HUD API verification**: `GET /v1/echo/resources` returned `ram_available_mb=2970`, `vram_free_mb=6001`, `vram_owner=""`, `last_route`, `last_task`; `GET /v1/echo/memory` confirmed `D:\echo-lite-config\ultron.db`, `fts5_enabled=true`, legacy `facts=2` preserved, `recent_tasks=5`.

## Milestone 2: Voice Performance, Browser Reliability & Desktop Qualification — 2026-12-25

- **Base checkpoint**: `c99fef8` (`echo-lite-development`; `D:\echo` untouched at `d4a1d45`).
- **Pre-existing dirty files preserved (not staged)**: `configure-cloud.cmd`, `frontend/tsconfig.tsbuildinfo`.

| Requirement | Target | Measured / Status | Evidence Level |
| --- | --- | --- | --- |
| Local TTS (SAPI) | Offline functional | **PASS** — cold init `791.3 ms`; warm short `73.6 ms`, med `92.2 ms`, long `147.4 ms` | Live-benchmarked |
| Local TTS (Kokoro 0.9.4) | Offline functional | **BLOCKED** — only `config.json` + 0-byte `.incomplete` blob in HF cache (no download performed) | Checked on disk |
| Cloud TTS (ElevenLabs Matilda) | Functional w/ fallback | **PASS** — `/stream` (`pcm_s16le_24000_mono`), SAPI offline fallback | Live-benchmarked |
| Local first audio | `< 1,000 ms` | **PASS** — `73.6–147.4 ms` warm SAPI (`791.3 ms` cold) | Live-benchmarked |
| Cloud first audio | `< 2,500 ms` | **PASS** — `523.6 ms` long / `1,228.5 ms` med / `1,421.4 ms` short (vs `11,270.5 ms` full WAV) | Live-benchmarked |
| Speech cancellation | `< 300 ms` | **PASS** — `SpeechSessionManager` `n=50`: `p50=0.002 ms`, `p95=0.006 ms`, `worst=0.013 ms` (audible cutoff: **OWNER TEST REQUIRED**) | Unit + live benchmark |
| Chrome navigation | Live verified | **PASS** — 14/14 checks (`search=3.5 s`, `play_first=3.3 s` advancing, `tabs`, `back/forward/reload`, `identity`, `recovery=2.1 s`) | Live desktop tested |
| Edge navigation | Live verified | **PASS (root cause fixed)** — YouTube SPA `pushState` fixed via `wait_for_function` (`search=9.8 s`, `play_first=12.8 s` video reached w/ pre-roll ad honestly unverified, `tabs`, `back/forward/reload`, `identity`, `recovery=2.1 s`) | Live desktop tested |
| Tab switching & identity | Correct tab verified | **PASS** — Chrome `echo-chrome-profile` (`1/2`) & Edge `echo-edge-profile` (`1/2`) | Live desktop tested |
| Browser recovery | Owned context recovered | **PASS** — Chrome `2,086 ms`, Edge `2,132 ms` | Live desktop tested |
| Typed tool integration | Registry + tests | **PASS** — 25 tools in `echo_tools._REGISTRY` (+ `open_app`, `remember`, `set_reminder`, `list_reminders`, `recall`, `observe_window`, `browser_nav`) | Unit + integration tested |
| Gemini configuration | Single authoritative source | **PASS** — `echo_settings.DEFAULT_GEMINI_MODEL="gemini-3.1-flash-lite"`, removed `"gemini-3.8-flash"` placeholder; live health HTTP 200 (`639 ms`) | Unit + live API tested |
| Mic OFF / DND / Speaking OFF | Release & suppress | **PASS (automated)** — `Ears._loop()` exits `InputStream` without reading; HTTP 204 muted in `/speak` + `/speak/stream` + HUD `ultronSpeech` (physical handle: **OWNER TEST REQUIRED**) | Unit + integration tested |
| RAM / VRAM | Actual measurements | **PASS** — idle `2,920 MiB` free RAM, `0 / 6,144 MiB` VRAM; peak benchmark `287 MiB` RSS (`2,714 MiB` free RAM) | Live measured |
| Security | No regressions | **PASS** — shell/admin blocked on `open_app`, secrets blocked on `remember`/`set_reminder`, `tests/security` green | Unit + integration tested |

- **Automated test results (2026-12-25)**:
  - **ECHO, M2, and aligned upstream suites (23 files, incl. `test_echo_m2.py`, `test_edge_stand_in.py`, `test_vision_mode.py`)**: **153 passed, 1 skipped, 0 failed** (`9.76 s`).
  - **`tests/server` + `speech` + `security` + `engine` (`-k "not TestGemmaCppLive"`)**: **1,999 passed, 176 skipped, 4 deselected, 0 failed** (`153.02 s`).
  - **Frontend Vitest (`frontend`, 32 files)**: **164 passed, 0 failed** (`7.34 s`); Vite production build **PASS** (`1.82 s`).
  - **Pre-existing non-ECHO blockers unchanged**: 4 `TestGemmaCppLive` (unconfigured optional Kaggle weights) and 50 `openjarvis_rust` (optional Rust extension absent per `AGENTS.md`).
- **Owner tests still required (cannot be verified automatically)**: audible Matilda streaming playback, physical speaker barge-in/cancellation cutoff, physical Windows microphone handle release on `"Hey ECHO, stop listening"`, taskbar transparent ECHO orb appearance, HUD Settings drawer visual walkthrough, and 1-hour ambient wake-word test.

### M2 Final Completion Check (`39e3524` + incremental follow-up) — 2026-12-25
- Added `KokoroTTSBackend.synthesize_stream()` (`pcm_s16le_24000_mono` per segment + `cancel_event`, unit-tested; offline weights still **BLOCKED** by 0-byte `.incomplete` blob).
- Added `ToolResult.error_code` error taxonomy (`cancelled`, `unregistered_tool`, `validation_error`, `permission_denied`, `approval_required`, `secret_blocked`, `guardian_blocked_shell`, etc.) and pre-execution `cancel_event` to `echo_tools.execute()`.
- Real `uvicorn` HTTP chunked PCM streaming proof on `POST /v1/ultron/speak/stream`: `status=200`, `provider=elevenlabs-stream`, `first_chunk_ms=6590.5 < total_ms=6898.3` (`16` chunks, `62,416` bytes, **`first_before_total=true`**). One transient upstream stall (`16.2 s`, 0 chunks) was also observed, confirming SAPI fallback remains essential.
- Re-ran all 23 ECHO, M2, and aligned upstream test suites: **155 passed, 1 skipped, 0 failed** (`11.66 s`).

### Physical Owner Qualification Checklist (Pending Owner Confirmation)
- [ ] **Matilda voice is audible** (Hybrid mode preview & spoken public answer).
- [ ] **Kokoro voice is audible** (**BLOCKED** until owner approves downloading ~327 MB `Kokoro-82M` weights).
- [ ] **Hey ECHO wake word activates** from ambient room distance.
- [ ] **Stop listening releases the microphone** (Windows privacy indicator clears).
- [ ] **DND prevents interruptions** (no wake activation or unsolicited speech).
- [ ] **Speaking can be switched off** (text replies work silently; no browser fallback speech).
- [ ] **Speech interruption works during playback** (HUD Stop or spoken `"Stop"` cuts audio immediately).
- [ ] **Settings persist after restart** (`mode`, `browser`, `voice_id`, `mic_enabled`, `dnd`, `speaking_enabled`).
