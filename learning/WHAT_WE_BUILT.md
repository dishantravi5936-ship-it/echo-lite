# ECHO Lite handover

Baseline checkpoint `7982ffa` established the real native OpenUltron application and owner-confirmed wake word, speech and Notepad launch. The release sprint builds on that checkpoint with no reinstall or architectural replacement.

## Source changes

- `launch-echo.cmd` pins the installed local model, CPU Whisper, D: caches, runtime directory and compiled HUD. `configure-cloud.cmd` and `scripts/configure_echo_cloud.py` provide interactive secret entry outside Git.
- `src/ultron/server/echo_actions.py` handles explicit application and browser actions, contextual media selection, isolated Notepad documents and active-window accessibility observations. It reuses the upstream PC, desktop and Playwright browser paths.
- `src/ultron/server/echo_settings.py` persists mode, browser, voice and selected Gemini model. It uses the original direct Gemini provider URL, a single explicitly public prompt and the existing ElevenLabs adapter. Private conversation, screen and tool context stays local.
- `src/ultron/server/ultron_brain.py`, `desktop_control.py`, `browser_control.py`, `pc_control.py` preserve the original brain and tool loop, fix explicit installed browser selection, prevent accidental typed echo suppression, restrict shell operations and retain approval gates.
- `src/ultron/ultron_desktop.py`, `speech/faster_whisper.py`, `ultron_voice.py`, `voice_id.py` retain the wake-word detector and Windows speech, share the CPU transcription model, and support stop and clean exit. `frontend/src/pages/UltronPage.tsx` and `UltronTour.tsx` preserve the upstream HUD and use ECHO identity, classic orb by default, Screen and Webcam as separate controls, settings and About.
- `frontend/public/echo-symbol.png` is the authorized owner asset from the read-only ECHO project, with derived PWA icon sizes. LICENSE and NOTICE remain upstream originals.

## Verified results and remaining work

Read `docs/ACCEPTANCE_RESULTS.md` and `docs/RESOURCE_BENCHMARKS.md`. Actual Chrome YouTube search/play/pause, Notepad document save, active-window visible text, Calculator click, Pilot result 42 and local conversation passed. The owner confirmed ECHO activation and visible companion. The onboarding has been rewritten following owner feedback. Real Gemini/ElevenLabs require owner keys. Physical final push-to-talk, interruption, completely disconnected operation and complex image recognition beyond the qualified red square and real Calculator window remain open. Browser tasks require Hybrid mode; ordinary private tasks remain local. The local model deliberately defers inference during severe memory pressure.

Launch `D:\echo-lite\launch-echo.cmd`. Use `--diagnostic` and inspect `D:\echo-lite-config\desktop.log` and `desktop-services.log` for troubleshooting. Run the compact demo in Offline mode for local questions and documents, enable Hybrid for browser/video, return to Offline after browsing, and quit through ECHO. Never publish without owner approval.
