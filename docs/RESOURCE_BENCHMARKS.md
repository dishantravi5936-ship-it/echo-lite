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
