---
story_id: "4-9"
jira_key: ""
epic: "4"
workflow: "tdd"
---

# Story 4-9: Character Sheet Overlay — Detailed View on Demand

## Story Details

- **ID:** 4-9
- **Title:** Character Sheet Overlay — Detailed View on /party Command
- **Points:** 3
- **Workflow:** tdd
- **Epic:** 4 (Terminal UI)
- **Stack Parent:** none

## Story Description

Add a character sheet overlay/modal that displays detailed character information on demand. Triggered by the `/party` command or a modal toggle, this overlay shows the full character sheet including stats, equipment, abilities, and other mechanical details. Builds on the character model from epic 2 and the existing Textual app from 4-1.

## Acceptance Criteria

1. A modal/overlay widget exists that displays a single character's full sheet (stats, equipment, abilities, conditions)
2. The `/party` command toggles the overlay (first call shows, second dismisses)
3. When multiple characters exist, navigation cycles through party members (arrow keys or next/prev buttons)
4. The overlay does not block the narrative panel when semi-transparent, or blocks cleanly when opaque
5. The character sheet is rendered from the `Character` model without truncation
6. The overlay can be dismissed with Escape or a close button
7. Textual's `Screen` or `Modal` API is used (not a custom implementation)
8. All acceptance criteria have test coverage via Textual pilot
9. The overlay is themed via genre pack settings (colors, border style)

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T20:08:53Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T20:08:53Z | - | - |

## Delivery Findings

No upstream findings.

## Design Deviations

None yet.

## Technical Context

### Dependencies

- **Epic 2 (Character Model):** Character class with full stat/equipment/ability structure
- **Story 4-1 (Textual App):** Base app and layout CSS already exists
- **Story 4-3 (Party Status Panel):** Live party state binding (reuse patterns)

### Implementation Notes

1. Create `sidequest/ui/widgets/character_sheet.py` with a `CharacterSheetModal` class extending Textual's `Screen` or `Modal`
2. The modal should:
   - Accept a `Character` instance on instantiation
   - Render stats, equipment, abilities, conditions, and traits in sections
   - Support tab navigation through sections (if content is tall)
   - Use Rich tables and formatted text for readability
3. Wire the `/party` command in the input widget (4-4) to show/dismiss the modal
4. Use Textual's `app.push_screen()` or similar to manage modal lifecycle
5. Write pilot tests in `tests/ui/test_character_sheet.py` covering:
   - Modal appears when `/party` is entered
   - Character stats render correctly
   - Navigation cycles through party members
   - Modal dismisses with Escape
6. Apply genre pack theming (colors from `genre_packs/[genre]/theme.yaml`)

### Related Stories

- **4-1:** Textual App Skeleton (dependency — provides app structure)
- **4-3:** Party Status Panel (reference for reactive patterns)
- **4-4:** Input Widget (dependency — needs `/party` command integration)
- **2-1 to 2-7:** Character model and creation (dependency — Character class)
