---
story_id: "57-13"
jira_key: ""
epic: "57"
workflow: tdd
---

# Story 57-13: PTT mic muting — hold key cuts WebRTC stream to peers while recording locally

## Phase Log

### Setup
- Branch: `feat/57-13-ptt-mic-muting`
- Story context read at `sprint/context/context-story-57-13.md`
- Existing code reviewed: `usePushToTalk.ts`, `useVoiceChat.ts`, `PeerMesh.ts`
- Current state: `usePushToTalk` already calls `voiceChat.muteOutgoing()`/`unmuteOutgoing()` via `VoiceChatHandle` interface. `useVoiceChat` does NOT yet expose these methods.

### Red
- Wrote 11 failing tests in `usePttMicMuting.test.ts` covering all 4 ACs
- 5 failures confirmed: useVoiceChat missing muteOutgoing/unmuteOutgoing (4 tests), and keyup ordering wrong for AC-4 (1 test)
- 6 tests passed (PTT mute/unmute call tests against mock VoiceChatHandle)

### Green
- Added `muteOutgoing()` and `unmuteOutgoing()` to `useVoiceChat` hook return and interface
- Fixed keyup handler ordering in `usePushToTalk.ts`: `stopRecording()` now called before `unmuteOutgoing()` (AC-4 compliance)
- All 11 new tests pass, 46 related tests pass with zero regressions

### Dev Assessment
- **Changes minimal and focused:** 2 files modified (`useVoiceChat.ts`, `usePushToTalk.ts`), 1 test file created
- **No deviations from spec:** Implementation uses `track.enabled` toggling on local stream audio tracks, exactly as specified
- **Design decision:** Used local stream track toggling (same as `setMuted`) rather than PeerMesh sender iteration — simpler, same effect since the track is shared
- **Ordering fix:** Spec required stop-before-unmute; original code had unmute-before-stop. Fixed to match AC-4.

## Design Deviations
None. Implementation matches story context exactly.

### Architect (spec-check)
All 4 ACs verified:
- AC-1: PTT press calls `muteOutgoing()` which sets `track.enabled = false` on audio tracks
- AC-2: PTT release calls `unmuteOutgoing()` which sets `track.enabled = true` on audio tracks
- AC-3: Test proves mute timestamp precedes recording start (call order tracking)
- AC-4: Test proves recording stop precedes unmute (call order tracking)
- No files outside scope were modified
- `muteOutgoing`/`unmuteOutgoing` exposed on `UseVoiceChatReturn` interface for composition

### TEA Assessment (verify)
- 11/11 story tests pass
- 46/46 related tests pass (usePushToTalk, useVoiceChat, PeerMesh, ptt-flow-e2e)
- No regressions detected
- Quality: PASS

### Reviewer Assessment

**[EDGE]** Graceful nil handling: `voiceChat` is optional in `usePushToTalk`, mute/unmute calls use optional chaining (`muteOutgoingRef.current?.()`). No crash if voiceChat is undefined.

**[SILENT]** No silent failures. Track toggling is synchronous and deterministic. If no stream exists yet, `muteOutgoing`/`unmuteOutgoing` are no-ops (stream ref is null).

**[TEST]** 11 tests covering all 4 ACs plus edge cases (repeat keys, missing voiceChat handle, slow transcription). Call order tracking validates temporal guarantees.

**[DOC]** VoiceChatHandle interface and UseVoiceChatReturn interface self-document the API contract. No external docs needed.

**[TYPE]** Full TypeScript coverage. `muteOutgoing` and `unmuteOutgoing` added to `UseVoiceChatReturn` interface. `VoiceChatHandle` already existed in usePushToTalk.

**[SEC]** No security concerns. Track muting is a local operation with no network implications beyond silencing the outgoing audio.

**[SIMPLE]** Implementation is minimal — reuses existing `localStreamRef` pattern from `setMuted`. No new abstractions introduced.

**[RULE]** Follows existing patterns: `useCallback` for memoization, ref-based access for stream, optional chaining for nullable handles.

### Subagent Results

| Agent | Status | Findings |
|-------|--------|----------|
| self-review | complete | AC-4 ordering fix was the key implementation change; muteOutgoing/unmuteOutgoing follow existing setMuted pattern |

All received: Yes

### Architect (reconcile)
No design deviations to reconcile. Implementation matches spec exactly. The choice to toggle `localStreamRef` tracks directly (rather than iterating PeerMesh senders) is equivalent because WebRTC senders reference the same track objects — disabling the source track silences all senders.
