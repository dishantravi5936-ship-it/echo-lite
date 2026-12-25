# ECHO Lite resource benchmarks

## Upstream baseline — 2026-12-21

| Metric | Observed |
| --- | --- |
| Physical RAM reported by psutil | 15.23 GiB |
| Available RAM before qualification | 1.62–1.84 GiB |
| GPU | NVIDIA RTX 3050 6 GB Laptop GPU |
| GPU idle usage | 0 MiB reported by `nvidia-smi` |
| Desktop Python process RSS | 299 MiB |
| Desktop process plus descendants RSS | 1,315 MiB across 17 processes, including API, Vite and OmniRoute |
| Process tree CPU, one-second sample | 1.6% summed process CPU |
| Python environment logical file sizes | 1,489 MiB |
| Frontend dependency logical file sizes | 311 MiB |
| D: free disk | 62.0 GiB |
| Qwen3.5 4B existing Ollama model | 3,324,173,934 bytes |

RSS sums can count shared pages more than once. Logical file sizes include cached/hardlinked dependencies and are not a measurement of additional physical disk allocation. Browser renderer memory is not part of the reported process tree. The machine was already under significant memory pressure, so a model-inference peak, speech latency, warm/cold completion latency, and exit cleanup remain to be measured safely.

## Local model and repaired path

| Check | Measured outcome |
| --- | --- |
| Native Ollama cold generation (2,048 token context) | 11.63 s first text, 12.51 s total; load 11.07 s |
| Warm generation | 0.19 s first text, 0.48 s total |
| OpenAI-compatible function calling capability | HTTP 200; actual `get_time` structured call, 13.63 s including cold start |
| Actual HUD local conversation (unbounded tool schema before guard) | 3.46 s first text / 4.35 s total for the misheard time request; 3.37 s / 4.82 s for a general AI question |
| Actual HUD local conversation (bounded native path, warm) | 1.81 s first text / 2.36 s total for a general AI question |
| Actual Notepad launch | 0.46 s from HUD API request to reply; OS process observed |
| HUD CPU Whisper supplemental input | 2.28 s, correct exact transcription of 1.74 s locally synthesized audio. Physical latency remains unmeasured. |
| GPU model residency | 3,105,892,596 bytes reported by Ollama after bounded native inference; GPU returned to 0 MiB after the idle release |
| Before resource guard | Minimum free RAM 326 MiB in an actual three-turn test, followed by model unload. This is unacceptable for routine use. |
| Memory guard | Cold inference defers below 1,800 MiB available; warm calls require at least 1,024 MiB and stop on severe pressure (<600 MiB). Ollama's native local path uses 3,072 token context, 200 predicted tokens and 20 s idle residency. |

The resource data reflects the machine's changing background usage; a full qualification benchmark of the final release remains pending. The independent Ollama daemon is reused and its model is never copied. A normal application restart and one verified prior process tree shutdown were observed. A final owner-driven exit/cleanup test remains pending.

## ECHO release sprint - 2026-12-22

| Check | Actual observation |
| --- | --- |
| Release idle process tree | Six owned processes, 1,065 MiB summed RSS, 2,456 MiB summed Windows private committed memory, 10.9% summed one-second CPU sample. Browser renderer processes outside the owned tree are excluded. |
| Idle GPU and model | 0 / 6,144 MiB reported by `nvidia-smi`; Ollama running model list empty after idle release. |
| Available RAM | Initial busy machine reached 337 MiB during deterministic GUI tests; later idle sample 2,935 MiB. Cold inference guard remains 1,800 MiB and warm guard 1,024 MiB. User-assisted closure of unused applications and elimination of the extra Vite watcher improved availability; background usage changes continuously. |
| Static HUD | Production TypeScript/Vite build passed; approximately 3 MiB logical files, served by native API with no Vite watcher. |
| Python environment | Approximately 1,493 MiB logical files, reused unchanged as an isolated installation. |
| Deterministic capabilities and model identity | 0.07 s and 0.04 s respectively in final live API test. |
| Open Notepad | 0.51 s; actual process observed. |
| Save/preview known document | 2.23 s for verified Notepad window, actual file contents checked. |
| Active window and visible document | 0.63 s window observation, 0.37 s actual owned-document text reading. |
| Chrome and YouTube | 9.35 s cold browser launch and navigation, 4.03 s search; 2.31 s selected video playback, 2.18 s pause. Actual DOM URL and video playback state checked. |
| Local reasoning | 13.03 s first text / 14.11 s total cold, 0.61 s first text / 1.16 s total warm follow-up. Lowest observed available RAM during these turns 1,769 MiB. |
| Native Pilot | 22.96 s for real Calculator sequence; independent display read returned 42. |
| Local speech | 0.75 s SAPI synthesis, 2.9 s CPU Whisper transcription (including first model initialization) on a 1.74 s synthetic public test utterance. Physical voice latency remains unmeasured. |
| Cloud-key failure | Missing Gemini key returned actual local fallback in 18.71 s including cold inference; ElevenLabs preview returned HTTP 503. |

