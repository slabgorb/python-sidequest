---
parent: context-epic-33.md
workflow: tdd
---

# Story 33-1: Voice receive adapter — capture per-player audio from Discord voice channel

## Business Context

This is the foundation story for the entire voice interaction epic. Without the ability to capture audio from the Discord voice channel, nothing else in Epic 33 can function. The voice receive adapter is the "ears" that let the AI Narrator hear players speaking.

The adapter captures per-user audio streams from the voice channel, keyed by Discord user ID. This per-user separation is critical — it's how we know *who* is speaking, which maps to which character via the existing `MultiplayerSession.players` dict.

## Technical Guardrails

### Key files to create

| File | Role |
|------|------|
| `sidequest/discord/voice_receiver.py` | Core voice receive adapter — captures per-user audio from Discord voice channel |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/discord/bot.py` | `SidequestBot` — owns voice lifecycle; `join_voice_channel()` at line 272 shows how voice is connected. VoiceReceiver will be initialized similarly and wired in `on_ready()` |
| `sidequest/discord/voice_adapter.py` | `DiscordVoiceAdapter` — the output adapter. VoiceReceiver is its input-side counterpart. Study the `connect()` / `disconnect()` / `shutdown()` lifecycle pattern and replicate it |
| `sidequest/game/multiplayer_session.py` | `MultiplayerSession.players` dict maps `{player_id: Character}` — voice receiver provides user IDs that this dict resolves |

### Key dependency

**`nextcord-ext-listening` (v0.0.3)** — Must be added to `pyproject.toml` dependencies. This package extends nextcord's VoiceClient with:
- `VoiceClient.listen(sink)` — starts capturing audio
- `VoiceClient.stop_listening()` — stops
- `VoiceClient.pause_listening()` / `resume_listening()` — granular control
- `AudioSink` base class with `on_audio(user, data)` callback

### Patterns to follow

- **Lifecycle mirrors `DiscordVoiceAdapter`:** `start_listening()` / `stop_listening()` / `shutdown()` methods. The bot manages the lifecycle.
- **Custom AudioSink subclass:** Subclass `AudioSink` from `nextcord-ext-listening`. Override `on_audio()` to route chunks to per-user buffers (keyed by user ID / SSRC).
- **Async callback pattern:** Audio arrives on a background thread (multiprocessing). Use `asyncio.run_coroutine_threadsafe()` or a queue to bridge to the async event loop.
- **No Opus decoding in this story.** The library handles Opus → PCM decoding. This story just captures and buffers raw audio chunks per user.

### What NOT to touch

- `sidequest/discord/voice_adapter.py` — Output adapter is unchanged
- `sidequest/orchestrator.py` — No orchestrator changes in this story
- Audio format conversion (48kHz → 16kHz) — That belongs to 33-2 (Whisper integration) or 33-3 (AudioBuffer/VAD)
- Silence detection / VAD — That's 33-3

## Scope Boundaries

### In scope

- Create `VoiceReceiver` class in `sidequest/discord/voice_receiver.py`
- Add `nextcord-ext-listening` to `pyproject.toml` dependencies
- Implement `start_listening(voice_channel)` that uses `nextcord-ext-listening` to capture audio
- Implement custom `AudioSink` subclass that receives per-user audio chunks
- Buffer incoming audio chunks per user ID in memory
- Implement `stop_listening()` and `shutdown()` lifecycle methods
- Emit audio data per user via callback or async queue interface

### Out of scope

- Silence detection / VAD (33-3)
- Whisper transcription (33-2)
- Self-hearing prevention / bot audio filtering (33-6)
- Wiring to `SidequestBot` (33-11)
- Audio format conversion (33-2/33-3)

## AC Context

- **AC1:** `VoiceReceiver` can be instantiated and connected to a nextcord voice channel
- **AC2:** When a user speaks in the voice channel, `on_audio()` callback fires with the user's ID and PCM audio data
- **AC3:** Audio from different users is stored in separate buffers, keyed by Discord user ID
- **AC4:** `stop_listening()` cleanly stops audio capture without errors
- **AC5:** `shutdown()` releases all resources (buffers, listeners, connections)
- **AC6:** `nextcord-ext-listening` is added to `pyproject.toml` and installs cleanly
- **AC7:** Unit tests verify the `AudioSink` subclass routes audio to per-user buffers correctly (mock the nextcord-ext-listening primitives)
