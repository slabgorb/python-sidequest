---
story_id: "56-9"
jira_key: null
epic: "56"
workflow: "tdd"
---
# Story 56-9: The Warehouse — Reservoir Dogs rat-hunt variant

## Story Details
- **ID:** 56-9
- **Jira Key:** Not configured (Jira disabled)
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 5
- **Priority:** p2

## Story Description

Second scenario proving engine generality. Post-heist warehouse setting. Hidden role is the rat (police informant), not a killer. Behavioral clue graph — contradictions in testimony, who knew police response patterns. Rat has sympathetic motive (leverage, family). Atmosphere matrix: wounded member or not, police sirens proximity, paranoia level baseline. Proves same engine handles deduction (whodunit) and social paranoia (rat hunt).

## Acceptance Criteria

1. Scenario pack created with behavioral clue graph (contradictions, knowledge patterns)
2. Hidden role is rat (informant), not killer
3. Rat has sympathetic motive layer (leverage, family protection)
4. Atmosphere matrix includes: wounded status, police proximity, paranoia baseline
5. Engine routes correctly through scenario assignment (proves generality)
6. Post-heist warehouse setting with 8-10 NPCs
7. NPC depth layers configured for rat-hunt variant (evasion, loyalty)

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-25T05:17:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-25T05:05:21Z | 2026-03-25T05:06:24Z | 1m 3s |
| red | 2026-03-25T05:06:24Z | 2026-03-25T05:10:54Z | 4m 30s |
| green | 2026-03-25T05:10:54Z | 2026-03-25T05:15:05Z | 4m 11s |
| review | 2026-03-25T05:15:05Z | 2026-03-25T05:17:00Z | 1m 55s |
| finish | 2026-03-25T05:17:00Z | - | - |

## Sm Assessment

Story 56-9 is a 5-point TDD story in the Scenario Packs epic. It proves engine generality by implementing a rat-hunt variant (behavioral clue graph, not whodunit). ACs are clear — scenario pack with behavioral clues, sympathetic rat motive, atmosphere matrix, 8-10 NPCs. No Jira key configured. Ready for RED phase via peloton.

**Routing:** TDD workflow → RED phase → TEA (Fezzik) owns next phase.

## Delivery Findings

No upstream findings at setup.

## Design Deviations

No deviations at setup.