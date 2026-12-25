# ECHO Lite — Memory Profiling Report (R0-4)

Measured on Windows 11 (`10.0.26200`), 15.23 GiB RAM, RTX 3050 6GB Laptop GPU, Python 3.12.16.

## 1. Observed Host Processes

| Process | PID | RSS (MiB) | Notes |
| --- | --- | --- | --- |
| `ollama.exe` | 2748 | 34.5 | Idle service (no resident model) |
| `ollama app.exe` | 17576 | 24.7 | Tray/host wrapper |
| `node.exe` | 5572 / 32832 | 25.6 / 26.1 | External/host Node processes |
| Python benchmark harness (idle + 6 deterministic tools) | — | 44–45 | `32 MiB` private working set |
| System RAM at profile time | — | `2,224 MiB` free / `15,599 MiB` total | `85.7%` used by host OS + user apps |

## 2. `tracemalloc` Top-15 (Deterministic Imports + 3 Calls, 3,717 ms)

- Current traced heap: **`15.87 MiB`** · Peak traced heap: **`15.89 MiB`**

| Size (KiB) | Objects | Source |
| --- | --- | --- |
| 8,737.8 | 78,027 | `<frozen importlib._bootstrap_external>` (bytecode/module metadata) |
| 895.8 | 7,893 | `Lib\typing.py` |
| 607.4 | 6,917 | `<frozen importlib._bootstrap>` |
| 577.5 | 4,838 | `Lib\dataclasses.py` |
| 386.7 | 1,695 | `<frozen abc>` |
| 286.2 | 1,841 | `Lib\enum.py` |
| 280.5 | 2,184 | `attr\_make.py` |
| 274.3 | 2,692 | `Lib\collections\__init__.py` |
| 206.8 | 1,318 | `rich\cells.py` |
| 155.5 | 641 | `pydantic\types.py` |
| 134.2 | 675 | `Lib\ctypes\__init__.py` |
| 128.9 | 718 | `typing_extensions.py` |
| 101.4 | 2 | `rich\_emoji_codes.py` |
| 95.9 | 445 | `Lib\urllib\request.py` |
| 92.9 | 535 | `Lib\ctypes\wintypes.py` |

## 3. Answers Required by R0-4

### (a) What consumes host RAM during GPU inference and why?
- On Windows, even when `ollama ps` reports **100% GPU** (`3,681 MiB` VRAM for `qwen3.5:4b` at `num_ctx=2048`), host RAM still drops by ~680–840 MiB (`1,696 → 1,016 → 855 MiB` measured in sprint benchmark) because of CUDA runtime buffers, KV/paging staging, and host-side runner metadata.
- The Python backend itself holds only **~16 MiB** traced heap for the deterministic router/tools path; larger RSS (234–299 MiB) occurs once FastAPI, Faster-Whisper (CTranslate2 CPU), and NumPy/Torch are loaded.

### (b) Which components are eagerly loaded that could be lazy?
- `rich` (~308 KiB traced via CLI imports), `torch`/`transformers` (when speech or vision isn't requested), and `playwright` browser contexts (already lazy on demand).

### (c) Three largest concrete reduction opportunities
1. **Single-model VRAM residency + 20 s–5 min idle unload** (already wired via `echo_resources.vram_slot()` and `ULTRON_LOCAL_KEEP_ALIVE=20s`): recovers ~680–840 MiB host RAM and ~3.1–3.7 GiB VRAM when idle.
2. **Production static HUD** (`ULTRON_STATIC_HUD=1`, no Vite dev server): avoids ~300–500 MiB Node/esbuild dev watcher overhead.
3. **Keep `IntentRouter` + typed tools free of `torch`/`transformers`/`whisper` imports**: keeps deterministic path at ~45 MiB RSS / ~16 MiB heap.
