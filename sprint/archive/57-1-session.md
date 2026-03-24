---
story_id: "57-1"
jira_key: ""
epic: "57"
workflow: "tdd"
---
# Story 57-1: React shell — Vite + React + TypeScript scaffold with WebSocket hook and ConnectScreen

## Story Details
- **ID:** 57-1
- **Jira Key:** (pending)
- **Workflow:** tdd
- **Epic:** 57 (React Web Client)
- **Points:** 3
- **Priority:** p1
- **Stack Parent:** none (standard repo)

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-24T14:02:41Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T14:00:43Z | 2026-03-24T14:02:41Z | 1m 58s |
| red | 2026-03-24T14:02:41Z | - | - |

## Story Context

Replace PySide6 desktop client with React web app. This story establishes the foundation:

- Vite + React + TypeScript scaffold
- WebSocket hook for server communication
- ConnectScreen component for session initialization
- Local browser Whisper STT, server-side Kokoro TTS, Web Audio, browser-native WebRTC foundation

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings yet.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No deviations yet.

## Sm Assessment

Story is ready for RED phase. Context written with full technical approach.

- **Stack:** Vite + React 19 + TypeScript + shadcn/ui + vitest
- **UI Library:** shadcn/ui (user requirement)
- **WebSocket:** Raw WS to match aiohttp server (no socket.io)
- **Directory:** `client/` subdirectory
- **Workflow:** TDD — write tests first, then implement
- **Branch:** feat/57-1-react-shell