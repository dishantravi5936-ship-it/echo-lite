@echo off
setlocal
rem ECHO Lite uses the existing isolated native OpenUltron environment.
set "ECHO_LITE=1"
cd /d "%~dp0"
set "OPENJARVIS_HOME=%~dp0..\echo-lite-config"
set "ULTRON_PROVIDER=custom"
set "ULTRON_API_BASE=http://127.0.0.1:11434/v1"
set "ULTRON_API_KEY=ollama"
set "OLLAMA_HOST=http://127.0.0.1:11434"
set "ULTRON_CLOUD_MODEL=qwen3.5:4b"
set "ULTRON_BRAIN_MODEL=qwen3.5:4b"
set "OMNIROUTE_LOCAL_FALLBACK=qwen3.5:4b"
set "ULTRON_VISION_MODEL=qwen3.5:4b"
set "ULTRON_VISION_KEEP=0"
set "ECHO_QUALIFIED_VISION=1"
set "ULTRON_WARM_VISION=0"
set "ULTRON_NUM_CTX=3072"
set "ULTRON_LOCAL_KEEP_ALIVE=20s"
set "ULTRON_MIN_RAM_MB=1800"
set "ULTRON_COMPACT_PROMPT=1"
set "ULTRON_SERVE_ENGINE=ollama"
set "ULTRON_SERVE_MODEL=qwen3.5:4b"
set "ULTRON_LOCAL_MAX_TOKENS=200"
set "ULTRON_DESKTOP_STT=base.en"
set "ULTRON_STT_BACKEND=faster-whisper"
set "ULTRON_STT_MODEL=base.en"
set "ULTRON_STT_DEVICE=cpu"
set "ULTRON_STT_COMPUTE_TYPE=int8"
set "ULTRON_STT_LANGUAGE=en"
set "ULTRON_STT_HOTWORDS=Hey ECHO, Ultron, Gemini, ElevenLabs, Chrome, YouTube, Notepad, Calculator"
set "ULTRON_STT_CPU_THREADS=2"
set "ULTRON_REPLY_LANGUAGE=English"
set "ULTRON_PRIVATE_VOICE=1"
set "VITE_ULTRON_DIRECT_LOCAL=1"
set "UV_CACHE_DIR=D:\.cache\uv"
set "UV_PYTHON_INSTALL_DIR=D:\.cache\uv-python"
set "PLAYWRIGHT_BROWSERS_PATH=D:\.cache\ms-playwright"
set "npm_config_cache=D:\.cache\npm"
set "VITE_ULTRON_LOCAL_MODEL=qwen3.5:4b"
set "ULTRON_BRIEF_TIME=disabled"
set "HF_HUB_OFFLINE=1"
set "TRANSFORMERS_OFFLINE=1"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Python environment missing. Install the documented desktop extras first.
    exit /b 1
)
if exist "src\ultron\server\static\index.html" (
    set "ULTRON_STATIC_HUD=1"
)
if /I "%~1"=="--diagnostic" (
    ".venv\Scripts\python.exe" -m ultron.ultron_desktop --open
    exit /b %ERRORLEVEL%
)
start "" ".venv\Scripts\pythonw.exe" -m ultron.ultron_desktop --open
