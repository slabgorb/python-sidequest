---
story_id: "9-6"
jira_key: "MSSCI-16540"
epic: "MSSCI-16534"
workflow: "tdd"
---
# Story 9-6: Character creation via DM — drive CharacterBuilder state machine

## Story Details
- **ID:** 9-6
- **Jira Key:** MSSCI-16540
- **Epic:** MSSCI-16534 (Discord Bot Foundation)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** P1
- **Stack Parent:** 9-5 (completed)

## Acceptance Criteria

1. CharacterBuilder state machine can be driven via Discord DM commands
2. DM flow prompts player through character creation scenes in order
3. Each scene displays character options and collects player input
4. Scene progression respects genre pack character_creation configuration
5. Final character is returned and persisted to player's save file

## Story Context

This story builds on 9-5 (Character selection at session start) to implement full character creation via Discord DM. The CharacterBuilder state machine exists in sidequest/game/character_builder.py and needs to be integrated with the Discord bot's DM conversation handler.

**Key Integration Points:**
- CharacterBuilder.next_scene() drives the state machine
- Discord DM handler captures player responses and sends them to the state machine
- Genre pack character_creation field defines the scene sequence
- Final character must be saved to the player's session save file

**Dependencies:**
- Story 9-5: Character selection at session start (COMPLETED)
- sidequest/game/character_builder.py (existing)
- sidequest/agents/narrator.py (for scene prompts)
- sidequest/genre/models.py (character_creation config)

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-17T11:00:35Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T11:00:35Z | - | - |

## Delivery Findings

No upstream findings at setup.

## Design Deviations

No deviations logged at setup.
