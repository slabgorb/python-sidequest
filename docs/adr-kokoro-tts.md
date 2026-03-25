# ADR: Kokoro TTS Replaces XTTS as Primary Voice Engine

**Status:** Accepted
**Date:** 2026-03-25 (retrospective — implemented in Epic 34)
**Supersedes:** ADR: Voice Pipeline Dual Engine (Piper + XTTS)

## Context

The original voice pipeline used Piper (fast, low quality) and XTTS v2 (slow, high quality) with a VoiceRouter selecting between them based on narrative weight. Two problems emerged:

1. **XTTS latency kills pacing.** 2-5 seconds per sentence means a three-sentence villain monologue takes 6-15 seconds of dead air. Players alt-tab. The drama drains.

2. **XTTS voice cloning is fragile.** Quality depends on reference audio samples. Bad samples produce bad voices. Genre pack creators shouldn't need audio engineering skills to assign character voices.

3. **54 voices aren't enough — until they are.** Kokoro ships with 54 built-in voices across multiple languages and genders, plus voice blending for IDs above 54. That's enough to give every NPC archetype a distinct voice without any reference audio.

## Decision

**Kokoro TTS (`voice/kokoro.py`) is the primary synthesis engine. Piper is retained as a fallback for graceful degradation. XTTS is deprecated.**

### Why Kokoro

- **Quality comparable to XTTS, latency comparable to Piper.** Neural ONNX model runs on M3 Max GPU at near-realtime speed.
- **54 built-in voices** with consistent quality — no reference audio needed.
- **Voice blending** — voice IDs above 54 interpolate between existing voices, creating unlimited variations.
- **Streaming synthesis** — async iterator yields audio chunks as they're generated, enabling progressive playback.
- **24kHz sample rate** — higher than Piper's 16kHz, lower than XTTS's 48kHz. Good enough for game narration.

### Architecture

```
VoiceRouter
  ├── KokoroEngine (primary) — 54 voices, streaming, ONNX
  └── PiperEngine (fallback) — fast CPU-only, graceful degradation
```

The `VoiceRouter` tries Kokoro first. If Kokoro fails to load (missing model, GPU unavailable), it falls back to Piper. This follows the project's graceful degradation pattern.

### Voice Assignment

Genre packs map character archetypes to Kokoro voice IDs in `voice_presets.yaml`. The VoiceRegistry resolves character → voice preset → engine at runtime.

### TTS Service

`server/tts_service.py` wraps the voice pipeline for WebSocket delivery. Synthesized audio streams to the React client as binary WebSocket frames. The client plays them via Web Audio API.

## Consequences

- XTTS code remains in the codebase but is not used in any active voice routing path
- Genre packs should be updated to use Kokoro voice IDs instead of XTTS reference audio paths
- The `voice_presets.yaml` format is unchanged — only the engine field changes
- Voice blending opens up procedural NPC voice generation (future opportunity)
