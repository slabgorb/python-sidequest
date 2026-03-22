---
parent: context-epic-33.md
workflow: tdd
---

# Story 33-2: faster-whisper integration — async speech-to-text with per-player transcription

## Business Context

This story provides the speech-to-text engine that converts player audio into text the orchestrator can process. Without transcription, captured audio is just noise.

**Critical architectural decision:** Despite the story title saying "faster-whisper," research revealed that **faster-whisper is CPU-only on macOS** — no Metal/MPS support. On the M3 Max with 128GB, **mlx-whisper** is the correct choice:
- Native Apple Silicon via MLX framework + Metal GPU acceleration
- 2-3x faster than alternatives on Apple Silicon
- Whisper Large-v3 runs near-instantly on M3 Max

The story title is retained for traceability, but the implementation uses mlx-whisper.

## Technical Guardrails

### Key files to create

| File | Role |
|------|------|
| `sidequest/discord/whisper_transcriber.py` | Async wrapper around mlx-whisper for STT |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/agents/music_director.py` | Reference pattern for `_call_claude()` — shows the project's pattern for async subprocess wrappers. WhisperTranscriber follows a similar pattern: wrap a synchronous library call in async |
| `sidequest/discord/voice_receiver.py` | (Created in 33-1) Provides per-user audio buffers that this story consumes |
| `sidequest/voice/protocol.py` | `AudioSegment` model — shows the project's audio data model pattern (bytes + sample_rate + channels). The Whisper input should follow a similar data contract |

### Key dependency

**`mlx-whisper` (v0.4.3)** — Must be added to `pyproject.toml`. Pulls in `mlx` and `mlx-metal` automatically.

### Audio format conversion

Whisper expects **16kHz mono float32 numpy array**. Discord provides **48kHz stereo PCM** (via nextcord-ext-listening's Opus decoding).

Conversion pipeline in this story:
```python
import numpy as np
from scipy.signal import resample

# PCM bytes → numpy
audio_i16 = np.frombuffer(pcm_bytes, dtype=np.int16)
# Stereo → mono (average channels)
if channels == 2:
    audio_i16 = audio_i16.reshape(-1, 2).mean(axis=1).astype(np.int16)
# int16 → float32 (Whisper's format)
audio_f32 = audio_i16.astype(np.float32) / 32768.0
# 48kHz → 16kHz
target_length = int(len(audio_f32) * 16000 / 48000)
audio_16k = resample(audio_f32, target_length)
```

### Patterns to follow

- **`run_in_executor` for sync-to-async bridge.** mlx-whisper's `transcribe()` is synchronous and GPU-bound. Wrap in `asyncio.get_event_loop().run_in_executor(executor, ...)` with a dedicated `ThreadPoolExecutor(max_workers=1)` to avoid blocking the Discord event loop.
- **Warm-up at startup.** Load the model once in `warm_up()` and keep it in memory. Don't reload per-transcription.
- **Pydantic dataclass for Transcript result.** Return a structured `Transcript(text: str, user_id: int, duration_ms: float, confidence: float | None)` — not raw strings.

### What NOT to touch

- `sidequest/orchestrator.py` — No changes
- `sidequest/discord/voice_adapter.py` — Output side, unchanged
- VAD / silence detection — That's 33-3
- Transcript routing to orchestrator — That's 33-4

## Scope Boundaries

### In scope

- Create `WhisperTranscriber` class with `transcribe(audio: np.ndarray, user_id: int) -> Transcript`
- Add `mlx-whisper` to `pyproject.toml` dependencies
- Implement `warm_up()` to pre-load the Whisper model into GPU memory
- Implement `shutdown()` to release model resources
- Implement audio format conversion: 48kHz stereo PCM → 16kHz mono float32
- Async execution via `run_in_executor`
- Define `Transcript` Pydantic model (text, user_id, duration_ms, confidence)

### Out of scope

- Deciding *when* to transcribe (VAD triggers this — 33-3)
- Routing transcripts to the orchestrator (33-4)
- Streaming/chunked transcription (post-MVP enhancement)
- Model selection UI (hardcode "large-v3" for MVP)

## AC Context

- **AC1:** `WhisperTranscriber` can be instantiated and `warm_up()` loads the mlx-whisper model without error
- **AC2:** `transcribe()` accepts a numpy float32 array at 16kHz mono and returns a `Transcript` with the recognized text
- **AC3:** Audio format conversion correctly transforms 48kHz stereo PCM bytes to 16kHz mono float32
- **AC4:** `transcribe()` does not block the asyncio event loop (runs in executor)
- **AC5:** `shutdown()` releases model resources
- **AC6:** A 3-second audio clip of clear speech transcribes with reasonable accuracy (> 80% word accuracy)
- **AC7:** Unit tests verify format conversion, transcript model, and async execution pattern (mock mlx-whisper for unit tests; integration test with real model is acceptable as a slow test)

## Assumptions

- mlx-whisper 0.4.3 is compatible with Python 3.14 (dry-run install succeeded)
- scipy is available for resampling (or will be added as a dependency)
- Whisper Large-v3 model will be downloaded on first `warm_up()` call (~3GB)
- The M3 Max has sufficient GPU memory to run mlx-whisper alongside XTTS and SDXL (total ~12GB of 80GB budget)
