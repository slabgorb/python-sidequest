# PRD: Voice Synthesis Upgrade

**Status:** Draft
**Author:** BA (Arthur Nudge)
**Date:** 2026-03-21
**Epic:** TBD

## Problem Statement

The narrator voice system currently uses Piper TTS (`en_US-lessac-medium`) — fast and reliable, but flat. Voices lack emotional range, resonance, and timbral variety. For an AI Dungeon Master, voice is a primary immersion channel: a dragon's threat should *sound* menacing, a dying NPC should *sound* strained, and a tavern storyteller should *sound* warm.

Piper delivers intelligibility. The game needs *character*.

### What Players Experience Today

- All narration sounds the same regardless of scene mood
- NPCs share a single voice with no distinguishing characteristics
- No paralinguistic expression (laughter, sighs, gasps)
- Pacing is good (~50-100ms per line) — this must be preserved

### Known Bug

TTS in the TUI appears to only speak a portion of the narration text — likely only the last segment. Probable race condition in the playback pipeline. This should be fixed as part of the voice upgrade work (see "Fix TUI TTS truncation" in Phase 0).

## Target Hardware

- Apple M3 Max, 128GB unified memory, 40-core GPU
- 400GB/s memory bandwidth
- macOS Sequoia 15.4.1
- Storage: ~600GB free

This machine can run any TTS model that fits in memory. The constraint is Apple Silicon compute throughput, not RAM.

## Success Metrics

| Metric | Current (Piper) | Target | Hard Limit |
|--------|----------------|--------|------------|
| Time to first audio (5s line) | ~100ms | <500ms | <1000ms |
| Distinct NPC voices per session | 1 | 6+ | — |
| Emotion expressiveness | None | Punctuation-inferred prosody | — |
| Memory footprint (TTS) | ~100MB | <4GB | <10GB |
| Player-perceived pacing impact | None | Imperceptible | Noticeable = fail |

**The hard rule:** If a voice upgrade makes players wait noticeably longer for narration, it's a regression regardless of quality improvement.

## Competitive Analysis: TTS Engines

### Tier 1: Real-Time on Apple Silicon

