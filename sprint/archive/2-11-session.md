---
story_id: "2-11"
jira_key: ""
epic: "2"
workflow: "tdd"
---

# Story 2-11: Disposition-Aware NPC Dialogue

## Story Details

- **ID:** 2-11
- **Epic:** 2 (Genre Packs & Character Creation)
- **Title:** Disposition-Aware NPC Dialogue
- **Points:** 3
- **Jira Key:** None (no Jira for this project)
- **Workflow:** tdd
- **Stack Parent:** none
- **Repos:** sidequest

## Story Description

Make NPC dialogue aware of disposition (friendly, neutral, hostile, etc.) so that NPC responses vary based on their relationship with the player. This story builds on the following completed stories:

- **2-8:** NPC Registry and Persistence (NPC data model and persistence layer)
- **2-9:** NPC Archetype System (archetype definitions and matching)
- **2-10:** Encounter Tagging in Narrative Log (relationship tracking through encounters)

## Acceptance Criteria

1. NPC disposition state is tracked in the NPC model alongside archetype
2. Dialogue responses vary based on disposition level (friendly, neutral, hostile)
3. Disposition affects NPC tone, willingness to help, and dialogue option availability
4. Disposition changes are persisted through game sessions
5. Tests verify disposition logic and dialogue variations

## Dependencies

- Completed: 2-8 (NPC Registry and Persistence)
- Completed: 2-9 (NPC Archetype System)
- Completed: 2-10 (Encounter Tagging in Narrative Log)

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T18:34:38Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T18:34:38Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No design deviations.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
