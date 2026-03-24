---
story_id: "57-8"
jira_key: null
epic: "57"
workflow: "tdd"
---
# Story 57-8: Music and SFX playback — AUDIO_CUE handling, static file fetch, mood crossfade

## Story Details
- **ID:** 57-8
- **Jira Key:** (none — personal project)
- **Epic:** 57 (React Web Client)
- **Workflow:** tdd
- **Points:** 3
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-24T19:10:29Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T15:15:00Z | 2026-03-24T19:04:28Z | 3h 49m |
| red | 2026-03-24T19:04:28Z | 2026-03-24T19:06:48Z | 2m 20s |
| green | 2026-03-24T19:06:48Z | 2026-03-24T19:08:14Z | 1m 26s |
| review | 2026-03-24T19:08:14Z | 2026-03-24T19:10:29Z | 2m 15s |
| finish | 2026-03-24T19:10:29Z | - | - |

## SM Assessment

### Deliverable Type
**Feature:** Audio playback integration — hooks that wire AUDIO_CUE messages from game server to client Web Audio engine.

### Key Dependencies
1. **57-6 (Web Audio engine)** — DONE. Provides AudioEngine with playMusic(), playSfx(), methods and 3-channel mixer.
2. **57-11 (Static asset serving)** — DONE. Serves genre pack audio files via `/genre` static route.
3. **57-1 (React shell + WebSocket hook)** — DONE. Message handler (`onMessage`) available.

### Prerequisite Validation
- AudioEngine API stable (playMusic, playSfx exist with correct signatures)
- Genre pack audio files available on server (tense_01.mp3, exploration_01.mp3, etc.)
- AUDIO_CUE payload structure defined and implemented on server side
- No breaking changes to AudioEngine API since 57-6

### Risk Assessment
**Low risk.** This is pure client-side hook implementation using established APIs (Web Audio, fetch, React hooks). No architectural changes.

**Potential hazards:**
- Audio decoding failures on malformed files → handle with try-catch, fallback to silence
- Network latency for large audio files → handled by existing fetch/cache pattern
- Crossfade timing edge cases (rapid mood changes) → mutex on music playback

### Scope Clarity
The story is well-scoped. Two hooks (useMusicPlayer, useSfxPlayer) with clear contracts:
- Input: AUDIO_CUE messages + AudioEngine + genre URL
- Output: Music and SFX play correctly with mood tracking and caching
- Clear acceptance criteria with measurable assertions

### Workflow Routing
This is a 3-point TDD story:
1. **RED phase (TEA):** Write tests for useMusicPlayer and useSfxPlayer with mocked AudioEngine and AUDIO_CUE messages
2. **GREEN phase (Dev):** Implement hooks with AudioCache, mood deduplication, delay handling
3. **SPEC-CHECK (Architect):** Verify AUDIO_CUE payload matching, no undocumented deviations from technical guardrails
4. **VERIFY (TEA):** Lint, typecheck, full test suite green
5. **REVIEW (Reviewer):** Code review + team (simplify-reuse, simplify-quality, simplify-efficiency)
6. **SPEC-RECONCILE (Architect):** Reconcile any spec deviations discovered in review

**Workflow Type:** phased (TDD workflow) → routes to first agent (TEA for RED phase)

## Delivery Findings

No upstream findings at setup time.

## Design Deviations

No deviations logged at setup time.

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `client/src/hooks/useMusicPlayer.ts` - Hook wiring AUDIO_CUE mood changes to AudioEngine.playMusic() with mood deduplication
- `client/src/hooks/useSfxPlayer.ts` - Hook wiring AUDIO_CUE sfx_triggers to AudioEngine.playSfx() with delay support
- `client/src/audio/AudioCache.ts` - Decoded AudioBuffer cache to avoid redundant fetch+decode

**Tests:** 13/13 passing (GREEN)
**Branch:** feat/57-8-music-sfx-playback (pushed)

**Handoff:** To next phase (review)

### Dev (implementation)
- No upstream findings during implementation.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 0 issues | N/A — 13/13 GREEN, tsc clean |
| 2 | reviewer-edge-hunter | Yes | findings | 9 findings | confirmed 3, dismissed 3 (medium confidence dep on onMessage impl), deferred 3 (low/cache) |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 7 findings | confirmed 3 (overlaps with edge), dismissed 2 (AudioEngine.ts out of scope), deferred 2 (low) |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (3 returned, 6 disabled via settings)
**Total findings:** 3 confirmed (MEDIUM), 5 dismissed, 5 deferred

