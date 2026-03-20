---
story_id: "25-4"
jira_key: ""
epic: "25"
workflow: "tdd"
---
# Story 25-4: Image panel responsive overlay — viewable below 120 cols

## Story Details
- **ID:** 25-4
- **Jira Key:** (pending)
- **Epic:** 25 - TUI as Primary Local Play Experience
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-20T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement

No upstream findings

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No design deviations yet

## TEA Assessment

**Tests Required:** Yes
**Reason:** New feature — image overlay screen and wiring into app

**Test Files:**
- `tests/test_image_overlay.py` — 26 tests covering 12 ACs

**Tests Written:** 26 tests covering 12 ACs
**Status:** RED (failing — ready for Dev)

**AC Coverage:**
- AC1: ImageOverlayScreen exists as Textual Screen (3 tests)
- AC2: Overlay displays current image panel content (2 tests)
- AC3: Overlay dismissible with Escape (1 test)
- AC4: /image command + keybinding + action_view_image (4 tests)
- AC5-AC7: Overlay accessible at medium/narrow/tiny widths (4 parameterized tests)
- AC8: Overlay works at wide (120+) where panel is inline (1 test)
- AC9: Overlay reflects latest image on re-open (1 test)
- AC10: Visual hint when image available but panel hidden (2 tests)
- AC11: No crash opening overlay with no image (2 tests)
- AC12: responsive.py overlay-availability functions (3 tests)
- Edge cases: double-open prevention, resize then overlay, degraded service (3 tests)

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/ui/image_panel.py` - Added ImageOverlayScreen class (full-screen overlay for viewing images)
- `sidequest/ui/responsive.py` - Added should_use_image_overlay() and is_image_overlay_available() functions
- `sidequest/ui/app.py` - Added BINDINGS, action_view_image(), /image command, _image_hint_visible tracking
- `sidequest/ui/command_input.py` - Added value property and action_submit() for programmatic submit

**Tests:** 26/26 passing (GREEN)
**Branch:** feat/25-4-image-panel-responsive-overlay (pushed)

**Handoff:** To review phase
