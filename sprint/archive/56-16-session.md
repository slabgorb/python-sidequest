---
story_id: "56-16"
jira_key: "none"
epic: "56"
workflow: "tdd"
---
# Story 56-16: Belief shift narrator cues

## Story Details
- **ID:** 56-16
- **Epic:** 56 (Scenario Packs: Repeatable Bottle Episodes)
- **Title:** Belief shift narrator cues — observable NPC behavior changes signal manipulation worked
- **Points:** 2
- **Priority:** p2
- **Workflow:** tdd
- **Stack Parent:** none (standard PR)
- **Repository:** pennyfarthing

## Description

Beliefs trigger narrator-described NPC behavior changes. When a player successfully manipulates an NPC's beliefs (via lie injection or interrogation), the narrator should describe observable behavioral shifts that signal to the player that the manipulation worked.

Examples:
- NPC becomes more cooperative after learning new information
- NPC becomes suspicious/evasive if contradicted
- NPC's tone shifts from defensive to helpful
- NPC provides new information based on updated beliefs

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-25T05:46:33Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-25T05:38:00Z | 2026-03-25T05:38:43Z | 43s |
| red | 2026-03-25T05:38:43Z | 2026-03-25T05:43:27Z | 4m 44s |
| green | 2026-03-25T05:43:27Z | 2026-03-25T05:44:54Z | 1m 27s |
| review | 2026-03-25T05:44:54Z | 2026-03-25T05:46:33Z | 1m 39s |
| finish | 2026-03-25T05:46:33Z | - | - |

## Acceptance Criteria

1. NPC behavior description system exists (behavioral delta tracker)
2. Narrator cues respond to belief state changes
3. Observable changes reflect magnitude of belief shift
4. Integration with autonomous NPC actions (story 56-15) — behavior changes appear in scene narration
5. Test coverage for narrator cue generation based on belief deltas

## Sm Assessment

Story 56-16 is a 2-point TDD story. Belief shift narrator cues — when NPC beliefs change (via manipulation, interrogation, evidence), the narrator describes observable behavioral shifts. Behavioral delta tracker + cue generation. Ready for RED.

**Routing:** TDD workflow → RED phase → TEA (Fezzik).

## Delivery Findings

No upstream findings.

## Design Deviations

None yet — awaiting implementation phase.