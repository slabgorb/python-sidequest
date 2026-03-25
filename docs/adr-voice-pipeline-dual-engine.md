# ADR: Voice Pipeline — Dual-Engine TTS with Per-Character Routing

**Status:** Superseded
**Date:** 2026-03-20 (retrospective)
**Superseded by:** [ADR: Kokoro TTS](adr-kokoro-tts.md) — Kokoro replaces XTTS as primary engine; Piper retained as fallback.

## Context

SideQuest narrates the game aloud via text-to-speech. Different moments need different quality levels: routine narration should be fast and responsive; a villain's dramatic monologue deserves high-quality voice synthesis. Additionally, different characters need different voices — the gruff innkeeper shouldn't sound like the elven scholar.

Two TTS engines are available locally on M3 Max:
- **Piper** — fast (~50ms/sentence), low quality, CPU-only, 50+ pre-trained voices
- **XTTS v2** — slow (~2-5s/sentence), high quality, GPU-accelerated, voice cloning capable

## Decision

**A `VoiceRouter` selects between Piper (fast) and XTTS (quality) per text segment based on narrative weight and character identity. Voice presets are defined in the genre pack's `voice_presets.yaml`.**

### Architecture

```
Narrative Text
  → VoiceParser (extracts dialogue + narration segments)
  → TextSegmenter (splits into TTS-sized chunks)
  → VoiceRouter (selects engine + voice per segment)
      → Piper (fast, low quality)
      → XTTS (slow, high quality)
  → AudioEffects (pitch, reverb, post-processing)
  → VoiceMixer
  → Audio output (local speaker or Discord voice)
```

### Routing Logic

| Segment Type | Engine | Why |
|-------------|--------|-----|
| General narration | Piper | Speed — keep the game responsive |
| Routine NPC dialogue | Piper | Fast voice, distinct from narrator |
| Major NPC dialogue | XTTS | Quality — important characters deserve rich voice |
| Villain monologue | XTTS | Drama — cost scales with narrative weight |
| Combat callouts | Piper | Speed — combat pacing can't wait for XTTS |
| Inner thoughts / flavor | Piper | Brief, atmospheric, doesn't need quality |

The router uses `narrative_weight` (see ADR: Diamonds and Coal) when available, and segment type as a fallback.

### Genre Pack Voice Presets

```yaml
# voice_presets.yaml
narrator:
  engine: piper
  model: en_US-lessac-medium
  speed: 1.0

archetypes:
  warrior:
    engine: piper
    model: en_US-ryan-medium
    pitch_shift: -0.2
  scholar:
    engine: xtts
    reference_audio: voices/scholar_sample.wav
    speed: 0.95
  villain:
    engine: xtts
    reference_audio: voices/villain_sample.wav
    effects:
      reverb: 0.3
      pitch_shift: -0.1
```

The VoiceRegistry maps character archetypes to voice presets at session start. When a character speaks, the registry resolves their archetype to a voice configuration.

### Audio Ducking Integration

When voice narration plays, the AudioMixer ducks the music channel:

```
Voice starts → music volume drops -12dB
Voice ends → music volume fades back to normal (configurable crossfade)
```

This is already implemented in the AudioMixer's ducking system. The voice pipeline signals start/stop via callbacks.

### Discord Voice Adapter

The same voice pipeline feeds Discord voice channels via `DiscordVoiceAdapter`:

```
VoiceMixer → PCM stream → FFmpeg → Opus encoding → Discord voice channel
```

The adapter implements the `AudioBackend` ABC, so the voice pipeline is agnostic about where audio goes.

## Alternatives Considered

**1. XTTS only (high quality everywhere)**
Rejected. Too slow for responsive gameplay. A 3-sentence narration at ~3s/sentence = 9 seconds of TTS latency. Players would disable voice.

**2. Piper only (fast everywhere)**
Rejected. Piper voices sound robotic for dramatic moments. The quality difference is stark for long dialogue.

**3. Cloud TTS (ElevenLabs, Azure)**
Rejected. Adds external dependency, latency, and cost. Local models run on M3 Max with plenty of headroom.

**4. Single engine with quality parameter**
Rejected. The engines have fundamentally different architectures. A quality slider doesn't capture the difference between Piper's concatenative synthesis and XTTS's neural voice cloning.

## Consequences

**Positive:**
- Fast narration for routine content (Piper: ~50ms)
- Rich voices for dramatic moments (XTTS: voice cloning quality)
- Per-character voice identity via genre pack presets
- Cost scales with drama — expensive TTS only for important moments
- Discord voice integration via AudioBackend ABC
- All local — no cloud dependencies or API costs

**Negative:**
- Two TTS engines to install and maintain
- XTTS requires GPU memory (~2GB) — competes with image generation
- Voice preset authoring requires audio samples for XTTS
- Routing decisions are heuristic — sometimes the wrong engine is chosen
- Piper → XTTS transitions can be jarring if voice quality jumps mid-scene
