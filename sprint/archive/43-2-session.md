---
story_id: "43-2"
jira_key: ""
epic: "43"
workflow: "tdd"
---
# Story 43-2: Character selection and Previously On recap

## Story Details
- **ID:** 43-2
- **Jira Key:** (Not created — user workflow)
- **Workflow:** tdd
- **Points:** 2
- **Epic:** 43 - Custom Client: Game Flow
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T18:07:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T18:07:00Z | - | - |

## Summary
Returning players select an existing character from their saved roster. After selection, the client receives a "Previously On..." recap summarizing where the character left off. This integrates with session management (story 50-3) and GameMessage protocol (story 50-1).

**Key requirements:**
- Server sends `CHARACTER_CREATION {"state": "select"}` when joining with existing characters
- Client renders character selection in narrative panel (inline, not modal)
- Auto-select when only one character exists
- `SESSION_EVENT {"event": "loaded", "recap": "..."}` triggers recap display with `.recap-block` CSS styling
- Confirmation message "You are playing {character_name}" after selection

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
