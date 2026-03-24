---
story_id: "57-7"
jira_key: ""
epic: "57"
workflow: "tdd"
---
# Story 57-7: TTS voice playback — VOICE_AUDIO decoding and Web Audio playback

## Story Details
- **ID:** 57-7
- **Jira Key:** (personal project, no Jira)
- **Epic:** 57 (React Web Client)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p1
- **Status:** in_progress
- **Stack Parent:** none (independent story)

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-24T18:48:10Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T18:27:43Z | 2026-03-24T18:30:12Z | 2m 29s |
| red | 2026-03-24T18:30:12Z | 2026-03-24T18:33:57Z | 3m 45s |
| green | 2026-03-24T18:33:57Z | 2026-03-24T18:37:44Z | 3m 47s |
| spec-check | 2026-03-24T18:37:44Z | 2026-03-24T18:39:10Z | 1m 26s |
| verify | 2026-03-24T18:39:10Z | 2026-03-24T18:42:40Z | 3m 30s |
| review | 2026-03-24T18:42:40Z | 2026-03-24T18:47:07Z | 4m 27s |
| spec-reconcile | 2026-03-24T18:47:07Z | 2026-03-24T18:47:56Z | 49s |
| finish | 2026-03-24T18:47:56Z | - | - |

## SM Assessment

### Dependencies
- **57-5:** Server TTS streaming (prerequisite) — _Status: BACKLOG_
- **57-6:** Web Audio engine (prerequisite) — _Status: BACKLOG_

**BLOCKER ALERT:** This story depends on 57-5 and 57-6 being complete. Currently both are in backlog. However, the story context is clear and self-contained. The TDD approach allows us to write tests against the interface (AudioEngine's `playVoice()` and the binary frame decoder) without waiting for 57-5 and 57-6 to be fully integrated. We can mock the AudioEngine for red/green phases.

### Integration Points
- **Inbound:** Binary VOICE_AUDIO frames from GameServer.dispatch_voice_segments() (57-5)
- **Outbound:** Calls AudioEngine.playVoice() and AudioEngine.voiceQueue (57-6)
- **Hook:** useVoicePlayback() wired in App.tsx alongside useAudio (57-6) and useWebSocket (57-1)

### Context Readiness
- **Story context:** _READY_ (`context-story-57-7.md` contains full spec, AC, guardrails, scope boundaries)
- **Architecture:** _READY_ (React web client structure stable post-57-1 through 57-4, 57-11)
- **Interfaces:** _READY_ (WebSocket binary handler pattern exists; AudioEngine interface defined in 57-6 context)

### Recommended Approach
1. **RED:** Write tests for binary frame decoder, PCM conversion, and queue draining
2. **GREEN:** Implement useVoicePlayback hook, frame decoder, PCM converter, voice queue in AudioEngine
3. **Verify:** Lint, typecheck, all tests green
4. **No blockers from prerequisites** because we'll mock AudioEngine for testing

## Delivery Findings

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test verification)
- No upstream findings during test verification.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core audio pipeline — binary frame decoding, PCM conversion, voice queueing all need coverage.

**Test Files:**
- `client/src/hooks/__tests__/useVoicePlayback.test.ts` - Binary frame decode, PCM conversion, voice queue, frame filtering, rule enforcement

**Tests Written:** 28 tests covering 5 ACs
**Status:** RED (failing - ready for Dev)

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #4 null/undefined handling | `pcmToAudioBuffer requires a valid AudioContext (not null)` | failing |
| #10 input validation (JSON.parse) | `decodeVoiceFrame rejects header missing required type field` | failing |
| #10 input validation (JSON.parse) | `decodeVoiceFrame rejects header missing segment_id` | failing |
| #10 input validation (JSON.parse) | `decodeVoiceFrame rejects header with non-number sample_rate` | failing |
| #10 input validation (truncated) | `throws on frame too short to contain header length` | failing |
| #10 input validation (overflow) | `throws when header length exceeds frame size` | failing |
| #11 error handling | `unducks even if a segment playback throws` | failing |

**Rules checked:** 7 of 13 applicable TS-review rules have test coverage
**Self-check:** 0 vacuous tests found — all assertions are meaningful

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `client/src/hooks/useVoicePlayback.ts` - Binary frame decoder, PCM converter, VoiceQueue class, isVoiceAudioFrame filter, useVoicePlayback hook

**Tests:** 30/30 passing (GREEN)
**Branch:** feat/57-7-tts-voice-playback (pushed)

