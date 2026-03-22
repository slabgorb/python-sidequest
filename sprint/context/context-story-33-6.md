---
parent: context-epic-33.md
workflow: tdd
---

# Story 33-6: Self-hearing prevention — filter bot's own audio stream to prevent transcription loop

## Business Context

The bot speaks narration into the voice channel. The bot also listens to the voice channel. Without self-hearing prevention, the bot would transcribe its own narration, feed it back to the orchestrator, generate a response to its own response, and loop infinitely. This is a showstopper bug that must be prevented at the audio capture layer.

## Technical Guardrails

### Key files to modify

| File | Role |
|------|------|
| `sidequest/discord/voice_receiver.py` | (From 33-1) Add bot user ID filter to the AudioSink — drop audio from the bot's own SSRC |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/discord/bot.py` line 87 | `SidequestBot` — `self.user` provides the bot's Discord user object. `self.user.id` is the user ID to filter |

### Patterns to follow

- **Filter at the sink level.** The custom `AudioSink.on_audio()` receives a user identifier with each audio chunk. If the user ID matches the bot's own user ID, discard the chunk immediately — before it reaches any buffer.
- **Set the filter at VoiceReceiver init.** Pass `bot_user_id` to VoiceReceiver's constructor. The sink checks each incoming chunk against this ID.
- **Also filter by SSRC if user ID is not directly available.** nextcord-ext-listening may provide SSRC (Synchronization Source) rather than user ID in the `on_audio()` callback. If so, maintain a mapping of SSRC → user ID and filter the bot's SSRC.

### What NOT to touch

- `sidequest/discord/voice_adapter.py` — Output side unchanged
- `sidequest/orchestrator.py` — No changes
- Audio processing pipeline downstream (33-2, 33-3, 33-4)

## Scope Boundaries

### In scope

- Add bot user ID parameter to `VoiceReceiver.__init__()`
- Filter out audio chunks from the bot's own user ID / SSRC in the AudioSink
- Log filtered chunks at debug level for verification
- Handle SSRC → user ID mapping if needed

### Out of scope

- Echo cancellation (filtering acoustic echo of bot's audio from other users' microphones — this is a player-side Discord setting, not our problem)
- Filtering other bots (only filter self)

## AC Context

- **AC1:** Audio chunks from the bot's own user ID are discarded before reaching the audio buffer
- **AC2:** Audio chunks from other users pass through unfiltered
- **AC3:** The filter works whether the callback provides user ID directly or SSRC that needs mapping
- **AC4:** Filtered chunks are logged at debug level for troubleshooting
- **AC5:** Unit tests verify that bot audio is filtered and player audio passes through
