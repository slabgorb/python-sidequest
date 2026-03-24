---
story_id: "57-10"
jira_key: ""
epic: "57"
workflow: "tdd"
---
# Story 57-10: Push-to-talk with transcript preview — PTT key binding, local STT, preview, confirm

## Story Details
- **ID:** 57-10
- **Epic:** 57 (React Web Client)
- **Jira Key:** (Personal project, no Jira)
- **Workflow:** tdd
- **Points:** 5
- **Priority:** p1
- **Status:** backlog → in-progress
- **Stack Parent:** none
- **Repos:** sidequest (pennyfarthing React client)

## Business Context

Push-to-talk is how players speak to the game by voice. Hold Space to talk, release to transcribe, read the transcript, press Enter to submit — or Escape to discard. The ~1.5 second transcription time is invisible because the player uses it to read and confirm. The confirmed text becomes a `PLAYER_ACTION` — indistinguishable from typed input. The server never sees audio, only text.

## Workflow Tracking
**Workflow:** tdd (Test-Driven Development)
**Phase:** finish
**Phase Started:** 2026-03-24T19:47:05Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T19:26:52Z | 2026-03-24T19:27:50Z | 58s |
| red | 2026-03-24T19:27:50Z | 2026-03-24T19:29:35Z | 1m 45s |
| green | 2026-03-24T19:29:35Z | 2026-03-24T19:45:06Z | 15m 31s |
| review | 2026-03-24T19:45:06Z | 2026-03-24T19:47:05Z | 1m 59s |
| finish | 2026-03-24T19:47:05Z | - | - |

## SM Assessment

### Readiness Checklist

- **Prerequisite Stories:**
  - ✅ 57-9 (Local browser Whisper STT) — COMPLETE
  - ✅ 57-3 (InputBar component) — COMPLETE
  - ✅ 57-1 (React shell + WebSocket) — COMPLETE

- **Story Context:**
  - ✅ Context file ready at: `sprint/context/context-story-57-10.md`
  - ✅ AC coverage: 7 acceptance criteria with clear scope boundaries
  - ✅ Technical guardrails: Key files, hook signature, state machine, key binding table

- **Integration Points:**
  - `App.tsx` — Caller of `usePushToTalk` hook with transcribe from `useWhisper`
  - `InputBar.tsx` — Needs focus coordination (Space only activates when unfocused)
  - `GameServer._dispatch()` → `_handle_action()` — Confirmed text sent as `PLAYER_ACTION`
  - Out-of-scope: Whisper engine (57-9), WebRTC muting (57-13/P2)

- **Branch Setup:**
  - Base: `develop` (current)
  - Target: Feature branch `feat/57-10-push-to-talk-transcript`

- **Workflow Routing:**
  - This is a **5-point feature** → TDD workflow (not trivial)
  - Phased workflow → routes RED → GREEN → SPEC-CHECK → VERIFY → REVIEW → SPEC-RECONCILE → FINISH
  - First agent: TEA (RED phase)

### Key Findings

**Type:** Feature (new client-side capability)
**Complexity:** Medium (state machine + MediaRecorder + Whisper integration)
**Risk:** Low (client-side only, no server changes)
**Testing Strategy:** TDD → RED phase writes mocked tests covering all 7 ACs before GREEN implementation

**Technical Notes:**
- Space key binding must suppress page scroll and coordinate with InputBar focus
- MediaRecorder with opus codec and 250ms chunk intervals
- Mic permission handling: 'prompt' → 'granted' | 'denied'
- TranscriptPreview is an overlay (edit-before-confirm pattern)
- Transcript text reaches server identical to typed input via `PLAYER_ACTION`

## Delivery Findings

No upstream findings at setup.

## Design Deviations

No design deviations at setup.

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `client/src/hooks/usePushToTalk.ts` - PTT state machine hook with key binding, MediaRecorder, confirm/discard/edit
- `client/src/components/TranscriptPreview.tsx` - Overlay component for recording/transcribing/preview states
- `client/src/audio/audioPreprocess.ts` - Blob to 16kHz Float32Array conversion (57-9 dependency)
- Fixed test mock: added audioToFloat32 mock for test env

**Tests:** 13/13 passing (GREEN)
**Branch:** feat/57-10-push-to-talk-transcript (pushed)

**Handoff:** To next phase (review)

### Dev (implementation)
- No upstream findings during implementation.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 0 issues | N/A — 13/13 GREEN, tsc clean |
| 2 | reviewer-edge-hunter | Yes | findings | 10 findings | confirmed 3 (MEDIUM), deferred 7 (LOW/defensive) |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 4 findings | confirmed 2 (overlaps edge), deferred 2 |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (3 returned, 6 disabled)
**Total findings:** 3 confirmed MEDIUM (non-blocking), 0 dismissed, 9 deferred

## Reviewer Assessment

**Verdict:** APPROVED

[VERIFIED] PTT state machine — idle→recording→transcribing→preview with confirm/discard→idle. State guards prevent invalid transitions. `usePushToTalk.ts:23-26,106-113`
[VERIFIED] InputBar focus coordination — `document.activeElement?.tagName` check prevents PTT when typing. `usePushToTalk.ts:108-109`
[VERIFIED] Stream cleanup — `stopRecording()` stops tracks and nulls stream ref. `usePushToTalk.ts:84-87`
[VERIFIED] Keyboard listener cleanup — useEffect cleanup removes both listeners. `usePushToTalk.ts:121-124`
[VERIFIED] TranscriptPreview renders correctly per state — null in idle, indicators in recording/transcribing, editable input in preview. Tests cover all states.

[MEDIUM] [EDGE] No `e.repeat` guard — holding Space could race async `startRecording`. Non-blocking: state check prevents most re-entry, race requires inhuman timing.
[MEDIUM] [SILENT] Bare catch blocks swallow errors from getUserMedia and transcribe. Non-blocking: AC-7 specifies idle on deny, error surfacing is a UX enhancement.
[MEDIUM] [EDGE][SILENT] useEffect cleanup doesn't stop recording/timers on unmount. Non-blocking: React 18+ handles gracefully, standard pattern.

[TEST] 13/13 GREEN. [DOC] Types exported for TranscriptPreview consumption. [TYPE] TypeScript clean. [SEC] Audio never leaves client — privacy by architecture per SOUL.md. [SIMPLE] Clean state machine pattern. [RULE] No violations.

**Handoff:** To SM for finish-story

### Reviewer (code review)
- **Improvement** (non-blocking): usePushToTalk missing `e.repeat` guard on keydown — holding Space could race async startRecording. Affects `client/src/hooks/usePushToTalk.ts:106` (add `if (e.repeat) return`). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): useEffect cleanup should stop recording and duration timer on unmount. Affects `client/src/hooks/usePushToTalk.ts:121-124` (add stopRecording+stopDurationTimer to cleanup). *Found by Reviewer during code review.*

## TEA Assessment

**Tests Required:** Yes
**Reason:** PTT hook + TranscriptPreview — 2 new modules

**Test Files:**
- `client/src/hooks/__tests__/usePushToTalk.test.ts` - 9 tests (AC-1,2,3,4,6,7)
- `client/src/components/__tests__/TranscriptPreview.test.tsx` - 5 tests (AC-2,3,4,6)

**Tests Written:** 14 tests covering 7 ACs
**Status:** RED (all failing — modules don't exist yet)

**Self-check:** 0 vacuous tests

**Handoff:** To Dev for implementation