---
story_id: "4-6"
jira_key: ""
epic: "4"
workflow: "tdd"
---
# Story 4-6: Image Panel — iTerm2 imgcat Display in Textual Widget

## Story Details
- **ID:** 4-6
- **Title:** Image Panel — iTerm2 imgcat Display in Textual Widget
- **Points:** 5
- **Jira Key:** None (no Jira for this project)
- **Workflow:** TDD
- **Epic:** 4 (Terminal UI)
- **Status:** in_progress
- **Stack Parent:** none

## Story Context

This story adds an image display panel to the Textual app that can show scene images using iTerm2's imgcat protocol. It integrates with the renderer/art director system from epic 3.

### Acceptance Criteria
1. Image display panel renders in Textual widget
2. Panel integrates with art director from epic 3 for image sourcing
3. Uses iTerm2's imgcat protocol for terminal display
4. Handles missing images with placeholder text
5. Graceful fallback for non-iTerm2 terminals (e.g., shows text description)
6. Tests cover image loading, display, and fallback scenarios

### Dependencies
- Epic 3 (Renderer/Art Director) — provides image generation/selection
- Story 4-1 (Textual App Skeleton) — base Textual widget framework
- Story 4-5 (Orchestrator Integration) — wire into game loop

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T19:37:59Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T19:37:59Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No deviations recorded yet.
