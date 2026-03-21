---
story_id: "29-7"
jira_key: null
epic: "29"
workflow: "tdd"
---

# Story 29-7: TUI drama-aware narrative delivery modes

## Story Details
- **ID:** 29-7
- **Title:** TUI drama-aware narrative delivery modes
- **Points:** 3
- **Workflow:** tdd
- **Epic:** Combat Pacing — Drama Weight & Tension Arc (29)
- **Jira Key:** (none)

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-21T03:10:17Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T00:00:00Z | 2026-03-21T03:10:17Z | 27h 10m |
| red | 2026-03-21T03:10:17Z | - | - |

## Story Description

This story adds drama-aware narrative delivery modes to the TUI — adjusting how text is displayed based on the current drama_weight level.

The feature should:
- Integrate with the existing drama_weight system
- Adjust text delivery speed/formatting based on drama level
- Maintain readability while varying presentation style

## Acceptance Criteria

- [ ] Narrative text delivery responds to drama_weight changes
- [ ] TUI displays adapted based on tension level
- [ ] All tests pass
- [ ] Code follows project patterns

## Technical Notes

Related systems:
- `drama_weight` from 29-4 (narrator pacing_hint integration)
- TUI components in `sidequest/game/` and `sidequest/agents/`
- Character/state models for drama tracking

## Sm Assessment

Setup complete. Story 29-7 is a 3-point TDD story adding drama-aware narrative delivery modes to the TUI. Routing to TEA/Dev for red→green cycle. Part of the combat pacing epic batch.

## Delivery Findings

No upstream findings.

## Design Deviations

(None yet)