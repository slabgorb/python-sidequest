---
parent: context-epic-33.md
workflow: tdd
---

# Story 33-8: Thinking sounds — immediate audio filler while LLM processes to kill dead air

## Business Context

After a player speaks and the transcript is processed, there's a 3-8 second gap while Claude generates the narrator response. Dead silence in that window feels like the bot is frozen. A real DM fills this space with "Hmm...", "Interesting...", "Let me think about that..." — verbal filler that signals active processing.

Thinking sounds turn an awkward silence into a natural conversational rhythm. The Narrator is "thinking" — not frozen.

## Technical Guardrails

### Key files to create

| File | Role |
|------|------|
| `sidequest/discord/thinking_sounds.py` | Pre-synthesized thinking sound pool + playback logic |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/discord/voice_adapter.py` | `DiscordVoiceAdapter.stream_voice()` at line 241 — plays audio segments to the voice channel. Thinking sounds use this same interface |
| `sidequest/voice/piper.py` | Piper TTS engine — use this to pre-synthesize thinking phrases at startup |
| `sidequest/voice/protocol.py` | `AudioSegment` model — thinking sounds are `AudioSegment` objects |
| `sidequest/voice/registry.py` | `VoicePresetRegistry` — get the narrator's voice preset for synthesizing thinking sounds in the narrator's voice |

### Patterns to follow

- **Pre-synthesize at startup.** Use Piper TTS to generate a pool of 5-8 thinking sounds ("Hmm...", "Interesting...", "Let me see...", "Ah...", "One moment...") during `warm_up()`. Store as `AudioSegment` objects in memory.
- **Use the narrator's voice preset.** The thinking sounds should match the narrator's voice, not a different voice. Get the preset from `VoicePresetRegistry`.
- **Random selection.** Pick a random thinking sound from the pool each time. Don't repeat the same one consecutively.
- **Play via existing adapter.** Use `voice_adapter.stream_voice()` with a simple async iterator yielding one segment. No new audio infrastructure.
- **Fire-and-forget timing.** Play the thinking sound immediately when a GAME_ACTION transcript is classified. Don't wait for it to finish before the LLM starts processing — they run concurrently.

### What NOT to touch

- `sidequest/discord/voice_adapter.py` — Use its API, don't modify it
- `sidequest/voice/piper.py` — Use it for synthesis, don't modify it
- `sidequest/orchestrator.py` — No changes

## Scope Boundaries

### In scope

- Create `ThinkingSounds` class with `warm_up()`, `play_random()`, and `shutdown()`
- Pre-synthesize 5-8 thinking phrases via Piper TTS at startup
- Store as `AudioSegment` pool in memory
- Random selection (no consecutive repeats)
- Play via `DiscordVoiceAdapter.stream_voice()`
- Configurable: enable/disable, custom phrases list

### Out of scope

- Dynamic thinking phrases based on game context (future enhancement)
- Ducking music during thinking sounds (existing ducking in `stream_voice()` handles this)
- Per-NPC thinking sounds (only narrator voice for MVP)

## AC Context

- **AC1:** `ThinkingSounds.warm_up()` pre-synthesizes at least 5 thinking phrases into `AudioSegment` objects
- **AC2:** `play_random()` plays a randomly selected thinking sound via the voice adapter
- **AC3:** Consecutive calls to `play_random()` do not repeat the same sound back-to-back
- **AC4:** Thinking sounds play in the narrator's voice (using the narrator's voice preset)
- **AC5:** `play_random()` does not block — it fires and returns immediately
- **AC6:** Unit tests verify pool generation, random selection, and no-consecutive-repeat logic