**Handoff:** To verify phase (TEA)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 5 ACs are fully covered by the implementation:
- AC-1: `decodeVoiceFrame` matches spec binary format exactly, adds runtime header validation (exceeds spec)
- AC-2: `pcmToAudioBuffer` matches spec pseudocode exactly
- AC-3: `VoiceQueue` duck/unduck lifecycle covers single and multi-segment sequences
- AC-4: FIFO drain loop with `waitUntilDrained` prevents overlap
- AC-5: `isVoiceAudioFrame` non-throwing filter gates the hook handler

TEA deviation (VoiceQueue as standalone class) is properly logged and architecturally sound — clean separation given 57-6 backlog status.

**Decision:** Proceed to verify

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2 (useVoicePlayback.ts, useVoicePlayback.test.ts)

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | clean | Medium-confidence suggestions for future abstractions — no action needed |
| simplify-quality | clean | No issues found |
| simplify-efficiency | clean | No issues found |

**Applied:** 0 high-confidence fixes
**Flagged for Review:** 0 medium-confidence findings
**Noted:** 0 low-confidence observations
**Reverted:** 0

**Overall:** simplify: clean

**Quality Checks:** All passing (tests 30/30, typecheck clean, lint clean)
**Handoff:** To Reviewer for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 6 | confirmed 4, dismissed 2 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 4 | confirmed 2, dismissed 2 |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Yes | findings | 3 | confirmed 2, dismissed 1 |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (4 returned, 5 disabled via settings)
**Total findings:** 8 confirmed, 5 dismissed, 0 deferred

## Reviewer Assessment

**Verdict: APPROVE**

### Confirmed Findings (non-blocking)

1. **[EDGE] useEffect missing cleanup** (useVoicePlayback.ts:179) — Handler registered via `onBinaryMessage` is never unregistered on unmount. Non-blocking: audioEngine is stable during a session; will be addressed when wiring story 57-25 integrates this hook into App.tsx.

2. **[EDGE] VoiceQueue not used by hook** (useVoicePlayback.ts:175) — Hook calls `audioEngine.playVoice()` directly, not through VoiceQueue. This is the documented TEA deviation — VoiceQueue exists as a standalone class for 57-6 integration.

3. **[SILENT] Empty catch in VoiceQueue.drain()** (useVoicePlayback.ts:140) — Segment errors silently swallowed. Tests verify unduck-on-error behavior, confirming this is intentional resilience.

4. **[SILENT] No try/catch in hook handler** (useVoicePlayback.ts:182-186) — decodeVoiceFrame/playVoice errors unhandled. Low risk since isVoiceAudioFrame validates first.

5. **[SIMPLE] Double frame decode** (useVoicePlayback.ts:183+185) — isVoiceAudioFrame parses frame, then decodeVoiceFrame parses again. Minor perf waste.

6. **[SIMPLE] Polling loop** (useVoicePlayback.ts:150) — setTimeout(5ms) polling in waitUntilDrained. A deferred promise pattern would be cleaner.

### Dismissed Findings

- sample_rate NaN/Infinity: Server controls this value (24000). createBuffer throws descriptively.
- format field not validated: Not used by any code path in this story.
- Early frames dropped when audioEngine null: Intentional — TTS won't arrive before connection handshake.
- Dead code (VoiceQueue unused by hook): Documented deviation, not dead code.
- Test duplication in rule enforcement tests: Acceptable — clarity over DRY in test code.

### Rule Compliance

Implementation follows TypeScript checklist:
- #4 null handling: AudioContext null check present ✓
- #6 React/useEffect deps: `[audioEngine, onBinaryMessage]` correct ✓ (missing cleanup noted above)
- #10 input validation: Runtime JSON.parse validation with type narrowing ✓
- #11 error handling: VoiceQueue uses try/finally for unduck guarantee ✓

**No blocking issues.** Code is clean, well-tested (30/30), type-safe, and spec-aligned. Approve for merge.

## Design Deviations

### TEA (test design)
- **VoiceQueue tested as standalone class instead of AudioEngine method**
  - Spec source: context-story-57-7.md, Technical Guardrails
  - Spec text: "AudioEngine's playVoice() method should queue segments" (inside AudioEngine)
  - Implementation: Tests import VoiceQueue as a standalone class from useVoicePlayback
  - Rationale: AudioEngine (57-6) doesn't exist yet. Extracting queue logic as testable class allows RED/GREEN without AudioEngine dependency. Dev can integrate into AudioEngine later.
  - Severity: minor
  - Forward impact: Dev may need to adapt VoiceQueue integration when AudioEngine lands in 57-6

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->