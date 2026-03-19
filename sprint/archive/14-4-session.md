---
story_id: "14-4"
jira_key: "no-jira"
epic: "14"
workflow: "tdd"
---

# Story 14-4: Drop-out mid-session — player leaves, game continues

## Story Details
- **ID:** 14-4
- **Jira Key:** no-jira
- **Epic:** 14 — Discord Session Quality of Life
- **Workflow:** tdd
- **Points:** 2
- **Stack Parent:** none

## Acceptance Criteria

From epic-14.yaml, this story implements:
- When a player leaves a Discord session mid-game, their character is removed from active participants
- The game loop continues without requiring a session restart
- Other players can continue playing and the Narrator continues narrating without the departed player
- Session state correctly reflects the reduced player count

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-19T07:15:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T07:15:00Z | - | - |

## Delivery Findings

No upstream findings at setup phase.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

No deviations recorded at setup phase.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
