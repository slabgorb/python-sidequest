# Epic 13: Discord Audio & Voice Channel

## Overview

Epic 13 routes the existing audio pipeline to Discord voice channels, transforming Sunday sessions from text-only Discord games into full-soundscape experiences with mood-appropriate background music, sound effects, and TTS narration with per-character voice presets. This is Phase 2 of the Discord multiplayer integration -- the audio companion to Phase 1's text-based turn engine (Epics 9-12). The existing AudioMixer, AudioInterpreter, voice synthesis infrastructure (Piper TTS, XTTS v2), and genre pack audio configuration are all built and tested; what remains is a Discord-specific adapter that encodes mixed audio as Opus via FFmpeg and streams it into a voice channel.

**Priority:** P2
**Repo:** sidequest
**Stories:** 7 (20 points)

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **PRD: Discord Multiplayer Integration** (`sprint/planning/prd-discord-multiplayer.md`) | FRs 31-37 (Audio & Voice), Phase 2 scope table, Design Decision: Voice Narration Length, Audio Infrastructure (Existing) |
| **ADR: Discord Multiplayer Architecture** (`docs/adr-discord-multiplayer.md`) | Component design, library choice (Nextcord), architectural principle (additive, not invasive) |

## Background

### Why This Epic Exists

Phase 1 of Discord multiplayer (Epics 9-12) delivers a functional text-based game: players join, submit actions, receive narration and images in DMs. But SideQuest already has a rich audio pipeline -- the AudioMixer manages three channels (music, SFX, ambience) with crossfade and ducking, the AudioInterpreter extracts mood and SFX cues from narrative text, the LibraryBackend resolves cues to genre pack audio files, and the voice synthesis stack (Piper for fast TTS, XTTS v2 for zero-shot voice cloning) can render narration as speech with per-character voice presets and effects chains. All of this currently plays through the local TUI via pygame.mixer. None of it reaches the Discord players.

Epic 13 bridges that gap. The AudioMixer's output -- already mixed, already ducked, already crossfaded -- needs a new output adapter that encodes to Opus and streams into a Discord voice channel via nextcord's voice client. The bot joins the voice channel when the session starts, and from that point forward, every mood change, sword clash, and narrated sentence plays through the players' headphones.

### Current State of Audio Infrastructure

The audio pipeline is split across two packages:

- **`sidequest/audio/`** -- File-based audio: `AudioCue` model, `AudioInterpreter` (narrative-to-cue extraction), `AudioMixer` (pygame.mixer with 3 channels), `AudioQueue` (async cue processing), `LibraryBackend` (genre pack file resolution). This handles music and SFX.
- **`sidequest/voice/`** -- Speech synthesis: `SynthesisEngine` ABC with Piper and XTTS backends, `VoiceRouter` (narrative text to speaker-preset pairs), `SynthesisStream` (concurrent streaming synthesis with cancellation), `AudioMixer` (numpy-based channel mixer with voice/ambience lanes), `EffectsPresetLibrary` and `CharacterEffectsRouter` (per-character voice effects).

Note: there are two AudioMixer classes. `sidequest/audio/mixer.py` is the pygame-backed mixer for file playback (music, SFX). `sidequest/voice/mixer.py` is a numpy-based mixer for compositing synthesized voice with ambience. The Discord voice adapter must unify their outputs into a single Opus stream.

### Design Decision: Full Narration First

The PRD explicitly states: try full TTS narration via voice channel first. Add "voice digest" mode (story 13-7) only if playtesting shows pacing suffers. The digest mode is scoped as a story but should not be over-engineered preemptively -- a simple LLM summarization call before synthesis is sufficient.

## Technical Architecture

### Component Diagram

```
Narrative Text (from Orchestrator)
       │
       ├──► AudioInterpreter ──► AudioCue(s) ──► AudioQueue
       │                                              │
       │                                    LibraryBackend.resolve()
       │                                              │
       │                                         file paths
       │                                              │
       └──► VoiceRouter ──► (text, VoicePreset) pairs │
                │                                     │
         SynthesisStream                              │
                │                                     │
           AudioSegments                              │
                │                                     │
                ▼                                     ▼
        ┌─────────────────────────────────────────────────┐
        │          DiscordVoiceAdapter (NEW — 13-1)       │
        │                                                 │
        │  Receives:                                      │
        │  - AudioSegments from voice synthesis           │
        │  - File paths from LibraryBackend               │
        │                                                 │
        │  Pipeline:                                      │
        │  PCM mixing ──► FFmpeg encode ──► Opus packets  │
        │                                                 │
        │  Implements: AudioBackend protocol               │
        └─────────────────────┬───────────────────────────┘
                              │
                              ▼
                 nextcord.VoiceClient.play()
                              │
                              ▼
                    Discord Voice Channel
```

### Key Files

