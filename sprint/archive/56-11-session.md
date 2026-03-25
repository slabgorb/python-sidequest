---
story_id: "56-11"
jira_key: "none"
epic: "56"
workflow: "tdd"
---
# Story 56-11: Multiplayer hidden role — assign player as killer/rat via private perception

## Story Details
- **ID:** 56-11
- **Title:** Multiplayer hidden role — assign player as killer/rat via private perception
- **Jira Key:** none
- **Workflow:** tdd
- **Epic:** 56 — Scenario Packs: Repeatable Bottle Episodes
- **Points:** 3
- **Priority:** p2
- **Status:** backlog
- **Stack Parent:** none

## Story Context

In multiplayer, one player can be assigned the hidden role instead of an NPC. Perception rewriter sends different narration to the hidden-role player. Aside parameter lets hidden-role player send secret instructions to narrator. Guest NPC system already supports this — wire scenario assignment into it.

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-25T05:36:31Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-25T05:27:31Z | 2026-03-25T05:28:12Z | 41s |
| red | 2026-03-25T05:28:12Z | 2026-03-25T05:32:36Z | 4m 24s |
| green | 2026-03-25T05:32:36Z | 2026-03-25T05:34:39Z | 2m 3s |
| review | 2026-03-25T05:34:39Z | 2026-03-25T05:36:31Z | 1m 52s |
| finish | 2026-03-25T05:36:31Z | - | - |

## Acceptance Criteria

1. ScenarioAssignment can be applied to a player character instead of NPC
2. PerceptionRewriter routes different narration to hidden-role player
3. Aside parameter in player intent allows secret instructions to narrator
4. Guest NPC system integration wired into scenario assignment flow

## Implementation Notes

- Leverage existing Guest NPC system for multiplayer support
- Wire scenario assignment engine (56-2) into player assignment logic
- Ensure perception layer (56-13) handles player-as-hidden-role case
- Test with multiplayer session across Warehouse scenario

## Sm Assessment

Story 56-11 is a 3-point TDD story. Multiplayer hidden role assignment — lets a real player be the killer/rat instead of an NPC, with perception rewriting for asymmetric narration and aside parameter for secret instructions. Builds on existing Guest NPC system and scenario assignment engine. Clear ACs, ready for RED.

**Routing:** TDD workflow → RED phase → TEA (Fezzik).

## Delivery Findings

No upstream findings

## Design Deviations

None yet — agents record deviations as they happen