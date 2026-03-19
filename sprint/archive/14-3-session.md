---
story_id: "14-3"
jira_key: "no-jira"
epic: "14"
workflow: "tdd"
---
# Story 14-3: Drop-in mid-session — new player joins without restarting

## Story Details
- **ID:** 14-3
- **Epic:** 14 — Discord Session Quality of Life
- **Jira Key:** no-jira (personal project)
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 3
- **Priority:** p1

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-19T07:04:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T07:04:00Z | - | - |

## Story Context

### Description
Enable new players to join a Discord game session mid-play without requiring a full game restart. The game state must synchronize the new player's character model and perception snapshot without disrupting ongoing narration flow.

### Acceptance Criteria
1. New player can invoke a join command in an active session (game state exists)
2. New player character model is created with proper genre defaults
3. Session state is updated with new player without serialization issues
4. Perception rewriter generates historical narration snapshot for new player
5. Next turn cycles normally with all players synchronized

### Dependencies
- Epic 10 (Multiplayer Discord) — session persistence, turn manager, discord adapter
- Epic 11 (Perception rewriter) — must rewrite narration for new player context
- Epic 14-1, 14-2 (previous stories) — turn reminders and channel mirror context
- No blocking stories. Pair story with 14-4 (drop-out) for session lifecycle completeness.

### Technical Scope
- Character creation integration point (mid-session vs. pre-game)
- GameState.add_player() method with synchronization
- Perception rewriter invocation with session history window
- Turn manager integration (next turn includes new player)
- Tests cover: new player join during narration, during turn wait, new perception snapshot generation

## Delivery Findings

No upstream findings at setup phase.

## Design Deviations

No design deviations at setup phase.