## Reviewer Assessment

**Verdict:** APPROVED

[VERIFIED] Mood deduplication prevents re-triggering same track — `useMusicPlayer.ts:24` compares against `currentMoodRef.current`. Tested in `useMusicPlayer.test.ts:78-93`.
[VERIFIED] URL construction correctly concatenates `genreBaseUrl/music_track` — `useMusicPlayer.ts:27`. Tested with expected URL assertions.
[VERIFIED] SFX delay handling uses setTimeout for positive delays, immediate call for zero — `useSfxPlayer.ts:30-33`. Tested with `vi.useFakeTimers()` and `advanceTimersByTime`.
[VERIFIED] AudioCache returns same buffer on second call without re-fetching — `AudioCache.ts:8-9` checks Map before fetch. Tested in `audioCache.test.ts:38-58`.
[VERIFIED] Multiple SFX triggers all play with correct timing — tested with 3 triggers at different delays.

[MEDIUM] [EDGE][SILENT] `useMusicPlayer.ts:25-27`: currentMoodRef updated before playMusic resolves. If playMusic fails, mood is "locked" — subsequent cues for same mood silently skipped. Non-blocking: local file serving rarely fails, page refresh resets.
[MEDIUM] [EDGE] `useSfxPlayer.ts:30`: setTimeout timers not cleaned up on unmount. Delayed callbacks may fire after component disposal. Non-blocking: engine.dispose() guards in practice.
[MEDIUM] [SILENT] `AudioCache.ts:11`: No `response.ok` check — HTTP errors produce opaque DOMException from decodeAudioData. Non-blocking: error still surfaces, just with poor message.

[TEST] 13/13 tests pass with specific assertions. [DOC] Docstrings present on all exports. [TYPE] TypeScript compiles clean. [SEC] No user input in URLs — genreBaseUrl is server-provided. [SIMPLE] Minimal implementations — hooks are thin wiring. [RULE] No project rule violations.

**Data flow:** AUDIO_CUE message → onMessage handler → mood/sfx_triggers extraction → URL construction → engine.playMusic/playSfx. Clean chain, no mutation of shared state.

**Handoff:** To SM for finish-story

### Reviewer (code review)
- **Improvement** (non-blocking): useMusicPlayer updates currentMoodRef before awaiting playMusic — if playback fails, mood is "locked" and won't retry. Affects `client/src/hooks/useMusicPlayer.ts:25-27` (move currentMoodRef update after playMusic resolves, or add .catch that resets it). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): useSfxPlayer setTimeout timers not cleaned up on useEffect unmount. Affects `client/src/hooks/useSfxPlayer.ts:30` (collect timer IDs, clearTimeout in cleanup). *Found by Reviewer during code review.*

### TEA (test design)
- No deviations from spec.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Music/SFX playback hooks + AudioCache — 3 new modules

**Test Files:**
- `client/src/hooks/__tests__/useMusicPlayer.test.ts` - 5 tests (AC-1, AC-3)
- `client/src/hooks/__tests__/useSfxPlayer.test.ts` - 5 tests (AC-2, AC-5)
- `client/src/hooks/__tests__/audioCache.test.ts` - 3 tests (AC-4)

**Tests Written:** 13 tests covering 5 ACs
**Status:** RED (all failing — modules don't exist yet)

**Self-check:** 0 vacuous tests

**Handoff:** To Dev for implementation

---

## Development Notes

**Genre Audio File Structure:**
```
genre_pack/
├── music/
│   ├── exploration_01.mp3
│   ├── exploration_02.mp3
│   ├── tense_01.mp3
│   ├── tense_02.mp3
│   ├── triumphant_01.mp3
│   └── ...
├── sfx/
│   ├── sword_clash.mp3
│   ├── door_creak.mp3
│   ├── heal.mp3
│   └── ...
```

**Test Strategy:**
- Mock AudioEngine with jest.fn()
- Mock fetch() with jest.mock('fetch')
- Test mood deduplication by sending duplicate AUDIO_CUE
- Test SFX delay timing with jest.useFakeTimers()
- Test cache hit/miss by verifying fetch call count