| Engine | Latency (5s, M3 Max) | Quality | Voices | Expressiveness | License |
|--------|---------------------|---------|--------|---------------|---------|
| **Piper** | ~50-100ms | Medium | 1 per model | Low (noise params) | Apache 2.0* |
| **Kokoro** | ~150-200ms | High (#1 TTS Arena) | 54 + blending | Low-Med (punctuation) | Apache 2.0 |

*\*Note: main Piper repo archived Oct 2025. Active fork `OHF-Voice/piper1-gpl` is GPLv3.*

### Tier 2: Near-Real-Time (Pre-Render Viable)

| Engine | Latency (5s, M3 Max) | Quality | Expressiveness | License |
|--------|---------------------|---------|---------------|---------|
| **Chatterbox Turbo** | ~2-4s | High | Medium (emotion tags) | MIT (watermarked) |
| **F5-TTS** (MLX) | ~2-4s | Good | None (ref audio only) | MIT |
| **Orpheus** (MLX) | ~3-8s | Good | Medium (tags) | Apache 2.0 / Llama |

### Tier 3: Background/Asset Generation Only

| Engine | Latency (5s, M3 Max) | Quality | Expressiveness | Blocker |
|--------|---------------------|---------|---------------|---------|
| **Dia 1.6B** | ~10-20s | High | Rich (paralinguistics) | Too slow for live |
| **Zonos** | ~40s+ | Good | Excellent (8-dim emotion) | Too slow, abandoned |
| **Fish Speech S2** | Unknown on MPS | Best | Excellent (15K tags) | Commercial license req'd |

### Eliminated

| Engine | Reason |
|--------|--------|
| XTTS v2 (Coqui) | Company dead, license unnegotiable |
| Bark (Suno) | Minutes per line, no cloning, maintenance mode |
| StyleTTS 2 | Non-commercial license |
| Mars5 | 20GB+ VRAM, unclear license |

## Recommendation: Tiered Engine Architecture

### The Core Insight

No single engine satisfies both speed AND expressiveness on Apple Silicon today. The solution is a **tiered engine architecture** that matches engine weight to narrative weight — consistent with SOUL.md's "Cost Scales with Drama" principle.

### Tier Architecture

```
┌─────────────────────────────────────────────────┐
│                  Orchestrator                     │
│         (selects tier based on drama_weight)      │
├──────────┬──────────────┬────────────────────────┤
│  Tier 0  │    Tier 1    │       Tier 2           │
│  Piper   │   Kokoro     │  Chatterbox / Orpheus  │
│  <100ms  │   <300ms     │     2-8s pre-render    │
│          │              │                        │
│ Thinking │  Standard    │  Cinematic moments     │
│ sounds,  │  narration,  │  Boss speeches,        │
│ UI beeps │  NPC dialog  │  death scenes,         │
│          │              │  dramatic reveals       │
└──────────┴──────────────┴────────────────────────┘
```

**Tier selection uses the existing `drama_weight` from `DigestProcessor`:**
- `drama_weight < 0.30` → Tier 0 (Piper) — routine, fast, cheap
- `0.30 ≤ drama_weight ≤ 0.70` → Tier 1 (Kokoro) — standard narration
- `drama_weight > 0.70` → Tier 2 (pre-render) — cinematic, worth the wait

The Tier 2 engine is speculative: begin rendering when drama_weight rises, serve from cache if ready, fall back to Tier 1 if not. This mirrors the existing speculative pre-render pattern (Epic 30).

### Why Kokoro as Tier 1 (Not a Piper Replacement)

1. **Speed:** ~150-200ms on M3 Max — players won't feel the difference vs Piper
2. **Quality:** Ranked #1 on HuggingFace TTS Arena, significantly more natural than Piper
3. **54 voices + mathematical blending** — `0.7 * warrior_voice + 0.3 * elder_voice` gives NPC variety without voice cloning overhead
4. **2GB memory** — trivial on 128GB machine
5. **Apache 2.0** — no license concerns
6. **espeak-ng dependency** — already available via Homebrew
7. **ONNX path available** — `kokoro-onnx` avoids PyTorch dependency if desired

### Why Keep Piper as Tier 0

- Thinking sounds, UI feedback, and filler audio need <100ms
- Already integrated and working
- Zero additional memory
- GPLv3 concern on the fork is irrelevant — original Apache 2.0 Piper models still work

### Tier 2 Engine: Open Question

The Tier 2 slot is the least urgent and most fluid. Current best candidates:

- **Chatterbox Turbo** — emotion tags (`[laugh]`, `[sigh]`), MIT, but MPS memory leak concern for long sessions
- **Orpheus** (MLX) — emotion tags (`<laugh>`, `<gasp>`), but stale project (last commit Dec 2025)
- **Dia2** — streaming + rich paralinguistics, but needs CUDA

**Recommendation:** Defer Tier 2 engine selection. Implement the tier routing infrastructure with Tier 0 + Tier 1 first. The `SynthesisEngine` ABC makes adding a third engine trivial — the architecture is already right.

## Architecture Fit

The existing voice subsystem is well-designed for this upgrade:

| Component | Role in Upgrade |
|-----------|----------------|
| `SynthesisEngine` ABC | Add `KokoroEngine` alongside `PiperEngine` |
| `VoicePreset` | `model` field selects engine; `effects` chain stays |
| `SynthesisStream` | Lookahead concurrency works with any engine |
| `DigestProcessor` | `drama_weight` drives tier selection |
| `EffectsPresetLibrary` | Per-character audio effects (reverb, EQ) independent of engine |
| `CharacterEffectsRouter` | Maps characters → effects presets, unchanged |
| `TTSWorker` (media daemon) | Already has a Kokoro placeholder comment |
| `LocalVoiceAdapter` (TUI) | Consumes `AudioSegment` — engine-agnostic |
| `DiscordVoiceAdapter` | Same — consumes `AudioSegment` via `stream_voice()` |

**Key:** The adapters and stream infrastructure don't care which engine produced the audio. Only the engine selection layer changes.

### Voice Assignment Model

```yaml
# Genre pack voice config (proposed)
voices:
  narrator:
    engine: kokoro
    voice: af_heart        # Female, warm
    speed: 0.95
    effects: [intimate]

  npc_default:
    engine: kokoro
    voice: leo             # Male, authoritative
    effects: [bright]

  npc_villain:
    engine: kokoro
    voice: 0.6*leo+0.4*dan  # Blended: authority + casual menace
    effects: [dark]

  thinking_sound:
    engine: piper
    voice: en_US-lessac-medium
    effects: [dry]
```

## Scope

### Phase 0: Fix TUI TTS Truncation (Bug Fix)
- Investigate race condition in TUI voice playback
- Ensure full narration text is spoken, not just the last segment
- **Must fix before upgrading engines** — no point upgrading if text is being dropped

### Phase 1: Kokoro Integration (MVP)
- Implement `KokoroEngine` conforming to `SynthesisEngine` ABC
- Model manager for Kokoro voice download/cache (parallel to `PiperModelManager`)
- Engine selection in orchestrator (hardcoded Kokoro default, Piper fallback)
- Wire `TTSWorker` to Kokoro (replace placeholder)
- Assign distinct Kokoro voices to narrator vs NPCs
- Benchmark: confirm <500ms on M3 Max for standard narration

### Phase 2: Tier Routing
- Engine selector using `drama_weight` thresholds
- Speculative pre-render for high-drama text (reuse Epic 30 patterns)
- Genre pack voice configuration (YAML voice assignments per character role)
- Voice blending for NPC variety

### Phase 3: Tier 2 Engine (Future)
- Evaluate Chatterbox Turbo / Orpheus / Dia2 based on project health at that time
- Implement as third `SynthesisEngine`
- Pre-render pipeline for cinematic moments

### Explicitly Out of Scope
- Cloud TTS APIs (ElevenLabs, etc.) — local-only per project philosophy
- Voice cloning from player audio — privacy concerns, complexity
- SSML support — none of the viable engines support it well
- Real-time pitch/timbre manipulation during playback — post-processing effects handle this

## Risks

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Kokoro quality disappoints in practice | Low | Medium | Benchmark with actual game narration before committing; Piper fallback always available |
| espeak-ng dependency breaks on macOS updates | Low | Low | kokoro-onnx path avoids this; monitor Homebrew |
| Piper repo archival leads to bitrot | Medium | Low | Models are static ONNX files; engine code is simple; GPLv3 fork exists if needed |
| Tier 2 engine landscape shifts | High | Low | Architecture is engine-agnostic; defer selection until needed |
| Voice blending produces uncanny results | Medium | Low | Fall back to single voices; blending is additive, not required |

## Open Questions

1. **Should Kokoro voices be assigned per-character in the genre pack YAML, or per-archetype?** Per-character gives more control but couples voice assignment to world-building. Per-archetype (warrior, elder, trickster) is more reusable across worlds.

2. **Should the TUI and Discord paths share the same engine selection, or can Discord use a heavier engine?** Discord narration has more latency budget (network overhead already exists) and runs on the same machine.

3. **Voice blending ratios — should they be author-defined in genre packs or algorithmically derived from character traits?** The character model already has personality dimensions that could map to voice blend weights.

4. **Should the digest processor's drama_weight thresholds be configurable per genre pack?** A horror genre might want more cinematic TTS than a comedy genre.
