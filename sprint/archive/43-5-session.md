---
story_id: "43-5"
jira_key: ""
epic: "43"
workflow: "tdd"
---
# Story 43-5: Map, character sheet, and inventory views

## Story Details
- **ID:** 43-5
- **Jira Key:** (none yet)
- **Epic:** 43 - Custom Client: Game Flow
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p1
- **Stack Parent:** none

## Context

Epic 43 delivers the Custom Game Client — a PySide6 desktop application replacing Discord as the transport layer. Each player gets their own "Illustrated Primer" (interactive book) with genre-themed typography, inline illustrations, and per-player narration delivery.

Story 43-5 implements three core overlay views:
1. **Map view** — Display area map based on GameMessage MAP_UPDATE payload
2. **Character sheet** — Full character stats, abilities, inventory details
3. **Inventory view** — Equipment, consumables, quest items with descriptions

These views are accessed via:
- Game commands: `/map`, `/sheet`, `/inventory`
- UI buttons in the party panel or main menu
- Both trigger overlay panels that display over the narrative flow

## Requirements (from PRD and ADR)

**Functional Requirements:**
- FR47: Player can view the current area map
- FR48: Player can view their character sheet and inventory
- FR49: Player can view party status and other characters' public info

**Technical Requirements:**
- Uses GameMessage protocol (already defined in ADR)
- Consumed from game state models (GameState, Character, Inventory)
- Rendered in overlay views (QWidget panels overlaid on QWebEngineView)
- Supports modal interaction (dismiss to return to narrative)
- Genre-themed CSS styling consistent with NarrativeView

## Acceptance Criteria

1. **AC1: Map view displays area data**
   - Server sends MAP_UPDATE message with map_data dict
   - Client creates overlay MapView widget
   - Displays as simple ASCII/grid map or themed illustration
   - Supports fog-of-war markers (unrevealed areas)
   - Dismisses on escape key or close button

2. **AC2: Character sheet view displays player character stats**
   - Shows name, class, level, HP, XP, ability scores
   - Lists active status effects with in-fiction descriptions
   - Displays derived stats (AC, resistances, modifiers)
   - Genre-themed layout (e.g., parchment scroll for fantasy)
   - Dismisses on escape key or close button

3. **AC3: Inventory view displays player's items**
   - Lists equipped items with slots (head, body, hands, feet)
   - Lists backpack items with quantities
   - Shows item descriptions on hover/click
   - Supports pagination for large inventories
   - Dismisses on escape key or close button

4. **AC4: Views are integrated with GameMessage protocol**
   - Views are triggered by game commands (parsed by Orchestrator)
   - Updates received via MAP_UPDATE, PARTY_STATUS messages
   - No hardcoded test data; all display driven by game state

5. **AC5: Views are overlay panels with clean UX**
   - Overlay appears over narrative without disrupting flow
   - Semi-transparent backdrop (optional) with focus on view
   - Keyboard navigation (tab between sections)
   - Consistent with Primer design language

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T22:50:26Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T22:50:26Z | - | - |

## Delivery Findings

No upstream findings at story setup.

## Design Deviations

None yet.
