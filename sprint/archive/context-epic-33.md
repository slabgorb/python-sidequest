# Epic 33: Voice Interaction — Players Talk to the AI Narrator

## Overview

Epic 33 adds voice *input* to the SideQuest Discord bot — players speak in the voice channel instead of typing, and the AI Narrator responds with voiced narration. The voice *output* pipeline (TTS → Opus → Discord) is already fully built; this epic adds the reverse direction: Discord audio → STT → orchestrator.

**Priority:** P1
**Repo:** sidequest
**Stories:** 13 (38 points)
**PRD:** `sprint/planning/prd-voice-interaction.md`

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **PRD: Voice Interaction** (`sprint/planning/prd-voice-interaction.md`) | Full PRD — two-channel model, pipeline architecture, MVP scope, latency budget |
| **PRD: Discord Multiplayer** (`sprint/planning/prd-discord-multiplayer.md`) | FR31-37 (Phase 2 audio), FR14 (natural language input), FR27 (orchestrator routing) |
| **PRD: Asymmetric Narration** (`sprint/planning/prd-discord-asymmetric-narration.md`) | Stub — player secrets via DM, perception delivery in voice mode |

## Background

### Why This Epic Exists

SideQuest's Discord players currently type game actions as text messages. But tabletop RPGs are spoken games — SOUL.md says "Tabletop First, Then Better." Voice input removes the typing step and makes the experience closer to sitting at a table with a DM.

The group already plays on Discord with voice channel etiquette (natural turn-taking, no cross-talk). This epic upgrades them from text input to voice input on the same platform — a small UX leap with a large experience impact.

### Current State

The voice **output** pipeline is complete:
- `DiscordVoiceAdapter` streams TTS → Opus → Discord voice channel
- `SynthesisStream` provides concurrent TTS with 3-task lookahead
- Piper TTS (narration) + XTTS v2 (NPC voice cloning) are both wired
- `AudioMixer` handles 3-channel playback with ducking and crossfade
- Bot auto-joins voice channel on startup

What's missing is the **input** side: capturing player audio, transcribing it, and routing transcripts to the orchestrator.

### The Two-Channel Model

| Channel | Role | Analogy |
|---------|------|---------|
| **Voice channel** | Conversation — player speech in, Narrator voice out | Talking at the table |
| **Text channel** | Visual display — images, maps, transcript echo, dice rolls, inventory | Looking down at the table |

## Technical Architecture

### Pipeline Overview

```
Discord Voice Channel (48kHz stereo Opus per-user)
    │
    ├─ Bot's own stream ──→ FILTERED OUT (self-hearing prevention)
    │
    ├─ Player A stream ──→ VoiceReceiver ──→ AudioBuffer (per-user)
    │                                            │
    │                          [silence detected] ↓
    │                                     Opus→PCM→16kHz mono
    │                                            │
    │                                     mlx-whisper transcribe
    │                                            │
    │                                     TranscriptQueue
    │                                            │
    ├─ Player B stream ──→ (same pipeline)  ─────┤
    │                                            │
    │                          [debounce window: all players silent 3-5s]
    │                                            │
    │                                     Batch transcripts
    │                                            │
    │                              ┌─────────────┤
    │                              │             │
    │                    Text channel:      Orchestrator
    │                    transcript echo    (handle_player_input)
    │                    + listening         │
    │                    indicator           │
    │                                   ┌────┴────┐
    │                              Thinking     Agent
    │                              sound plays  pipeline
    │                                   │         │
    │                                   └────┬────┘
    │                                        │
    │                                   TTS response
    │                                        │
    └──────────────────────────── Voice channel (spoken narration)
```

### Component Architecture

#### 1. VoiceReceiver — `sidequest/discord/voice_receiver.py` (NEW)

The core input adapter. Uses `nextcord-ext-listening` to capture per-user audio streams from the voice channel.

**Library choice: `nextcord-ext-listening`**
- Extends nextcord's VoiceClient with `listen()`, `pause_listening()`, `resume_listening()`
- Provides `AudioSink` base class with `on_audio()` callback for streaming chunks
- Per-user separation via SSRC (Synchronization Source) — each speaker gets their own stream
- Multiprocessing-based for efficient real-time processing
- Installable: `pip install nextcord-ext-listening` (v0.0.3, compatible with nextcord 3.x)

**Why not other options:**
- `nextcord.ext.voicerecording` — Not present in nextcord 3.1.1 (was in an older branch)
- Migration to pycord — Unnecessary; nextcord has a working solution
- Custom UDP handler — Over-engineering when a library exists

