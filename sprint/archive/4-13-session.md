---
story_id: "4-13"
jira_key: ""
epic: "4"
workflow: "tdd"
---

# Story 4-13: Session Picker — Load/Save UI with Session Previews

## Story Details
- **ID:** 4-13
- **Jira Key:** (No Jira for this project)
- **Epic:** 4 (Terminal UI)
- **Title:** Session Picker — Load/Save UI with Session Previews
- **Points:** 3
- **Workflow:** tdd
- **Repo:** sidequest
- **Stack Parent:** none

## Description

Add a session picker UI for loading and saving game sessions. Uses Textual's Screen system for a modal session browser that displays available saves with metadata (date, character names, location). Integrates with session persistence from `sidequest/game/session.py` and `persistence.py`.

## Acceptance Criteria

- [ ] SessionPickerScreen renders as a modal with list of saved sessions
- [ ] Each session item shows metadata: timestamp, character name(s), location
- [ ] Load button triggers session restoration via GameState.load()
- [ ] New Game button clears state and starts fresh session
- [ ] Save button persists current GameState via GameState.save()
- [ ] Session list refreshes after save/load operations
- [ ] Tests cover session CRUD operations through the UI

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T20:53:43Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T20:53:43Z | - | - |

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

No design deviations yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

## Technical Notes

### Session Persistence Integration
- Review `sidequest/game/session.py` for save/load API
- Review `sidequest/game/persistence.py` for file I/O patterns
- Integrate with GameState.save() and GameState.load()

### UI Component Integration
- SessionPickerScreen extends Textual Screen
- Embed within main App or call as modal from input widget
- Use Textual's reactive binding for list updates
- Leverage existing color scheme from genre theming (4-7)

### Data Display
- Load saved session metadata (date, characters, location)
- Format timestamp in human-readable format
- Show character names as comma-separated list
- Location from GameState.world_state.current_location

## Dependencies

- Story 4-7: Genre Theming (for color schemes) - completed
- Story 4-5: Orchestrator Integration (main UI context) - completed
- Session persistence from core game module