| File | Status | Role |
|------|--------|------|
| `sidequest/audio/protocol.py` | Exists | `AudioBackend` ABC -- DiscordVoiceAdapter implements this |
| `sidequest/audio/models.py` | Exists | `AudioCue`, `AudioLane`, `AudioResult`, `MoodCategory` |
| `sidequest/audio/mixer.py` | Exists | pygame.mixer backend (3 channels: music, sfx, ambience) |
| `sidequest/audio/queue.py` | Exists | `AudioQueue` -- async cue processing, routes to mixer |
| `sidequest/audio/interpreter.py` | Exists | `AudioInterpreter` -- narrative text to AudioCue extraction |
| `sidequest/audio/library_backend.py` | Exists | `LibraryBackend` -- resolves AudioCues to genre pack file paths |
| `sidequest/voice/protocol.py` | Exists | `SynthesisEngine` ABC, `VoicePreset`, `AudioSegment` |
| `sidequest/voice/mixer.py` | Exists | numpy-based AudioMixer (voice + ambience channels, ducking) |
| `sidequest/voice/router.py` | Exists | `VoiceRouter` -- narrative to (text, VoicePreset) pairs |
| `sidequest/voice/stream.py` | Exists | `SynthesisStream` -- concurrent streaming TTS with cancellation |
| `sidequest/voice/presets.py` | Exists | `EffectsPresetLibrary`, `CharacterEffectsRouter` |
| `sidequest/voice/piper.py` | Exists | Piper TTS synthesis engine |
| `sidequest/voice/xtts.py` | Exists | XTTS v2 zero-shot voice cloning engine |
| `sidequest/discord/bot.py` | Exists | `SidequestBot` -- already has `intents.voice_states = True` |
| `sidequest/genre/models.py` | Exists | `AudioConfig` with `creature_voice_presets`, `mood_tracks`, `sfx_library` |
| `sidequest/discord/voice_adapter.py` | **New (13-1)** | `DiscordVoiceAdapter` -- AudioBackend impl for Discord voice |

### Data Flow Per Turn

1. **Orchestrator** produces narration text.
2. **AudioInterpreter** extracts `AudioCue` objects (mood/music + SFX) from the narration.
3. **AudioQueue** sends cues to `LibraryBackend`, which resolves to file paths in the genre pack's audio directory.
4. **VoiceRouter** segments narration into `(text, VoicePreset)` pairs, routing dialogue to character-specific presets and narration to the narrator preset.
5. **SynthesisStream** synthesizes each pair concurrently via Piper/XTTS, yielding `AudioSegment` objects.
6. **DiscordVoiceAdapter** (new) receives both file-based audio (music, SFX) and synthesized voice segments, mixes them with ducking (music ducks when voice/SFX plays), encodes to Opus via FFmpeg subprocess, and feeds the Opus stream to `nextcord.VoiceClient.play()`.

### Interface Contract: DiscordVoiceAdapter

The adapter must implement `AudioBackend` from `sidequest/audio/protocol.py`:

```python
class DiscordVoiceAdapter(AudioBackend):
    name = "discord_voice"

    async def play(self, cue: AudioCue) -> AudioResult: ...
    async def warm_up(self) -> None: ...
    async def shutdown(self) -> None: ...
    def supports_lane(self, lane: AudioLane) -> bool: ...
```

Additionally, it needs voice-specific methods not on the AudioBackend protocol:

- `async def connect(self, voice_channel) -> None` -- join the Discord voice channel via nextcord
- `async def disconnect(self) -> None` -- leave the voice channel
- `async def stream_voice(self, segments: AsyncIterator[AudioSegment]) -> None` -- stream synthesized TTS
- `def set_ducking(self, active: bool) -> None` -- duck music when voice/SFX plays

### FFmpeg Encoding Pipeline

Discord voice requires Opus-encoded audio at 48kHz stereo. The adapter must:

1. Accept PCM audio (from both file decoding and voice synthesis)
2. Resample to 48kHz if needed (voice synthesis outputs at 22050Hz by default)
3. Encode to Opus via FFmpeg subprocess (`-f s16le -ar 48000 -ac 2 -i pipe:0 -c:a libopus -f opus pipe:1`)
4. Feed Opus frames to nextcord's `VoiceClient` via a custom `nextcord.AudioSource` subclass

### Ducking Strategy (Story 13-6)

The existing `AudioMixer` (pygame) and voice `AudioMixer` (numpy) both implement ducking internally. For Discord, ducking must happen before Opus encoding:

- **Music channel** plays continuously at full volume
- When **voice narration** or **SFX** starts, music volume drops to `duck_level` (default 0.3) over `duck_attack_ms` (200ms)
- When voice/SFX ends, music volume restores over `duck_release_ms` (500ms)
- These parameters come from the genre pack's `AudioConfig.mixer` settings

### Voice Digest Mode (Story 13-7)

If full TTS narration takes too long (3-4 minutes per turn for rich narrative text), digest mode condenses it:

1. Pass narration through an LLM summarization call to produce a 2-3 sentence digest
2. Synthesize only the digest via TTS
3. Full narration is still delivered as text in the player's DM

This is a fallback feature -- build the infrastructure but default to full narration until playtesting reveals pacing problems.

## Cross-Epic Dependencies

**Depends on:**
- Epic 9 (Discord Bot Foundation) -- provides `SidequestBot`, nextcord integration, bot lifecycle, `intents.voice_states` already enabled
- Epic 10 (Multiplayer Turn Engine) -- provides `MultiplayerSession` turn resolution that triggers narration delivery and thus audio playback
- Epic 12 (Discord Media Delivery) -- establishes the pattern for wiring pipeline outputs to Discord delivery; audio follows the same callback pattern as images

**Depended on by:**
- Epic 14 (Discord Session Quality of Life) -- drop-in/drop-out (14-3, 14-4) must handle voice channel presence changes when players join or leave mid-session
