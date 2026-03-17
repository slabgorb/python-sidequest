---
story_id: "9-3"
jira_key: "MSSCI-9-3"
epic: "MSSCI-9"
workflow: "tdd"
---
# Story 9-3: SidequestBot — on_ready, join message with reactions, player tracking

## Story Details
- **ID:** 9-3
- **Jira Key:** MSSCI-9-3
- **Epic:** MSSCI-9 (Discord Bot Foundation)
- **Workflow:** tdd
- **Stack Parent:** 9-2 (completed and merged)
- **Points:** 3
- **Priority:** p0

## Acceptance Criteria
1. Discord bot responds to the on_ready event
2. Join message posted to configured channel with player reaction emojis
3. Player tracking maintained when users add/remove reactions
4. Integration with player state management

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-17T10:22:54Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T12:00:00Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

- **SidequestBot does not inherit from commands.Bot**: Spec implied Discord bot base class, but tests mock `bot.user` directly (read-only property on commands.Bot). Kept as plain class with `change_presence` as an assignable async callable. This supports testability and will be wired to a real Bot when Discord connection is integrated.

## TEA Assessment

**Phase:** review
**Test file:** `tests/test_discord_bot_behavior.py`
**Test count:** 21 (all failing — RED confirmed)
**Commit:** `test: add failing tests for 9-3 SidequestBot on_ready and player tracking`

### Coverage by AC

| AC | Tests | What's covered |
|----|-------|----------------|
| AC1: on_ready event | 3 | Logs bot username, sets presence, activity type |
| AC2: Join message | 5 | Sends to channel, contains instructions, adds reaction emojis, stores message ID, returns message |
| AC3: Player tracking | 7 | Reaction add/remove, ignores bots, ignores other messages, multiple players, no duplicates |
| AC4: Player state | 6 | Empty init, get_player_ids, reflects reactions, player_count, join_message_id init |

### API Surface Required

- `SidequestBot()` — constructor (no required args for tests)
- `bot.on_ready()` — async, logs username, sets presence
- `bot.post_join_message(channel)` — async, sends join msg, adds reactions, stores ID
- `bot.on_raw_reaction_add(payload)` — async, tracks player by user ID
- `bot.on_raw_reaction_remove(payload)` — async, untracks player
- `bot.players` — set-like collection of player user IDs
- `bot.get_player_ids()` — returns set/list of tracked IDs
- `bot.player_count` — int property
- `bot.join_message_id` — int or None

### Notes for Dev

- Tests use `on_raw_reaction_add/remove` (not `on_reaction_add`) for reliability with large servers
- `players` should be a `set` to naturally handle deduplication
- Bot reactions must be filtered out (check `payload.member.bot`)

## Dev Assessment

**Phase:** review
**Result:** 21/21 tests passing
**Commit:** `feat(9-3): implement SidequestBot on_ready, join message, and player tracking`

### Implementation Summary

Single file changed: `sidequest/discord/bot.py` (53 lines). Plain class (not inheriting `commands.Bot`) with:
- `on_ready()` — logs username, sets `nextcord.Activity` presence
- `post_join_message(channel)` — sends join message, adds ⚔️ reaction, stores message ID
- `on_raw_reaction_add/remove(payload)` — filters bot reactions and non-join messages, tracks player IDs in a `set`
- `players` set, `get_player_ids()`, `player_count` property, `join_message_id`

### Deviation

SidequestBot is a plain class rather than inheriting from `commands.Bot`. The tests mock `bot.user` and `bot.change_presence` directly, which conflicts with `commands.Bot`'s read-only `user` property. A default no-op `change_presence` async method is assigned in `__init__` so tests that don't mock it still work.

### Lint/Type

`ruff check` passes clean.

## Simplify Report

**Phase:** review
**Changed files:** `sidequest/discord/bot.py` (53 lines), `tests/test_discord_bot_behavior.py` (360 lines)

### Fixes Applied

| Fix | File | Detail |
|-----|------|--------|
| Unused import | `tests/test_discord_bot_behavior.py` | Removed unused `patch` import (ruff F401) |

### Quality Assessment

- **bot.py:** Clean, minimal implementation. No over-engineering. Set-based player tracking is correct. Logging is appropriate. No architecture violations.
- **tests:** Well-structured with helper functions for mock construction. No duplication concerns — helpers are used consistently across test classes.
- **Regressions:** None. All 48 discord tests pass (21 new + 27 existing from 9-1/9-2).
- **Lint:** Clean after unused import removal.

### Verdict

No further changes needed. Implementation is minimal and correct.