Existing caches inspected: `D:\.cache\uv`, `D:\.cache\uv-python`, `D:\.cache\npm`, `D:\.cache\ms-playwright`, and the already cached Whisper files in the user's Hugging Face cache. Launcher retains the D: cache paths for future dependencies and reuses the existing Whisper cache and Ollama weights in place. No model was downloaded or moved.

Final clean exit retest: six owned processes exited, the ECHO API stopped, independent Ollama remained on port 11434, available RAM rose from 4,369 MiB to 5,367 MiB. Real local vision probe on the installed Qwen model returned the correct red-square color in 32.36 s (32.32 s first token, 4,380 MiB minimum available RAM). Actual active-window Calculator image interpretation completed in 18.56 s with 3,200 MiB minimum available RAM. The fast accessibility observation completed in 0.22 s. Image processing is explicitly opt-in and subject to a separate RAM threshold.

Ten consecutive live requests finished in one conversation using the final compiled release. Startup available RAM was 4,819 MiB; minimum observed available RAM across the sequence was 2,844 MiB (the final reminder). The explicit visual pass took 18.56 s, the subsequent cold arithmetic inference 15.26 s, preference write 4.06 s, recall 1.43 s and reminder 3.28 s. Simple time and identity commands took 0.04-0.06 s. Following these measurements, simple arithmetic, preference and reminder actions were routed directly through native deterministic operations.

Final deterministic post-restart calls: arithmetic 0.04 s, preference storage 0.08 s, actual model identity 0.06 s; 4,529 MiB available RAM after the calls.

Onboarding repair: the existing production HUD build and all 164 frontend tests passed using installed dependencies. The Edge regression also passed at 1280 × 720 and 400 × 460. It performs no inference or voice recording. The Ollama service was restored using the existing model directory, and its running-model list was empty after testing. Available system RAM varied from 4,745 MiB during troubleshooting to approximately 1,003 MiB after the browser tests. The tour does not require loading a language model.

## CUDA qualification & sprint benchmarks — 2026-12-25

- **Hardware**: Windows 11, 15.23 GiB RAM, NVIDIA GeForce RTX 3050 6GB Laptop GPU (driver `591.80`, 6,144 MiB VRAM, 6,001 MiB free idle).
- **Per-backend CUDA status** (measured directly, not assumed from toolkit version):
  - **Ollama `0.40.16` (`llamacpp` runner)**: **100% GPU offload verified** (`qwen3.5:4b`, 3.1 GB resident in VRAM).
  - **PyTorch `2.13.0+cpu`**: `cuda=False` (CPU-only wheel).
  - **CTranslate2 `4.7.1` / Faster-Whisper `1.2.1`**: reports `cuda_devices=1`, **but `cublas64_12.dll` is absent**, so Whisper remains recommended on `cpu/int8`.
  - **ONNX Runtime `1.23.2`**: `['AzureExecutionProvider', 'CPUExecutionProvider']`.
  - **OCR libraries** (`easyocr`, `pytesseract`, `rapidocr_onnxruntime`): not installed; screen perception uses native Windows UI Automation + opt-in local Qwen vision.

| Backend / Test | Cold / Warm | Total (s) | TTFT (s) | Tokens | tok/s | Peak VRAM | Peak GPU Util | RAM Avail After |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Ollama `qwen3.5:4b` `GPU_AUTO` (`num_ctx=2048`, `num_predict=64`, `temp=0`) | Cold | 15.88 | 13.06 | 30 | 31.5 | 3,681 MiB | 89% | 1,016 MiB |
| Ollama `qwen3.5:4b` `GPU_AUTO` (`num_ctx=2048`, `num_predict=64`, `temp=0`) | Warm | 3.17 | 0.45 | 30 | 28.9 | 3,681 MiB | 95% | 855 MiB |
| Ollama `qwen3.5:4b` `CPU_ONLY` (`num_gpu=0`) | Skipped | — | — | — | — | — | — | Guarded (<1,600 MiB free RAM) |
| Gemini `gemini-3.1-flash-lite` health check (`/v1beta/models`) | Live | 0.69 | — | — | — | — | — | 42 models listed (HTTP 200) |
| Gemini `gemini-3.1-flash-lite` public prompt | Live | 8.39 | — | — | — | — | — | HTTP 200, clean spoken English |
| ElevenLabs `Matilda` (`XrExE9yKIg1WjnnlVkGX`, `eleven_flash_v2_5`) preview WAV | Live | 9.41 | — | — | — | — | — | 280,912 bytes WAV |

