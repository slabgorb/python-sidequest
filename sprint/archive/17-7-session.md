---
story_id: "17-7"
jira_key: "no-jira"
epic: "17"
workflow: "tdd"
---
# Story 17-7: Orchestrator item context and narrative weight

## Story Details
- **ID:** 17-7
- **Title:** Orchestrator item context and narrative weight
- **Epic:** 17 (Inventory System)
- **Points:** 2
- **Priority:** p1
- **Workflow:** tdd
- **Stack Parent:** 17-6 (starting equipment from character creation)

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-19T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T00:00:00Z | - | - |

## Story Context

### Acceptance Criteria
1. Orchestrator maintains item context across narrative calls (character equipment, held items, consumables)
2. Narrative weight function scores items by:
   - Character attachment (created with, equipped longest, used in combat)
   - Story impact (linked to major scenes, quests, discoveries)
   - Mechanical weight (rarity, value, enchantment level, active effects)
3. Item context injected into narrator system prompt for cohesive item references
4. Narrative weight used by narrator to weight item mentions (high-weight items more likely to appear in narration)
5. Tests validate context persistence, weight calculation, and injection behavior

### Dependencies
- 17-1: Item model and Inventory container (DONE)
- 17-2: Character and NPC inventory migration (DONE)
- 17-3: Genre pack inventory configuration (DONE)
- 17-4: Per-character inventory targeting (DONE)
- 17-5: Item catalog and NPC archetype integration (DONE)
- 17-6: Starting equipment from character creation (DONE)

## Delivery Findings

No upstream findings.

## Design Deviations

None recorded yet.
