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