**Key class:**
```python
class VoiceReceiver:
    """Captures per-player audio from Discord voice channel."""

    def __init__(self, bot: SidequestBot, transcriber: WhisperTranscriber):
        ...

    async def start_listening(self, voice_channel) -> None:
        """Begin capturing audio via nextcord-ext-listening."""

    async def stop_listening(self) -> None:
        """Stop capturing audio."""

    # Internal: custom AudioSink subclass routes chunks to per-user buffers
```

**Self-hearing prevention:** Filter audio by SSRC — the bot's own user ID is known. Drop any audio from the bot's SSRC before it reaches the transcription pipeline.

#### 2. AudioBuffer — `sidequest/discord/audio_buffer.py` (NEW)

Per-user audio accumulator with silence detection (VAD).

**Responsibilities:**
- Accumulate PCM chunks from VoiceReceiver, keyed by Discord user ID
- Detect silence (configurable threshold, default 1.5s)
- When silence detected → emit complete utterance as a single audio buffer
- Convert: 48kHz stereo Opus → PCM → 16kHz mono (Whisper's expected format)

**Audio conversion pipeline:**
```
Opus (48kHz stereo) → nextcord-ext-listening decodes to PCM
    → Downsample 48kHz → 16kHz (scipy.signal.resample or librosa)
    → Stereo → Mono (average channels)
    → numpy float32 array (Whisper's input format)
```

**VAD approach:** Simple energy-based silence detection for MVP. Measure RMS energy of each audio frame; if below threshold for `silence_duration_ms`, emit the accumulated buffer as a complete utterance.

#### 3. WhisperTranscriber — `sidequest/discord/whisper_transcriber.py` (NEW)

Async wrapper around the STT engine.

**Engine choice: `mlx-whisper`**

Critical finding from research: **faster-whisper is CPU-only on macOS** — no Metal/MPS support. On M3 Max with 128GB, mlx-whisper is the correct choice:
- Native Apple Silicon via MLX framework + Metal GPU acceleration
- 2-3x faster than alternatives on Apple Silicon
- Installs `mlx-metal` for GPU acceleration automatically
- Whisper Large model runs "essentially instantly" on M3 Max

**Why not faster-whisper:** CPU-only on macOS. Would waste the M3 Max's GPU.
**Why not whisper.cpp:** Good option but mlx-whisper benchmarks faster on Apple Silicon and has a cleaner Python API.

**Key class:**
```python
class WhisperTranscriber:
    """Async Whisper transcription using mlx-whisper on Apple Silicon."""

    def __init__(self, model_size: str = "large-v3"):
        ...

    async def transcribe(self, audio: np.ndarray, user_id: int) -> Transcript:
        """Transcribe audio buffer. Returns Transcript with text + user_id."""

    async def warm_up(self) -> None:
        """Pre-load model into GPU memory at startup."""
```

**Async execution:** mlx-whisper is synchronous. Run in `asyncio.get_event_loop().run_in_executor()` with a dedicated thread pool to avoid blocking the Discord event loop.

**Memory budget:** Whisper Large-v3 ≈ 3GB. With XTTS v2 (~2GB), Piper (<1GB), and SDXL (~6GB on the media daemon), total ML memory is ~12GB — well within the 80GB budget.

#### 4. TranscriptRouter — `sidequest/discord/transcript_router.py` (NEW)

Routes transcripts to the orchestrator with debounce batching and intent classification.

**Debounce window:** After all players are silent for N seconds (configurable, default 3s), collect all pending transcripts into a batch.

**Three-tier classification:** The orchestrator's LLM classifies each utterance:
- **Game action** → Route to `orchestrator.handle_player_input()`
- **Meta-reaction** ("That was awesome!") → Log as engagement signal, no response
- **Off-topic** ("Pass the chips") → Discard

**Speaker → character mapping:** Uses existing `MultiplayerSession.players` dict (`{player_id: Character}`) to map Discord user IDs to character names. The transcript becomes: `"{Character Name}: {utterance}"` before entering the orchestrator.

**Key interface — reuses existing orchestrator API:**
```python
# Existing interface — voice transcripts enter here
response = await orchestrator.handle_player_input(
    f"[PARTY ACTIONS]\n{character_name}: {transcript}"
)
```

This is the same interface used by `MultiplayerSession._resolve_turn()` (line 123 of `multiplayer_session.py`). No orchestrator changes needed.

#### 5. ThinkingSounds — `sidequest/discord/thinking_sounds.py` (NEW)

Immediate audio feedback while the LLM processes.

**Purpose:** When a game-relevant transcript is detected, immediately play a short "thinking" sound ("Hmm...", "Interesting...", "Let me see...") via the existing `DiscordVoiceAdapter.stream_voice()`. This fills the dead air between transcript completion and narrator response.

**Implementation:** Pre-synthesized audio clips (Piper TTS at startup) stored in memory. Random selection from pool. Played via the existing voice adapter — no new audio infrastructure needed.

#### 6. Integration Points (EXISTING — No Changes Required)

| Component | File | How Voice Input Connects |
|-----------|------|--------------------------|
| `SidequestBot` | `discord/bot.py` | Owns VoiceReceiver lifecycle; wires to orchestrator |
| `DiscordVoiceAdapter` | `discord/voice_adapter.py` | Plays TTS responses + thinking sounds (existing API) |
| `Orchestrator.handle_player_input()` | `orchestrator.py:917` | Receives transcript text — same interface as text input |
| `MultiplayerSession` | `game/multiplayer_session.py` | Player→Character mapping for voice transcripts |
| `SynthesisStream` | `voice/stream.py` | Has `cancel()` for future interrupt support |
| `VoiceRouter` | `voice/router.py` | Routes narrative to voice presets (unchanged) |

### Key Files — New vs Existing

| File | Status | Purpose |
|------|--------|---------|
| `sidequest/discord/voice_receiver.py` | **NEW** | Captures per-user audio via nextcord-ext-listening |
| `sidequest/discord/audio_buffer.py` | **NEW** | Per-user audio accumulation + VAD + format conversion |
| `sidequest/discord/whisper_transcriber.py` | **NEW** | mlx-whisper async wrapper |
| `sidequest/discord/transcript_router.py` | **NEW** | Debounce + classification + orchestrator routing |
| `sidequest/discord/thinking_sounds.py` | **NEW** | Pre-synthesized filler audio |
| `sidequest/discord/bot.py` | MODIFY | Add VoiceReceiver init + wiring |
| `sidequest/discord/voice_adapter.py` | UNCHANGED | Already handles all audio output |
| `sidequest/orchestrator.py` | UNCHANGED | `handle_player_input()` accepts text — voice transcripts are text |
| `sidequest/game/multiplayer_session.py` | UNCHANGED | Player mapping already exists |

### Dependency Graph (Story Order)

```
33-1 (Voice receive adapter)
  │
  ├──→ 33-6 (Self-hearing prevention) — filter bot audio from 33-1's streams
  │
  └──→ 33-2 (mlx-whisper integration)
        │
        ├──→ 33-3 (VAD + debounce) — needs audio buffer from 33-1, feeds 33-2
        │
        └──→ 33-4 (Transcript routing) — needs transcripts from 33-2
              │
              ├──→ 33-7 (Three-tier classification) — enriches routing from 33-4
              │
              ├──→ 33-5 (Transcript echo) — displays routed transcripts
              │
              └──→ 33-11 (End-to-end wiring) — connects all of the above
                    │
                    ├──→ 33-8 (Thinking sounds)
                    ├──→ 33-9 (Listening indicator)
                    └──→ 33-10 (Pipeline latency monitor)

Post-MVP (no dependencies on above):
  33-12 (Narrator-initiated engagement)
  33-13 (Emotion analysis)
```

### New Dependencies (packages to install)

| Package | Version | Purpose |
|---------|---------|---------|
| `nextcord-ext-listening` | 0.0.3 | Voice receive for nextcord |
| `mlx-whisper` | 0.4.3 | Speech-to-text on Apple Silicon |
| `mlx` | 0.31.1 | Apple ML framework (mlx-whisper dep) |
| `mlx-metal` | 0.31.1 | Metal GPU acceleration (mlx-whisper dep) |

**Note:** `scipy` (for audio resampling) is likely already installed. If not, add it.

## Cross-Epic Dependencies

**Depends on:**
- Epic 9 (Discord bot skeleton) — **Done.** Bot exists, voice channel join works.
- Epic 10 (Multiplayer turn engine) — **Done.** `MultiplayerSession` and player mapping exist.
- Epic 13 (Discord voice adapter) — **Done.** TTS output pipeline is complete.

**Depended on by:**
- Epic 33 post-MVP stories (33-12, 33-13) depend on the MVP pipeline from 33-1 through 33-11.
- Future asymmetric narration epic (PRD stub exists) — voice mode changes how perception-specific content is delivered.

**No blocking dependencies.** All prerequisites are complete. This epic can start immediately.
