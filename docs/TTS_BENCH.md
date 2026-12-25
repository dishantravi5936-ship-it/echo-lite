# ECHO Lite — TTS Benchmark Report (`docs/TTS_BENCH.md`)

Measured on Windows 11 (`10.0.26200`), Python `3.12.16`, RTX 3050 6GB Laptop GPU (`0 / 6,144 MiB` VRAM used, `6,001 MiB` free), `HF_HUB_OFFLINE=1` (2026-12-25, Milestone 2).

## 1. Test Utterances
- **Short**: `"Done. Notepad is open."`
- **Medium**: `"I found three Python tutorials on YouTube and opened the first result in Chrome."`
- **Long**: 3-sentence baseline summary (278 characters).

## 2. Benchmark Results (Median / P95 / Worst-Case)

| Provider | Mode | Utterance | n | First Audio (ms) med / p95 / worst | Total (ms) med / p95 / worst | Output Bytes | Chunks | Format | Budget |
| --- | --- | --- | ---: | --- | --- | ---: | ---: | --- | --- |
| **Kokoro 0.9.4** | Offline | All | 0 | — | — | 0 | — | — | **BLOCKED** (only `config.json` + 0-byte `.incomplete` blob in HF cache; no weights downloaded) |
| **Windows SAPI** | Offline (cold init) | Short | 1 | `791.3` | `791.3` | 141,350 | 1 | WAV | **PASS** (< 1,000 ms) |
| **Windows SAPI** | Offline (warm) | Short | 3 | **`73.6`** / `75.5` / `75.5` | `73.6` / `75.5` / `75.5` | 141,350 | 1 | WAV | **PASS** (< 1,000 ms) |
| **Windows SAPI** | Offline (warm) | Medium | 3 | **`92.2`** / `225.6` / `225.6` | `92.2` / `225.6` / `225.6` | 239,438 | 1 | WAV | **PASS** (< 1,000 ms) |
| **Windows SAPI** | Offline (warm) | Long | 3 | **`147.4`** / `256.2` / `256.2` | `147.4` / `256.2` / `256.2` | 777,594 | 1 | WAV | **PASS** (< 1,000 ms) |
| **ElevenLabs Matilda** (`XrExE9yKIg1WjnnlVkGX`, `eleven_flash_v2_5`) | Full WAV | Short | 2 | `2,693.8` / `3,976.1` / `3,976.1` | `2,693.8` / `3,976.1` / `3,976.1` | 98,125 | 1 | WAV | MISSED (> 2,500 ms) |
| **ElevenLabs Matilda** | Full WAV | Medium | 2 | `1,529.9` / `1,574.3` / `1,574.3` | `1,529.9` / `1,574.3` / `1,574.3` | 226,299 | 1 | WAV | PASS |
| **ElevenLabs Matilda** | Full WAV | Long | 2 | `11,270.5` / `12,297.0` / `12,297.0` | `11,270.5` / `12,297.0` / `12,297.0` | 788,036 | 1 | WAV | MISSED (> 2,500 ms) |
| **ElevenLabs Matilda** | **PCM Stream (`/stream`, `optimize_streaming_latency=3`)** | Short | 2 | **`1,421.4`** / `1,520.4` / `1,520.4` | `2,348.3` / `2,532.5` / `2,532.5` | 105,883 | 26 | `pcm_s16le_24000_mono` | **PASS** (< 2,500 ms) |
| **ElevenLabs Matilda** | **PCM Stream (`/stream`)** | Medium | 2 | **`1,228.5`** / `1,540.0` / `1,540.0` | `2,749.4` / `3,586.3` / `3,586.3` | 218,453 | 53 | `pcm_s16le_24000_mono` | **PASS** (< 2,500 ms) |
| **ElevenLabs Matilda** | **PCM Stream (`/stream`)** | Long | 2 | **`523.6`** / `604.4` / `604.4` | **`1,775.4`** / `2,284.0` / `2,284.0` | 791,336 | 193 | `pcm_s16le_24000_mono` | **PASS** (21.5× faster TTFA vs full WAV!) |

## 3. Streaming vs. Chunked vs. Full-File Distinction
- **Windows SAPI**: **full-file local WAV** (no synthesis streaming; fast enough locally at `73.6–147.4 ms` warm / `791.3 ms` cold).
- **ElevenLabs `/v1/text-to-speech/{voice_id}/stream` (`POST /v1/ultron/speak/stream`)**: **true synthesis + chunked HTTP PCM streaming** (`4,096`-byte `pcm_s16le_24000_mono` chunks). Desktop `Mouth._play_pcm_stream()` writes chunks directly to `sounddevice.RawOutputStream` as they arrive.
  - Real `uvicorn` HTTP proof (`"ECHO Lite is ready."`): `status=200`, `provider=elevenlabs-stream`, **`first_chunk_ms=6590.5 < total_ms=6898.3`** (`16` chunks, `62,416` bytes, **`first_before_total=true`**). Note: cloud TTFA varies with upstream latency (`523.6–6,590.5 ms` observed; one transient `16.2 s` 0-chunk stall triggered the SAPI fallback path).
- **Kokoro 0.9.4 (`KokoroTTSBackend.synthesize_stream`)**: **implemented & unit-tested** (yields `pcm_s16le_24000_mono` per segment, honors `cancel_event`), but live offline synthesis remains **BLOCKED** (0-byte `.incomplete` blob in HF cache).
- **Browser HUD (`/v1/ultron/speak`)**: sentence-level delivery (each sentence fetched as complete WAV; HTTP 204 muted/DND now skips `playBrowser` fallback cleanly).

## 4. Resource Footprint
- Process RSS: `258 MiB` before → `277.8–279.7 MiB` during SAPI (`~100%` single-core CPU burst) → `287.1 MiB` after ElevenLabs (`2,714 MiB` free system RAM, `0 / 6,144 MiB` VRAM used).
- Error recovery: any failure in ElevenLabs streaming falls back cleanly to offline Windows SAPI. Zero API keys logged.

## 5. Cancellation Latency (`SpeechSessionManager`, Class G target: < 300 ms)
- Automated session cancellation (`n=50`): **`p50 = 0.002 ms`**, **`p95 = 0.006 ms`**, **`worst = 0.013 ms`** (**PASS**).
- `POST /v1/echo/stop` & `POST /v1/echo/cancel` atomically cancel the active speech session and invoke HTTP stream abort hooks (`resp.close()`).
- Physical speaker barge-in / audible cutoff test: **OWNER TEST REQUIRED**.

## 6. Kokoro Offline Status
- `kokoro 0.9.4` package is installed in `.venv`, **but** `C:\Users\Admin\.cache\huggingface\hub\models--hexgrad--Kokoro-82M\blobs\` contains only a **0-byte `.incomplete` blob** alongside `config.json` (`2,351 bytes`). No complete `.pth` weights exist on `C:` or `D:`. Per project rules (no unapproved large model downloads), Kokoro remains **BLOCKED** until owner authorizes downloading the ~327 MB `Kokoro-82M` weights.
