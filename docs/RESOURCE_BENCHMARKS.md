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
