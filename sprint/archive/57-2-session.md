---
story_id: "57-2"
jira_key: ""
epic: "57"
workflow: "tdd"
---
# Story 57-2: NarrativeView — scrolling HTML narrative with inline images and narration chunks

## Story Details
- **ID:** 57-2
- **Jira Key:** (pending)
- **Workflow:** tdd
- **Epic:** 57 (React Web Client)
- **Points:** 3
- **Priority:** p1
- **Stack Parent:** 57-1 (React shell)

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-24T14:16:24Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T14:15:00Z | 2026-03-24T14:16:24Z | 1m 24s |
| red | 2026-03-24T14:16:24Z | - | - |

## Story Context

NarrativeView component for the React web client. Scrolling HTML narrative with:
- Incremental NARRATION_CHUNK streaming
- NARRATION_END segment completion
- Inline IMAGE rendering within narrative flow
- Auto-scroll with user-scroll detection
- HTML sanitization for narrative text

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings yet.

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No deviations yet.

## Sm Assessment

Story is ready for RED phase. Builds on 57-1 scaffold (client/ with Vite + React + shadcn/ui + vitest).

- **Component:** NarrativeView — scrolling narrative with streaming chunks and inline images
- **Dependencies:** useGameSocket hook (57-1), protocol.ts types (57-1)
- **Key challenge:** Smooth streaming without layout thrash, smart auto-scroll
- **Branch:** feat/57-2-narrative-view