Host RAM started at 1,696 MiB free (`87.3%` used by external processes). `echo_resources.py` enforces admission control (`1,800 MiB` cold / `1,024 MiB` warm / `600 MiB` critical / `1,200 MiB` browser / `2,100 MiB` vision) and prevents idle unloading while an inference is active.

## Autonomous capability & planner latency benchmarks — 2026-12-25

Measured on Windows 11, 15.23 GiB RAM (`1,358 MiB` free, `91.3%` used, `pressure_level: elevated`), RTX 3050 6GB (`0 / 6,144 MiB` VRAM used, `6,001 MiB` free), Python 3.12.16:

| Operation | Samples (n) | Avg (ms) | Median (ms) | P95 (ms) | Notes |
| --- | --- | --- | --- | --- | --- |
| `intent_classify` | 20 | 0.00 | 0.00 | 0.00 | Regex deterministic classifier |
| `arithmetic_route` | 20 | 0.11 | 0.01 | 0.02 | Deterministic routing |
| `capabilities_route` | 20 | 0.01 | 0.01 | 0.01 | Deterministic routing |
| `split_steps_compound` | 20 | 0.03 | 0.01 | 0.01 | Preserves atomic browser commands |
| `resource_snapshot_cached` | 5 | 392.74 | 0.13 | 1,962.91 | Cold `nvidia-smi` on sample 1; cached 0.13 ms |
| `cuda_capabilities` | 3 | 2,649.47 | 6.37 | 7,935.69 | Cold `torch`/`ctranslate2` import on sample 1 |

Process footprint during benchmark: `234 MiB` RSS, `565 MiB` private working set.

## Phase 1 typed-tool benchmark harness (`scripts/echo_benchmark.py -n 10`) — 2026-12-25

Measured on Windows 11 (`10.0.26200`), Python `3.12.16`, RTX 3050 6GB (`0 / 6,144 MiB` VRAM used, `6,001 MiB` free), host RAM `1,651 -> 1,631 / 15,599 MiB` free (`45 MiB` harness RSS, `32 MiB` private):

| Tool / Benchmark | n | Avg (ms) | Median (ms) | P95 (ms) | OK Rate | Verified Rate | LLM Calls |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `intent_classify` | 10 | 0.004 | 0.003 | 0.015 | 1.0 | 1.0 | 0 |
| `tool_arithmetic` | 10 | 0.397 | 0.015 | 3.736 | 1.0 | 1.0 | 0 |
| `tool_create_folder` | 10 | 0.941 | 0.680 | 3.170 | 1.0 | 1.0 | 0 |
| `tool_write_file` (incl. SHA-256) | 10 | 2.738 | 2.669 | 4.373 | 1.0 | 1.0 | 0 |
| `tool_read_file` | 10 | 3.532 | 2.283 | 15.059 | 1.0 | 1.0 | 0 |
| `tool_system_status` | 10 | 39.147 | 0.213 | 388.625 | 1.0 | 1.0 | 0 |

Note: `launch-echo.cmd` already caps `ULTRON_NUM_CTX=3072` (well below the 8,192 cap recommended in the independent audit) and `ULTRON_LOCAL_KEEP_ALIVE=20s`. Also confirmed `kokoro 0.9.4` and `openwakeword` are **already installed** in `.venv`.

## Milestone 1 after-integration benchmarks — 2026-12-25

Measured on Windows 11 (`10.0.26200`), Python `3.12.16`, RTX 3050 6GB Laptop GPU (`0 / 6,144 MiB` VRAM used, `6,001 MiB` free, `vram_owner=""`), host RAM `2,949–2,989 / 15,599 MiB` free (`pressure_level: ok`, `recommended_backend: cuda`).

### `python -m benchmarks.run` (M0 before → M1 after)

| Scenario | Router ms (before → after) | Exec ms (before → after) | Verify ms (before → after) | Total ms (before → after) | LLM Calls | Verified |
| --- | --- | --- | --- | --- | ---: | --- |
| `open_notepad` | `0.122 → 0.168` | `149.819 → 154.501` | `0.015 → 0.032` | `180.179 → 187.716` | 0 | `true` |
| `chrome_youtube_search` *(route-only)* | `0.092 → 0.097` | `0.004 → 0.004` | `0.0 → 0.0` | `0.178 → 0.219` | 0 | `true` |
| `arithmetic` | `0.139 → 0.138` | `0.062 → 11.532`* | `0.0 → 0.0` | `0.235 → 11.832`* | 0 | `true` |
| `file_roundtrip` | `0.103 → 0.139` | `15.283 → 19.16` | `0.0 → 0.0` | `20.235 → 24.372` | 0 | `true` (`sha256_match=True`) |

