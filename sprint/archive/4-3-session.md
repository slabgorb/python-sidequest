---
story_id: "4-3"
jira_key: ""
epic: "4"
workflow: "tdd"
---
# Story 4-3: Party Status Panel — Live HP Bars from GameState

## Story Details
- **ID:** 4-3
- **Title:** Party Status Panel — Live HP Bars from GameState
- **Points:** 3
- **Priority:** p1
- **Workflow:** TDD
- **Repos:** sidequest
- **Branch:** feat/4-3-party-status-panel-hp-bars

## Acceptance Criteria

1. **Party Status Panel displays live HP bars** for each character in the party
   - Shows character name and current/max HP
   - HP bar is reactive to GameState changes
   - Uses a visual progress bar representation (e.g., Rich.progress or custom Textual widget)

2. **Integration with Textual app from 4-1**
   - Panel is positioned in the UI layout defined in 4-1
   - Uses CSS styling for consistency with existing panels

3. **Reactive to GameState**
   - When a character takes damage or heals, HP bars update immediately
   - Listens to game state changes (via callback/observer pattern)
   - No manual refresh required

4. **Character model compatibility (epic 2)**
   - Uses unified character model from epic 2 for character data
   - Works with character attributes (hp, max_hp, name)

5. **Test coverage**
   - Unit tests for HP bar calculation and display logic
   - Integration tests for GameState reactivity
   - Textual Pilot tests for UI rendering

## Stack Parent
None (builds on 4-1, no blocking dependency)

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T15:12:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T15:12:00Z | - | - |

## Context

### Related Stories
- **4-1:** Textual App Skeleton with CSS Layout (provides app structure, DONE)
- **4-2:** Narrative Panel — RichLog (companion panel, DONE)
- **Epic 2:** Character model and creation (provides Character class)

### Technical Context
- Uses Textual framework for UI widgets
- Relies on Rich library for progress bar rendering
- GameState maintains character list and updates
- Observer pattern for reactivity (or callback-based updates)

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

No deviations logged.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
