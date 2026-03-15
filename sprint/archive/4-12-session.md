---
story_id: "4-12"
jira_key: ""
epic: "4"
workflow: "tdd"
---

# Story 4-12: Audio Status Indicator — Now Playing / Voice Active

## Story Details

- **ID:** 4-12
- **Title:** Audio Status Indicator — Now Playing / Voice Active
- **Points:** 2
- **Priority:** p2
- **Workflow:** tdd
- **Stack Parent:** none
- **Repos:** sidequest

## Story Summary

Add an audio status indicator widget to the Terminal UI that displays the current audio state (playing, paused, stopped) with track information. This widget integrates with the voice synthesis system from epic 6 (future scope) but should work independently with a simple interface. Builds on the Textual app foundation (4-1) and info bar infrastructure.

## Story Context

### Related Stories

- **4-1** (Textual App Skeleton) — Base app and layout system
- **4-2** (Narrative Panel) — Rich text display patterns
- **4-5** (Orchestrator Integration) — Game loop integration
- **Epic 6** (Voice Synthesis) — Future integration point (not blocking this story)

### Key Acceptance Criteria

1. Audio status widget displays current state: playing, paused, stopped
2. Shows track information (title, duration, elapsed time) when playing
3. Widget integrates cleanly into existing layout (likely top info bar)
4. Widget exposes simple interface for voice synthesis system to update state
5. All state changes covered by tests
6. Widget renders correctly with no terminal artifacts

### Design Notes

- Simple state-driven interface (no audio playback implementation in this story)
- Widget should accept state updates and re-render reactively
- Prepare hooks for voice synthesis integration without implementing it
- Follow genre theming from 4-7 for styling consistency

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T20:44:54Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T20:44:54Z | - | - |

## Delivery Findings

No upstream findings.

## Design Deviations

No design deviations recorded.
