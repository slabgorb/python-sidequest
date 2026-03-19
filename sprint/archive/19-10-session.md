---
story_id: "19-10"
jira_key: "null"
epic: "19"
workflow: "tdd"
---
# Story 19-10: Add agency rules to all agent prompts

## Story Details
- **ID:** 19-10
- **Jira Key:** null
- **Workflow:** tdd
- **Stack Parent:** none

## Acceptance Criteria

1. The `<rule name="agency">` block from narrator section is added to combat, npc, and world_state sections in `genre_packs/low_fantasy/prompts.yaml`
2. The `<rule name="self-check">` block from narrator section is added to combat, npc, and world_state sections
3. All four agents (narrator, combat, npc, world_state) now have consistent agency enforcement via XML rules
4. Tests verify that the rules are present in all agent prompts (5 test files: one for each agent + one integration)

## Context

From SOUL.md and recent commits: The narrator agent already has agency and self-check rules preventing puppeting of player characters. However, the combat, NPC, and world_state agents lack these guardrails, creating inconsistency in agent behavior and risk of unauthorized character action across the system.

**Related Issue:** See `session-discord-debug.md` notes on agent consistency

**Story Scope:** This is a 1-point wiring story. The rules are already defined in the narrator section; we're propagating them to the other three agents.

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-19T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T00:00:00Z | - | - |

## Delivery Findings

No upstream findings at this stage.

## Design Deviations

No deviations logged yet.

---

**Next Steps:** Proceed to RED phase. TEA agent will write failing tests that verify agency and self-check rules are present in all four agent sections of prompts.yaml.
