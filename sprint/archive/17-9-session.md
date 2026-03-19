---
story_id: "17-9"
jira_key: "no-jira"
epic: "17"
workflow: "tdd"
---
# Story 17-9: Inventory philosophy enforcement

## Story Details
- **ID:** 17-9
- **Jira Key:** no-jira (personal project)
- **Epic:** 17 (Inventory System)
- **Points:** 2
- **Priority:** p2
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-19T10:12:40Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T10:12:40Z | - | - |

## Story Context

### Problem Statement
The inventory system must enforce design philosophy: structured items over loose properties, progression through scarcity, and narrative weight via currency. This story validates that the inventory model prevents philosophical violations through design constraints, validation rules, and clear error handling.

### Acceptance Criteria
- [AC1] Inventory model prevents adding unstructured items without item definition
- [AC2] Item and currency validators check for valid genre-defined types
- [AC3] Archetype inventories cannot be modified after NPC instantiation
- [AC4] Clear error messages guide users when violations occur
- [AC5] Item removal maintains inventory integrity (weight, currency totals)

### Related Stories
- 17-1: Item model and Inventory container (foundation)
- 17-2: Character and NPC inventory migration (setup complete)
- 17-3: Genre pack inventory configuration (config complete)
- 17-5: Item catalog and NPC archetype integration (archetype setup done)

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No deviations yet.
