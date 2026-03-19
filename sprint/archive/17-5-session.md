---
story_id: "17-5"
jira_key: "no-jira"
epic: "Epic 17"
workflow: "tdd"
---

# Story 17-5: Item catalog and NPC archetype integration

## Story Details
- **ID:** 17-5
- **Title:** Item catalog and NPC archetype integration
- **Jira Key:** (Personal project - no Jira)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p1
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-19T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 | - | - |

## Context

### Story Description
Integrate item catalog and NPC archetype systems so NPCs have genre-appropriate starting equipment and item preferences based on their role.

### Dependencies
- **17-1:** Item model and Inventory container (completed)
- **17-2:** Character and NPC inventory migration (completed)
- **17-3:** Genre pack inventory configuration (completed)
- **17-4:** Per-character inventory targeting (completed)

### Key Files
- `sidequest/game/character.py` - Character model with inventory
- `sidequest/genre/models.py` - Genre pack models (ItemCatalog)
- `sidequest/agents/` - Agent definitions that may use NPC items

## Delivery Findings

No upstream findings recorded yet.

## Design Deviations

No deviations recorded yet.
