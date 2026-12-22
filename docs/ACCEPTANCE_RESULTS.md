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
