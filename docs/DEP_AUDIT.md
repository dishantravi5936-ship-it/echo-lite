# ECHO Lite — Dependency Audit (R0-2)

Measured via `importlib.metadata.distributions()` inside `D:\echo-lite\.venv` (Python 3.12.16, `uv`-managed; `pip` module is intentionally absent). Total installed distributions: **170**.

## Classification by Capability Group

| Group | Installed Packages | Status | Notes / Duplicate Flags |
| --- | --- | --- | --- |
| **STT / Audio Input** | `faster_whisper==1.2.1`, `ctranslate2==4.7.1`, `sounddevice==0.5.6` | **USED** | CTranslate2 sees 1 CUDA device, but `cublas64_12.dll` is absent → CPU/int8 is active. |
| **Wake Word** | `openwakeword==0.6.0` | **UNCERTAIN / OPTIONAL** | Installed; desktop loop currently uses tiny Whisper `_WAKE_ALIAS` regex detection. |
| **TTS / Audio Output** | `kokoro==0.9.4`, `misaki==0.9.4`, `espeakng_loader==0.2.4`, `edge_tts==7.3.1`, `soundfile==0.14.0` | **DUPLICATE / MIXED** | **Duplicate TTS stacks present**: Kokoro (installed, not yet wired), `edge_tts` (upstream), ElevenLabs REST adapter (active in Hybrid via `httpx`), Windows SAPI (active offline). |
| **Browser Automation** | `playwright==1.65.1` | **USED** | Single browser automation library (no Selenium/browser-use duplication). |
| **Desktop / UI** | `uiautomation==2.0.29`, `pillow==13.0.0`, `psutil==7.2.2` | **USED** | Native UIA + Pillow capture/icons + psutil resource manager. |
| **OCR** | *(none installed)* | **ABSENT** | `easyocr`, `pytesseract`, `rapidocr_onnxruntime` not installed. |
| **Memory / Vector DB** | *(stdlib `sqlite3` only)* | **USED** | Zero external vector DBs (no `chromadb`, `sqlite_vec`, `sqlalchemy`). |
| **ML / Runtime** | `torch==2.13.0` (CPU wheel), `onnxruntime==1.23.2` (CPU/Azure), `numpy==2.2.6`, `scipy==1.17.0`, `transformers==5.17.0` | **USED / HEAVY** | `torch` is CPU-only (`cuda=False`); `transformers` is heavy and should remain lazily imported. |
| **Server / Core** | `fastapi==0.136.3`, `uvicorn==0.54.0`, `httpx==0.28.1`, `pydantic==2.14.3` | **USED** | Core backend + strict typed tool schemas. |

## Actionable Findings
1. **No new downloads required** to benchmark Kokoro-82M (`kokoro`, `misaki`, `espeakng_loader` are already installed).
2. **Do not install** duplicate browser frameworks, vector DB servers, or CUDA PyTorch wheels without a benchmark gate.
3. **Candidate lazy-import hygiene**: keep `torch`, `transformers`, and `ctranslate2` strictly out of the deterministic tool/router import path.