*First-call `arithmetic` latency reflects one-time cold import of `owner_lock` and `ultron_safety` inside the new `echo_tools.execute()` Guardian gate; steady-state median in `echo_benchmark.py` is `0.147 ms`.

### `scripts/echo_benchmark.py -n 10` (18 registered tools, M0 → M1 median ms)

| Tool / Benchmark | n | Avg (ms) | Median (M0 → M1 ms) | P95 (ms) | OK / Verified | LLM Calls |
| --- | ---: | ---: | --- | ---: | --- | ---: |
| `intent_classify` | 10 | 0.002 | `0.002 → 0.001` | 0.009 | `1.0 / 1.0` | 0 |
| `tool_arithmetic` | 10 | 0.163 | `0.016 → 0.147` | 0.235 | `1.0 / 1.0` | 0 |
| `tool_create_folder` | 10 | 0.915 | `0.771 → 0.855` | 1.512 | `1.0 / 1.0` | 0 |
| `tool_write_file` (fresh + SHA-256 + overwrite guard) | 10 | 2.519 | `2.036 → 2.377` | 3.242 | `1.0 / 1.0` | 0 |
| `tool_read_file` | 10 | 1.463 | `1.307 → 1.439` | 1.843 | `1.0 / 1.0` | 0 |
| `tool_system_status` | 10 | 0.338 | `0.108 → 0.296` | 0.679 | `1.0 / 1.0` | 0 |

- **Planner overhead (`echo_planner.execute_plan`, `n=20`, no-op step)**: `avg=0.0235 ms`, **`median=0.0093 ms`**, `p95=0.0268 ms`.
- **Memory footprint**: benchmark harness `44 → 45 MiB` RSS / `33 MiB` private; full live acceptance process (FastAPI + Playwright Chrome worker before close) `57 → 265 MiB` RSS / `44 → 592 MiB` private; host RAM `2,989 → 2,885 MiB` free; GPU `0 / 6,144 MiB` used (`6,001 MiB` free).

## Milestone 2 voice, browser & cancellation benchmarks — 2026-12-25

Measured on Windows 11 (`10.0.26200`), Python `3.12.16`, RTX 3050 6GB Laptop GPU (`0 / 6,144 MiB` VRAM used, `6,001 MiB` free, `ollama ps` empty), host RAM `2,714–2,928 / 15,599 MiB` free.

- **TTS** (full breakdown in [TTS_BENCH.md](file:///d:/echo-lite/docs/TTS_BENCH.md)):
  - **Windows SAPI** offline: cold init `791.3 ms`; warm median short **`73.6 ms`**, medium **`92.2 ms`**, long **`147.4 ms`** (`~100%` single-core CPU burst, RSS `278–280 MiB`).
  - **ElevenLabs Matilda** full WAV: median short `2,693.8 ms`, medium `1,529.9 ms`, long `11,270.5 ms`.
  - **ElevenLabs Matilda** PCM stream (`pcm_s16le_24000_mono`): median TTFA short **`1,421.4 ms`**, medium **`1,228.5 ms`**, long **`523.6 ms`** (**21.5× faster TTFA** on long text; total `1,775.4–2,749.4 ms`, 26–193 chunks, RSS `287.1 MiB`). Real `uvicorn` HTTP end-to-end check (`"ECHO Lite is ready."`): `first_chunk_ms=6,590.5 < total_ms=6,898.3` (`16` chunks, `62,416` bytes, `first_before_total=true`; upstream latency varies, one transient `16.2 s` 0-chunk stall observed).
  - **Kokoro 0.9.4**: **BLOCKED** (0-byte `.incomplete` blob in HF cache; no weights downloaded; `synthesize_stream()` implemented & unit-tested).
- **Speech cancellation (`SpeechSessionManager`, `n=50`)**: **`p50=0.002 ms`**, **`p95=0.006 ms`**, **`worst=0.013 ms`** (target `< 300 ms`).
- **Live Gemini health (`gemini-3.1-flash-lite`)**: HTTP 200, **`639 ms`**, 42 models available.
- **Live Playwright Chrome vs Edge (14 checks each, post-SPA-fix)**:
  - Chrome: YouTube search `3,510 ms`, first result `510 ms`, play/verify `3,271 ms` (playback advancing), tab switch `31 ms`, identity `29–37 ms`, recovery `2,086 ms`.
  - Edge: YouTube search `9,780 ms`, first result `735 ms`, play/verify `12,775 ms` (video reached; pre-roll ad honestly reported unverified), tab switch `38 ms`, identity `19–20 ms`, recovery `2,132 ms`.
