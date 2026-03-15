---
story_id: "4-2"
jira_key: ""
epic: "4"
workflow: "tdd"
---
# Story 4-2: Narrative Panel — RichLog with Auto-Scroll and Markup

## Story Details
- **ID:** 4-2
- **Title:** Narrative Panel — RichLog with Auto-Scroll and Markup
- **Jira Key:** (No Jira)
- **Workflow:** tdd
- **Points:** 3
- **Stack Parent:** none (builds on 4-1)

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15 | - | - |

## Acceptance Criteria

1. RichLog widget initialized in narrative panel (from 4-1 Textual skeleton)
2. Auto-scroll behavior: new messages scroll to bottom automatically
3. Rich text formatting support (bold, italic, color, emphasis)
4. Narrator can append messages in real-time without blocking
5. Message timestamps or speaker labels supported
6. Tests cover: auto-scroll on append, rich markup rendering, async message handling

## Story Context

**Epic:** 4 - Terminal UI
- tmux layout with narrative/party/image panels, Rich/Textual
- Leverage Pennyfarthing infrastructure

**Dependency:** 4-1 (Textual App Skeleton with CSS Layout) — COMPLETED
- Provides the Textual application framework and CSS layout
- Narrative panel widget already exists; this story enhances it

**Related Stories:** 4-3 (Party Status), 4-4 (Input Widget), 4-5 (Orchestrator Integration)

## Technical Approach

1. **RichLog Integration**
   - Use `textual.widgets.RichLog` as the narrative display widget
   - Replace or augment the basic narrative widget from 4-1

2. **Auto-Scroll Behavior**
   - Configure auto-scroll on new message append
   - Ensure scroll position follows latest content

3. **Rich Text Formatting**
   - Support Rich console markup syntax (https://rich.readthedocs.io/en/latest/markup.html)
   - Allow narrator to format messages with color, emphasis, styles

4. **Real-Time Message Append**
   - Implement async-safe message appending
   - Enable non-blocking narrator updates

5. **Testing Strategy**
   - Unit tests for RichLog widget behavior (TDD: RED → GREEN → REFACTOR)
   - Tests for auto-scroll triggering on new content
   - Tests for rich markup rendering
   - Textual Pilot tests for UI interactions (if integration test harness available)

## Delivery Findings

No upstream findings.

## Design Deviations

No deviations logged yet.
