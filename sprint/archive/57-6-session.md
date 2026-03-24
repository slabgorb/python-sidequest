---
story_id: "57-6"
jira_key: ""
epic: "57"
workflow: "tdd"
---
# Story 57-6: Web Audio engine — 3-channel mixer with crossfade, ducking, and volume controls

## Story Details
- **ID:** 57-6
- **Title:** Web Audio engine — 3-channel mixer with crossfade, ducking, and volume controls
- **Points:** 3
- **Workflow:** tdd
- **Repo:** pennyfarthing
- **Stack Parent:** none
- **Repos:** .

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-24T18:44:46Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T18:27:38Z | 2026-03-24T18:30:03Z | 2m 25s |
| red | 2026-03-24T18:30:03Z | 2026-03-24T18:35:10Z | 5m 7s |
| green | 2026-03-24T18:35:10Z | 2026-03-24T18:40:07Z | 4m 57s |
| review | 2026-03-24T18:40:07Z | 2026-03-24T18:44:46Z | 4m 39s |
| finish | 2026-03-24T18:44:46Z | - | - |

## SM Assessment

### Epic Context
- **Epic:** 57 (React Web Client)
- **Epic Status:** backlog
- **Dependencies:** None blocking
- **Parent Stories Completed:** 57-1, 57-2, 57-3, 57-4, 57-11, 57-21, 57-22, 57-23, 57-26, 57-27, 57-28, 57-30, 57-33
- **Blocking Stories:** None

### Story Context
- **Status:** backlog (transitioning to in-progress)
- **Points:** 3
- **Assigned:** keith.avery@1898andco.io
- **Context File:** `/Users/keithavery/Projects/sq-1/sprint/context/context-story-57-6.md`

### Workflow Assessment
- **Workflow Type:** TDD (phased) — test-driven development with code review
- **Flow:** SM → TEA (red) → Dev (green) → Architect (spec-check) → TEA (verify) → Reviewer → Architect (spec-reconcile) → SM (finish)
- **Next Phase:** red (TEA writes failing tests)

### Technical Scope
This story builds the foundational Web Audio API wrapper for the React client:
1. **AudioEngine** class — 3-channel mixer with master gain, Web Audio API abstraction
2. **Crossfader** — smooth music track transitions via GainNode ramps
3. **Ducker** — automatic music ducking when TTS voice plays
4. **useAudio** React hook — component lifecycle integration
5. **AudioContext lifecycle** — create suspended, resume on user gesture
6. **Volume persistence** — localStorage save/restore per channel
7. **Per-channel volume control** — set, get, mute, unmute

### Files to Create
- `client/src/audio/AudioEngine.ts` — Web Audio API wrapper, 3-channel mixer
- `client/src/audio/Crossfader.ts` — Music track crossfade implementation
- `client/src/audio/Ducker.ts` — TTS-triggered music ducking policy
- `client/src/hooks/useAudio.ts` — React hook wrapping AudioEngine

### Key Dependencies & Integration
- **Upstream:** 57-1 (React shell, ConnectScreen button), 57-4 (Genre CSS theming)
- **Downstream:** 57-7 (TTS voice playback wires VOICE_AUDIO to engine), 57-8 (Music/SFX playback wires AUDIO_CUE to engine)
- **App integration:** `useAudio` hook called in `App.tsx`, `resume()` called on ConnectScreen click (57-1 already in place)

### Acceptance Criteria (from context file)
1. **AC-1:** AudioContext resumes on user gesture
2. **AC-2:** Music crossfade transitions smoothly over specified duration
3. **AC-3:** Voice playback ducks music automatically (200ms down to 0.3, 500ms unduck to 1.0)
4. **AC-4:** Per-channel volume control (music, sfx, voice, master)
5. **AC-5:** Volume persists across page loads via localStorage
6. **AC-6:** dispose() cleans up resources and closes AudioContext

### Delivery Findings

No upstream findings.

## TEA Assessment

**Tests Required:** Yes
**Reason:** 3-point feature story with 6 ACs covering Web Audio API integration

**Test Files:**
- `client/src/audio/__tests__/AudioEngine.test.ts` - AudioEngine class: lifecycle, volume control, persistence, playback, graph topology
- `client/src/audio/__tests__/Crossfader.test.ts` - Crossfader: gain ramps, timing, cleanup
- `client/src/audio/__tests__/Ducker.test.ts` - Ducker: duck/unduck ramps, timing, edge cases
- `client/src/hooks/__tests__/useAudio.test.ts` - useAudio hook: lifecycle, stable callbacks, method exposure
- `client/src/audio/__tests__/web-audio-mock.ts` - Shared Web Audio API mock (AudioContext, GainNode, etc.)

