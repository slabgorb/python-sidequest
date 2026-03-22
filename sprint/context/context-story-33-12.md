---
parent: context-epic-33.md
workflow: tdd
---

# Story 33-12: Narrator-initiated engagement — track quiet players and proactively address them

## Business Context

One of the regular Sunday players is quiet and tends to disengage without direct prompting. When Keith was DM, he'd directly address this player: "What does your character do?" The AI Narrator should do the same.

This story tracks how recently each player has spoken and prompts the Narrator to engage quiet players. It's the difference between an AI that responds and an AI that *notices*.

## Technical Guardrails

### Key files to create

| File | Role |
|------|------|
| `sidequest/discord/engagement_tracker.py` | Tracks per-player last-utterance time and triggers engagement prompts |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/game/turn_reminder.py` | `TurnReminder` — similar concept (remind players who haven't submitted). Study its timer pattern and adapt for voice engagement |
| `sidequest/discord/transcript_router.py` | (33-4) TranscriptRouter updates the tracker when a player speaks. The tracker triggers engagement when a player has been silent too long |
| `sidequest/orchestrator.py` | The engagement prompt is sent via `handle_player_input()` — e.g., `"[NARRATOR PROMPT] Address {character_name} directly — they've been quiet"` |

### Patterns to follow

- **Timer-based check.** Periodically (every 30-60 seconds), check if any player has been silent for longer than the threshold (configurable, default 3 minutes).
- **Prompt injection, not forced speech.** Don't force the narrator to say specific words. Instead, inject a narrator instruction: `"[NARRATOR: Notice that {character_name} has been quiet. Find a natural moment to engage them.]"`. The narrator decides how to do it.
- **Meta-reaction signals.** If 33-7 logged meta-reactions from a player, they're not disengaged — they're listening and reacting. Only flag players who have been truly silent (no voice, no meta-reactions).
- **Cooldown per player.** Don't nag. After engaging a quiet player, wait at least 5 minutes before flagging them again.

### What NOT to touch

- `sidequest/orchestrator.py` — Use its API, don't modify it
- `sidequest/game/turn_reminder.py` — Read for patterns, don't modify
- Voice pipeline components (33-1 through 33-11)

## Scope Boundaries

### In scope

- Create `EngagementTracker` with per-player last-activity timestamps
- Track voice utterances AND meta-reactions as activity (both reset the timer)
- Configurable silence threshold (default 3 minutes) and cooldown (default 5 minutes)
- When threshold exceeded, inject a narrator engagement prompt into the orchestrator
- Integration point: TranscriptRouter updates tracker on each transcript

### Out of scope

- Emotion analysis (33-13)
- Engagement analytics/reporting
- Player-specific silence thresholds (one global threshold for MVP)

## AC Context

- **AC1:** `EngagementTracker` records the timestamp of each player's last voice utterance or meta-reaction
- **AC2:** When a player has been silent for longer than the threshold, an engagement prompt is injected to the orchestrator
- **AC3:** The engagement prompt asks the narrator to naturally address the quiet player (not forced dialogue)
- **AC4:** After engaging a quiet player, the cooldown prevents re-triggering for at least 5 minutes
- **AC5:** Meta-reactions count as activity — a player who says "That was awesome!" is engaged, not quiet
- **AC6:** Silence threshold and cooldown are configurable
- **AC7:** Unit tests verify timer logic, cooldown, and meta-reaction tracking
