---
parent: context-epic-33.md
workflow: trivial
---

# Story 33-9: Listening indicator — visual feedback in text channel when bot detects player speaking

## Business Context

When a player starts speaking, the bot should immediately show visual feedback in the text channel — before transcription completes. This tells the player "I hear you" and reduces the perceived latency of the system. Story 30-7 built this for the TUI; this story ports the concept to Discord.

## Technical Guardrails

### Key files to modify

| File | Role |
|------|------|
| `sidequest/discord/voice_receiver.py` | (From 33-1) Emit a "speaking started" event when a user's audio stream begins |
| `sidequest/discord/transcript_router.py` | (From 33-4) Post/update listening indicator in text channel |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/discord/bot.py` | `bot.game_channel` — the text channel where the indicator appears |
| `sidequest/discord/channel_mirror.py` | Pattern for posting embeds to text channels |

### Patterns to follow

- **Ephemeral embed.** Post a subtle embed when speech starts: "🎧 *Listening to Thorin...*". Delete or update it when the transcript appears (33-5 replaces it with the transcript echo).
- **Debounce the indicator.** Don't flash the indicator on/off for brief sounds. Only show it after 0.5 seconds of continuous speech.
- **Use nextcord's edit/delete.** Post the embed, save the message reference, then edit or delete it when the transcript arrives.

### What NOT to touch

- `sidequest/orchestrator.py` — No changes
- TUI listening indicator code (30-7) — this is a Discord-specific implementation

## Scope Boundaries

### In scope

- Emit "user started speaking" event from VoiceReceiver when audio begins for a user
- Post a listening indicator embed in the text channel
- Remove/replace the indicator when the transcript echo appears
- Debounce: only show after 0.5s of continuous audio

### Out of scope

- Animated indicators (Discord embed limitations)
- Per-user colored indicators
- Bot presence/status changes (e.g., "Listening..." activity)

## AC Context

- **AC1:** When a player starts speaking (after 0.5s of continuous audio), a listening indicator appears in the text channel
- **AC2:** The indicator shows the character name of the speaking player
- **AC3:** The indicator is removed or replaced when the transcript echo (33-5) appears
- **AC4:** Brief sounds (< 0.5s) do not trigger the indicator
- **AC5:** Multiple players speaking simultaneously show separate indicators (or a combined one)
