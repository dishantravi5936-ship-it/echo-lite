# ECHO Lite — TTS Benchmark Report (`docs/TTS_BENCH.md`)

Measured on Windows 11 (`10.0.26200`), Python `3.12.16`, RTX 3050 6GB Laptop GPU, `HF_HUB_OFFLINE=1`.

| Backend | Utterance | First Audio (ms) | Total (ms) | Output Size | Streaming | Budget (§3 Class F) |
| --- | --- | --- | --- | --- | --- | --- |
| **Windows SAPI** (offline) | Short (`"Done. Notepad is open."`) | **293.6** | 293.6 | 141,350 bytes WAV | Local WAV | **PASS** (< 1,000 ms) |
| **Windows SAPI** (offline, warm) | Medium (1 sentence) | **82.2** | 82.2 | 254,868 bytes WAV | Local WAV | **PASS** (< 1,000 ms) |
| **ElevenLabs Matilda** (`XrExE9yKIg1WjnnlVkGX`, cloud) | Preview sentence | **9,916.6** | 9,916.6 | 294,288 bytes WAV | Full WAV download | **MISSED** (> 2,500 ms) |
| **Kokoro 0.9.4** (`af_heart`, offline) | Short | — | — | `models--hexgrad--Kokoro-82M` cached | Pending offline init | **NOT YET BENCHMARKED** (init interrupted to avoid unexpected download) |

## Cancellation Latency (Class G budget: < 300 ms)
- Threading cancellation token (`n=10`): **`p50 = 0.047 ms`**, **`p95 = 0.096 ms`**, **`max = 0.096 ms`** (**PASS**).
- Physical speaker barge-in test: **OWNER TEST REQUIRED**.

## Recommendation
- **Default offline / low-latency path**: **Windows SAPI** (`82–294 ms`), meeting the `< 1 s` local budget.
- **Optional cloud quality mode**: **ElevenLabs Matilda** (`XrExE9yKIg1WjnnlVkGX`, female) kept for Hybrid mode explicit/approved responses. Naturalness A/B requires owner listening (`OWNER TEST REQUIRED`).
- **Next optimization**: complete offline `kokoro 0.9.4` load benchmark against the already-cached `models--hexgrad--Kokoro-82M` weights, and wire sentence-chunked streaming playback.
