---
parent: context-epic-33.md
workflow: tdd
---

# Story 33-4: Transcript routing — voice transcripts feed into orchestrator with speaker-to-character mapping

## Business Context

Transcripts from Whisper are raw text tagged with Discord user IDs. The orchestrator expects player input as text with character context. This story bridges the gap: it maps Discord user IDs to character names and routes formatted transcripts into the existing `orchestrator.handle_player_input()` interface.

This is where voice input meets the existing game engine. The key insight: **no orchestrator changes are needed.** Voice transcripts enter the same `handle_player_input(text)` method that text messages use. The orchestrator doesn't know or care whether the input was typed or spoken.

## Technical Guardrails

### Key files to create

| File | Role |
|------|------|
| `sidequest/discord/transcript_router.py` | Maps transcripts to characters and routes to orchestrator |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/orchestrator.py` lines 917-989 | `handle_player_input()` — the entry point. Accepts a string, routes to agents, returns narration. Voice transcripts enter here |
| `sidequest/game/multiplayer_session.py` lines 39-60 | `MultiplayerSession.__init__()` — `self.players: dict[str, Character]` maps player IDs to Characters. Also `submit_action()` for the barrier-sync turn flow |
| `sidequest/discord/bot.py` lines 464-540 | `on_message()` — shows how text input currently flows to the orchestrator. TranscriptRouter replicates this flow for voice |

### Patterns to follow

- **Mirror `on_message()` flow.** Text input: `on_message() → multiplayer_session.submit_action(player_id, text)` or `orchestrator.handle_player_input(text)`. Voice input follows the same path — just with transcript text instead of message text.
- **Character name prefix.** When routing to the orchestrator, format as: `"{Character.name}: {transcript}"` — this gives the narrator context about who is speaking.
- **Use existing MultiplayerSession for turn management.** If barrier-sync is active, voice transcripts submit via `multiplayer_session.submit_action()` like text input does.

### What NOT to touch

- `sidequest/orchestrator.py` — No changes. Voice input enters via the existing API.
- `sidequest/game/multiplayer_session.py` — No changes. Existing player mapping and turn management work as-is.
- Three-tier classification (33-7) — This story routes ALL transcripts. Classification filters happen in 33-7.
- Response delivery (TTS output) — Already handled by existing voice adapter.

## Scope Boundaries

### In scope

- Create `TranscriptRouter` class that accepts `Transcript` objects (from 33-2)
- Resolve Discord user ID → Character name via `MultiplayerSession.players`
- Format transcript as `"{Character.name}: {transcript_text}"`
- Route to `orchestrator.handle_player_input()` or `multiplayer_session.submit_action()`
- Handle unknown user IDs gracefully (player not in session — log warning, skip)
- Return the orchestrator's response text for downstream TTS

### Out of scope

- Three-tier classification (33-7)
- Debounce batching (33-3 handles the batching; this story routes individual transcripts)
- Transcript echo to text channel (33-5)
- TTS response playback (existing infrastructure)
- Thinking sounds (33-8)

## AC Context

- **AC1:** `TranscriptRouter` resolves a Discord user ID to the correct character name using `MultiplayerSession.players`
- **AC2:** Formatted transcript text is passed to `orchestrator.handle_player_input()` and the response is returned
- **AC3:** If barrier-sync is active, transcripts are submitted via `multiplayer_session.submit_action()` instead
- **AC4:** Unknown user IDs (not in session) are logged and skipped without error
- **AC5:** The orchestrator receives the transcript exactly as it would receive typed text — no special voice-mode flag needed
- **AC6:** Unit tests mock the orchestrator and verify that transcripts are correctly formatted and routed
