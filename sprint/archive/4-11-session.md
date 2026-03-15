---
story_id: "4-11"
epic: "4"
workflow: "tdd"
---

# Story 4-11: Responsive Layout — Graceful Collapse on Smaller Terminals

## Story Details
- **ID:** 4-11
- **Title:** Responsive Layout — Graceful Collapse on Smaller Terminals
- **Points:** 3
- **Priority:** p2
- **Workflow:** tdd
- **Stack Parent:** none (builds on 4-1 through 4-10)
- **Repos:** sidequest

## Story Context

This story implements responsive layout for the Textual TUI app. The narrative-first game needs to adapt gracefully when terminal size shrinks:

- **Priority Panels (always visible):** Narrative (RichLog), Input Widget
- **Optional Panels (hide when constrained):** Image Panel, Quest Log Panel, Party Status Panel, Character Sheet Overlay
- **Combat Mode:** Action Bar remains visible even in tight spaces
- **Breakpoints:** Define CSS media queries or Textual height/width constraints to trigger panel collapse

Builds on the full app from stories 4-1 through 4-10 (Textual skeleton, narrative, party status, input, orchestrator integration, image panel, theming, quest log, character sheet, combat).

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T20:32:34Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T20:32:34Z | - | - |

## Delivery Findings

No upstream findings

## Design Deviations

None yet

## Implementation Notes

### Terminal Size Detection
- Textual provides `self.size` (available, used) and `size` events when terminal is resized
- Use reactive properties to track `self.app.size.width` and `self.app.size.height`

### Collapse Strategy
1. **Primary breakpoints:**
   - **Wide (120+ cols):** All panels visible
   - **Medium (80-119 cols):** Hide image, quest log; keep narrative, input, party status
   - **Narrow (60-79 cols):** Hide image, quest log, party status; keep narrative, input
   - **Tiny (<60 cols):** Only narrative and input visible

2. **Panel hiding mechanics:**
   - Set `display: none` in CSS or `widget.visible = False` in reactive handler
   - Use `app.query_one()` to select panels by ID and toggle visibility
   - Ensure hidden panels don't consume layout space

3. **Combat overlay handling:**
   - Combat mode overlays should remain usable even in tiny mode
   - Action bar may compress to simplified buttons or collapse to command palette

### Testing Strategy
- Unit tests for breakpoint logic (width → visible panels mapping)
- Textual Pilot tests for:
  - Panel visibility at each breakpoint
  - Terminal resize events properly trigger updates
  - No layout crashes at extreme sizes (very wide, very narrow, 1-line height)
  - Narrative and input remain functional at all sizes

### Files to Modify
- `sidequest/ui/app.py` — Add reactive size handler
- `sidequest/ui/css/app.css` — Add media queries or display constraints
- Create `sidequest/ui/panels/` or similar if not present — modularize panel visibility logic
- Tests: `tests/ui/test_responsive.py` or similar
