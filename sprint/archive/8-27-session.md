---
story_id: "8-27"
jira_key: ""
epic: "8"
workflow: "tdd"
---
# Story 8-27: Support paste and multi-line input in TUI command input

## Story Details
- **ID:** 8-27
- **Epic:** 8 (Interactive Playtesting & UX Review)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p1
- **Type:** bug
- **Stack Parent:** none

## Story Context

The TUI game's CommandInput widget (sidequest/ui/command_input.py) uses Textual's single-line Input widget, which truncates pasted multi-line text at the first newline. This blocks dictation tools (like Vibe Whisper) and clipboard paste workflows.

The fix requires replacing or extending the input to support multi-line content while preserving the Enter-to-submit UX. Options include switching to TextArea or handling paste events to join lines.

**Key Files:**
- sidequest/ui/command_input.py — CommandInput and _HistoryInput widgets
- sidequest/ui/app.py — SidequestApp that hosts the input
- tests/test_input_widget.py — existing input tests

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-17T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T00:00:00Z | - | - |

## Delivery Findings

No upstream findings

## Design Deviations

(none yet)