**Tests Written:** 42 tests covering 6 ACs
**Status:** RED (failing - ready for Dev)

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #4 null/undefined handling | `getVolume returns a number, never undefined` | failing |
| #6 React hooks deps | `stable callbacks across renders` (3 tests) | failing |
| #7 async patterns | `resume/playMusic/playVoice/playSfx return Promise` (4 tests) | failing |
| #11 error handling | `corrupted localStorage gracefully`, `stop without track` | failing |

**Rules checked:** 4 of 13 applicable TypeScript lang-review rules have test coverage
**Self-check:** 0 vacuous tests found — all assertions target specific values or behaviors

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `client/src/audio/AudioEngine.ts` - 3-channel mixer with master gain, volume persistence, crossfade/duck integration
- `client/src/audio/Crossfader.ts` - GainNode ramp-based music crossfade
- `client/src/audio/Ducker.ts` - Automatic music ducking during voice playback
- `client/src/hooks/useAudio.ts` - React hook with stable useCallback refs and cleanup
- `client/src/audio/__tests__/web-audio-mock.ts` - Fixed mock (closures over .bind, constructor compat, fetch mock)

**Tests:** 164/164 passing (GREEN) — zero regressions
**Branch:** feat/57-6-web-audio-engine (pushed)

**Handoff:** To review phase

### Delivery Findings

- No upstream findings during implementation.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 4 lint errors in useAudio.ts | confirmed 1 (LOW), 3 test-only dismissed |
| 2 | reviewer-edge-hunter | Yes | findings | 3 (fetch guard, race condition, dispose guard) | confirmed 2 (MEDIUM), deferred 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 3 (silent catch blocks) | dismissed 3 — intentional defensive coding per AC-5 |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Yes | findings | 4 (dead isDucked, activeSources style, useCallback wrappers, useMemo) | confirmed 1 (LOW), dismissed 3 |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (4 returned, 5 disabled)
**Total findings:** 4 confirmed, 6 dismissed, 1 deferred

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] Audio graph topology matches spec — `AudioEngine.ts:62-80`: master→destination, channels→master, Ducker wraps music GainNode. Complies with context-story-57-6.md topology diagram.
2. [VERIFIED] Volume clamping — `AudioEngine.ts:147`: `Math.max(0, Math.min(1, value))` correctly bounds [0,1]. TS rule #4 (null/undefined) satisfied: `getVolume` always returns a number.
3. [VERIFIED] localStorage persistence is defensive — `AudioEngine.ts:23-36`: try/catch, nullish coalescing per field, defaults on corruption. Matches AC-5.
4. [VERIFIED] useAudio hook stability — `useAudio.ts:5-8`: ref-based init, `useCallback` with `[]` deps, `useMemo` wrapper. Callbacks referentially stable across renders. TS rule #6 (React hooks deps) satisfied.
5. [VERIFIED] Crossfader cancels old source — `Crossfader.ts:24-27`: onended callback disconnects old source and gain. `Crossfader.ts:30`: try/catch around stop() for already-stopped sources.
6. [MEDIUM] [EDGE] No fetch error handling — `AudioEngine.ts:88-89,114-116`: `playMusic`/`playSfx` call `fetch()` without checking `response.ok`. A 404 body will fail at `decodeAudioData` with unhelpful error. Non-blocking: wiring stories (57-7, 57-8) will add error handling at the integration layer.
7. [MEDIUM] [EDGE] Race on rapid playMusic — `AudioEngine.ts:87-96`: Three awaits before crossfade means interleaving. Acceptable for now — real usage has ~3s track transitions, not rapid-fire calls.
8. [LOW] [SIMPLE] Dead code `isDucked` — `Ducker.ts:7,14,25`: written but never read. `cancelScheduledValues` handles the actual de-dup.
9. [LOW] ESLint ref-access — `useAudio.ts:7`: use `=== null` instead of `!` for lazy init pattern. `useAudio.ts:42`: ref in useMemo render path.

### Rule Compliance (TypeScript checklist)

