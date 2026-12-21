# ECHO Lite acceptance results

## Upstream baseline — 2026-12-21

- Repository: `https://github.com/codeWithNitish01/OpenUltron.git`, revision `86bf7b6afbaef9d72c3f4f386b1641b72f919f28`, branch `echo-lite-development`. The existing clone was shallow when inspected.
- The existing isolated `.venv` uses Python 3.12.16 and imports the checkout. Desktop, voice, browser and UI automation modules import or are discoverable. Node 24.15.0, npm 11.12.1 (`npm.cmd`) and Git 2.52.0 are installed. No dependency reinstall was needed.
- Existing independent runtime state: `D:\echo-lite-config`. API and HUD processes ran from `D:\echo-lite`, using ports 8000 and 5173. Existing Ollama listens on 11434. The upstream desktop launch had also started OmniRoute on 20128.
- API `/health` returned `ok`; `/v1/speech/health` reported faster-whisper available; the HUD returned HTTP 200 and the Ultron page title. The upstream desktop self-check discovered a physical microphone array. Desktop process and speech worker were active.
- Natural text requests to the running API returned the current time (0.16 s), brought the existing Notepad process to the foreground (0.13 s), and enabled and disabled Pilot mode (0.03 s each). Pilot planning/action execution still requires qualification. The API check is separate from owner-visible UI interaction.
- Ollama's installed model list contained `qwen3.5:4b` and `qwen2.5-coder:7b`. The Qwen 4B model advertises completion, vision and tool capabilities. Actual inference still requires testing.
- Microphone usability, wake phrase, audible response, interruption, screen content, multi-step work, and visible HUD/orb confirmation remain pending physical qualification. No recorded or private desktop content is included here.
