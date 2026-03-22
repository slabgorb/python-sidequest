---
story_id: "43-4"
jira_key: ""
epic: ""
workflow: "tdd"
---
# Story 43-4: Inline scene illustration display

## Story Details
- **ID:** 43-4
- **Jira Key:** (none — auto-create in Jira if needed)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T18:30:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T18:30:00Z | - | - |

## Story Context Summary

**Business Goal:** Scene illustrations appear inline within the narrative flow in the QWebEngineView panel, creating the "illustrated book experience" from the PRD. When the server sends an image URL in a narration message, the client renders it as an inline image within the narrative text.

**Technical Implementation:**
- Modify `NarrativePanel` (QWebEngineView) to handle inline `<img>` tags in HTML
- Server sends `IMAGE` messages with URL embedded in narration content (or as separate payload)
- HTML rendering composes image URLs into `<img>` tags with inline styling
- Image dimensions: responsive, max-width 90% of narrative panel width
- Images load from HTTP URLs with placeholder if broken
- Integrate with existing `IMAGE` message handling from 50-5
- Ensure XSS protection (URL validation, sanitized HTML)
- Test coverage for image rendering, broken images, and layout

**Key Dependencies:**
- `NarrativePanel` implementation from 42-2 (QWebEngineView with base HTML document)
- `IMAGE` message handling from 50-5
- `GameMessage` protocol for image delivery
- `PromptComposer` for narration-to-HTML rendering

**Acceptance Criteria:**
1. Inline images render within narrative text flow
2. Images are responsive and respect container width
3. Broken images show placeholder/graceful fallback
4. HTML is sanitized to prevent XSS
5. Server can send image URLs in narration context
6. Test coverage for image rendering scenarios
7. Visual regression tests (TUI + Discord mode parity)

## Delivery Findings

No upstream findings at setup.

## Design Deviations

No deviations logged at setup.