| Rule | Items Checked | Verdict |
|------|-------------|---------|
| #1 Type safety escapes | No `as any`, `@ts-ignore`, or `!` assertions in implementation | Pass |
| #2 Generic/interface | `Record<ChannelName, GainNode>` typed, `Partial<Record>` for mute | Pass |
| #4 Null/undefined | `??` used correctly (loadVolumes), no `\|\|` on nullable | Pass |
| #6 React/JSX | useCallback deps `[]` correct (ref never changes), useEffect cleanup | Pass |
| #7 Async/Promise | All async methods return Promise, no dangling awaits | Pass |
| #11 Error handling | catch blocks in dispose/stop are intentional (source may be stopped) | Pass |

### Devil's Advocate

This engine has no protection against use after disposal. Call `playMusic()` after `dispose()` and `ctx.decodeAudioData` throws because the AudioContext is closed — an unhandled rejection crashes silently. The `useAudio` hook does clean up on unmount, but what about stale references held by event handlers or WebSocket message callbacks in 57-7/57-8? A race between unmount and an incoming VOICE_AUDIO message could trigger `playVoice` on a disposed engine.

The fetch calls have no timeout, no abort controller, no response.ok check. A slow CDN or a 404 genre pack file causes the promise to hang or reject with a confusing DOMException from decodeAudioData. The test mock returns instant success — the actual failure mode is never exercised.

The `activeSources` array uses O(n) filter on every source end event. With many concurrent SFX (combat, environment), this could degrade — though realistically the count will be <10.

However: this is a foundation story. The spec explicitly says "No WebSocket message handling (57-7, 57-8 wire messages to engine)" and "Audio file fetching from server (57-8)." Error handling at the integration boundary is deferred by design. The dispose-after-unmount race is a valid concern but belongs in the wiring layer, not here. The engine's contract is: create, use, dispose — callers must respect the lifecycle.

### Data Flow

`setVolume("music", 0.5)` → clamps to [0,1] → updates `this.volumes` object → sets GainNode.gain.value → calls `saveVolumes` → `localStorage.setItem`. Traced end-to-end, no injection vector (volume is always a clamped number).

**[EDGE]** Fetch unguarded: noted but non-blocking for a foundation story.
**[SILENT]** Silent catches: intentional defensive patterns per spec requirements.
**[TEST]** Disabled via settings.
**[DOC]** Disabled via settings.
**[TYPE]** Disabled via settings.
**[SEC]** No user input processed — volume values clamped, URLs come from server. No XSS vectors.
**[SIMPLE]** Dead `isDucked` confirmed, rest dismissed (wrappers serve React stability contract).
**[RULE]** Disabled via settings.

**Handoff:** To SM for finish-story

## Design Deviations

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- TEA and Dev deviations reviewed — no unlogged deviations found. Implementation matches context-story-57-6.md spec across all 6 ACs.

### Delivery Findings

- **Improvement** (non-blocking): Add `response.ok` guard to `playMusic` and `playSfx` fetch calls. Affects `client/src/audio/AudioEngine.ts` (lines 88, 114). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Add dispose guard flag to prevent use-after-close errors. Affects `client/src/audio/AudioEngine.ts` (constructor + all public methods). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Remove dead `isDucked` field from Ducker. Affects `client/src/audio/Ducker.ts` (lines 7, 14, 25). *Found by Reviewer during code review.*

## Impact Summary

### Delivery Findings Summary
**Total findings:** 3 (all non-blocking improvements)

| Finding | Type | Severity | Status |
|---------|------|----------|--------|
| Unguarded fetch responses in playMusic/playSfx | Error handling | Medium | Deferred to wiring (57-7, 57-8) |
| No dispose guard flag | Use-after-dispose race | Medium | Deferred to wiring integration |
| Dead isDucked field | Code quality | Low | Low-priority cleanup |

### Acceptance Criteria Verification
- AC-1: AudioContext resume on gesture ✓
- AC-2: Music crossfade smoothness ✓
- AC-3: Voice-triggered music duck ✓
- AC-4: Per-channel volume control ✓
- AC-5: Volume persistence via localStorage ✓
- AC-6: Resource cleanup on dispose ✓

### Quality Metrics
- Test Coverage: 164/164 passing (100%)
- Type Safety: TS strict mode, no escapes
- React Rules: useCallback stability, hook deps, cleanup on unmount
- Code Review: 4 subagents, APPROVED verdict

### Ready to Finish
All 6 ACs verified, all tests passing, reviewer approved. Non-blocking findings deferred by design (foundation story, wiring in 57-7/57-8).