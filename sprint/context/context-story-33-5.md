---
parent: context-epic-33.md
workflow: tdd
---

# Story 33-5: Transcript echo and correction — show what the bot heard in text channel with 10s correction window

## Business Context

Players need to see what the bot thinks they said. Whisper is good but not perfect — "I cast Fireball" might become "I cast fire all." The text channel shows the transcript so players can verify. If the transcript is wrong, the player types a correction within 10 seconds, and the corrected text replaces the original before the orchestrator processes it.

This also creates a game log — the text channel becomes a record of everything that happened, spoken and narrated.

## Technical Guardrails

### Key files to modify

| File | Role |
|------|------|
| `sidequest/discord/transcript_router.py` | (From 33-4) Add transcript echo before routing to orchestrator, with correction window |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/discord/bot.py` lines 464-540 | `on_message()` — shows how the bot currently handles text channel messages. Correction messages need to be intercepted here (or in the router) |
| `sidequest/discord/channel_mirror.py` | `ChannelMirror` — shows the pattern for posting to a text channel from the bot. Transcript echo follows the same pattern |

### Patterns to follow

- **Post to game channel, not DM.** The transcript echo goes to the shared text channel (the "table surface"). Use `bot.game_channel.send()` or the channel mirror pattern.
- **Retroactive override, not confirmation gate.** Do NOT block the pipeline waiting for confirmation. Post the transcript, start a 10-second asyncio timer. If no correction arrives, proceed. If the player types a correction in the text channel, cancel the timer and use the corrected text.
- **Embed format for clarity.** Show the transcript in a Discord embed: character name, transcript text, and a subtle "type to correct" hint. Use `nextcord.Embed` with a muted color.

### What NOT to touch

- `sidequest/orchestrator.py` — No changes
- `sidequest/discord/voice_adapter.py` — Output side unchanged
- Three-tier classification (33-7)

## Scope Boundaries

### In scope

- Post transcript to text channel as a Discord embed when transcription completes
- Format: `"{Character Name} (voice): {transcript text}"`
- Start 10-second correction window after posting
- If the same player types a message in the text channel within 10 seconds, treat it as a correction — replace the transcript text
- After correction window expires (or correction received), forward the final text to `TranscriptRouter` for orchestrator routing

### Out of scope

- Listening indicator (33-9 — separate visual feedback)
- Multi-message correction (one correction per utterance is sufficient)
- Editing the Discord embed after correction (nice-to-have but not MVP)

## AC Context

- **AC1:** When a transcript completes, it appears in the text channel as a formatted embed with the character name
- **AC2:** If the player types a correction within 10 seconds, the corrected text is used instead of the original
- **AC3:** If no correction is received within 10 seconds, the original transcript proceeds to the orchestrator
- **AC4:** The correction window does not block other players' transcripts from being processed
- **AC5:** Unit tests verify the correction window timing and text replacement logic
