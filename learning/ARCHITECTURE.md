# Architecture

ECHO Lite currently runs the original OpenUltron architecture. The upstream OpenJarvis framework supplies model engines, registered tools, configuration, storage and the FastAPI server. OpenUltron supplies the Windows tray companion and HUD, voice brain and Pilot desktop automation.

```text
Microphone -> desktop Ears (faster-whisper) -> desktop Brain
                                                 |
HUD (React/Vite) -> local HTTP reply stream ------+
                                                 v
                          OpenUltron ultron_brain.py
                            |                    |
                            v                    v
                    local Ollama Qwen       registered PC/tools
                            |                    |
                            +----- text stream --+
                                      |
                   desktop Mouth / HUD speech playback
```

The runtime source lives in `D:\echo-lite\src\ultron`, the HUD in `frontend/src`, and the isolated environment in `.venv`. `pythonw.exe -m ultron.ultron_desktop --open` owns the desktop lifecycle. It starts `python.exe -m ultron.cli serve` and the Vite HUD through the native GUI command. The upstream configuration guard requires runtime state outside the source checkout, so the existing `D:\echo-lite-config` directory is reused. No original ECHO service or code is imported.

The active local model is the installed `qwen3.5:4b` in the independently running Ollama service. The application launcher selects the original native voice and model paths. Cloud integration and branding remain pending qualification.

## Release update

The compiled React/Vite HUD is served from the native FastAPI static directory on loopback; no development frontend watcher is needed. The existing desktop watchdog owns the backend. The HUD/companion share the runtime settings JSON and CPU speech service. Active-window observation uses Windows UI Automation. Original Playwright browser automation is scoped to an isolated profile per chosen installed browser.
