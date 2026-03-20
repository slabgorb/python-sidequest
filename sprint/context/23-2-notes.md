# Story 23-2 Playtest Evidence

## Observed Behavior
- Player entered barn, got inn image. Went back for torch, got barn image. Returned to barn, got torch-fetching image.
- Location display stuck on "The inn, common room - bar" during barn scenes.
- Images consistently one step behind the narrative.

## Log Evidence (sidequest.log 2026-03-17)
- Line 197: `Failed to apply state update: Invalid JSON string` — world state agent returned malformed JSON, patch silently dropped.
- This means location updates aren't just lagging — they're being lost entirely when the agent returns bad output.

## Root Causes (suspected)
1. **Race condition:** render cue fires before `_bg_state_update()` completes — renderer uses stale location.
2. **Silent drop:** malformed JSON from world state agent causes patch to fail silently, location never updates.
3. **No retry/fallback:** when state update fails, there's no retry or fallback extraction of location from the narrative.
