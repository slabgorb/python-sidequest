# ADR: Speculative Pre-Generation During Voice Playback Windows

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)
**PRD:** `docs/prd-playback-scheduler.md`

## Context

Voice narration takes 8–35 seconds to play. During that time, the player is listening — not typing. The CPU and Claude CLI are idle. Meanwhile, the player's next action is somewhat predictable: in combat, they'll likely attack, defend, or flee.

This is wasted compute. A tabletop DM mentally prepares responses for likely player actions while narrating. The software should do the same.

## Decision

**A `PlaybackScheduler` uses voice playback windows to speculatively pre-generate narrator responses for probable next player actions. Cache hits on the actual player action produce near-instant responses.**

### Architecture

```
Voice Playback (8-35s window)
  → WindowEstimator (predicts available time from audio duration)
  → ActionPredictor (ranks likely next actions by context)
  → PriorityQueue (drama-weighted task scheduling)
  → claude -p subprocess (pre-generate responses)
  → SpeculativeCache (store results keyed by action)

Player types action
  → Cache lookup
    → HIT: instant response (no LLM call)
    → MISS: normal LLM call (no worse than without scheduler)
```

### Priority Queue

Tasks are prioritized by `drama_weight × action_probability`:

| Priority | Example |
|----------|---------|
| CRITICAL | Combat: player at low HP, attack action (high drama, high probability) |
| HIGH | Combat: defend action (high drama, moderate probability) |
| NORMAL | Exploration: examine surroundings (low drama, high probability) |
| LOW | Exploration: unlikely actions (low drama, low probability) |

### Bounds

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| Min window | 8s | Below this, not enough time to complete a generation |
| Max window | 35s | Longest typical narration playback |
| Deliberation buffer | 5s | Reserved for player thinking after audio ends |
| Max queue size | 20 | Memory bound — discard lowest-priority if exceeded |

### Cache Behavior

Cache entries are keyed by `(game_state_hash, player_action)`. A cache hit is only valid if the game state hasn't changed since generation. State changes (another player's action in multiplayer, background world events) invalidate all cached entries.

## Alternatives Considered

**No speculation:** Wastes 8-35s of idle time per turn. Acceptable for v1, but voice playback creates an obvious optimization window.

**Background generation of ALL possible actions:** Too expensive. Claude CLI calls take 3-10s each. Prioritization is essential.

**Pre-baked response templates:** Loses the narrative quality that makes the game worth playing. The whole point is that responses are contextual.

## Implementation

- `sidequest/game/playback_scheduler.py` — `PlaybackScheduler` (~372 LOC)
- `sidequest/game/player_action_speculative_task.py` — task definitions
