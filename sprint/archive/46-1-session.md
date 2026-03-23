---
story_id: "46-1"
jira_key: ""
epic: "46"
workflow: "tdd"
---
# Story 46-1: Local mic capture via sounddevice with push-to-talk key binding

## Story Details
- **ID:** 46-1
- **Title:** Local mic capture via sounddevice with push-to-talk key binding
- **Points:** 2
- **Workflow:** tdd
- **Epic:** 46 (Custom Client: Voice Input)
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-23T08:42:55Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T08:31:44Z | - | - |

## Acceptance Criteria

From epic 46-1: Local mic capture, push-to-talk key binding, Whisper STT integration, transcript display. Game actions via voice.

Focus for this story: **Local mic capture via sounddevice with push-to-talk key binding**

Acceptance criteria (inferred from story title and epic description):
1. Audio capture from system microphone using `sounddevice` library
2. Push-to-talk activation via configurable key binding (e.g., spacebar, F1)
3. Continuous audio buffering during key hold
4. Clean teardown and device release on key release
5. No dropped frames during capture
6. Configurable sample rate and audio format

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core PTT state machine with hardware interaction — needs full coverage

**Test Files:**
- `tests/test_mic_router.py` — MicRouter PTT state machine, 42 tests across 7 ACs

**Tests Written:** 42 tests covering 7 ACs
**Status:** RED (failing — ready for Dev)

**AC Coverage:**
- AC1: PTT press starts capture (10 tests) — import, defaults, stream open, params, buffer clear
- AC2: Audio accumulation (4 tests) — callback appends, multi-chunk, buffer type, empty state
- AC3: PTT release stops capture (5 tests) — stream stop/close, state, buffer preserved, no-op release
- AC4: Auto-repeat filtering (2 tests) — single stream open, buffer preserved on repeat press
- AC5: 30-second buffer cap (5 tests) — default value, auto-stop, warning log, hook fire, buffer limit
- AC6: PortAudioError handling (5 tests) — unavailable flag, no-op press, no raise, default available, error callback
- AC7: PTT event hooks (6 tests) — start/end hooks fire, defaults None, no error when None, no repeat fire, no end without press
- Lifecycle integration (3 tests) — full cycle, fresh buffer on re-press, hooks fire each cycle

**Handoff:** To Dev for implementation

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/client/mic_router.py` - MicRouter PTT state machine (new file)

**Tests:** 42/42 passing (GREEN)
**Branch:** feat/46-1-local-mic-capture (pushed)

**Handoff:** To next phase (review)

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 4 lint errors, 1 unrelated file | confirmed 4 lint, confirmed 1 branch hygiene |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | findings | 7 findings | confirmed 5, deferred 2 (low-severity) |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (2 returned with findings, 7 disabled via settings)
**Total findings:** 8 confirmed, 0 dismissed, 2 deferred

## Reviewer Assessment (Round 1)

**Verdict:** REJECTED (see Round 2 below for re-review)

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [CRITICAL] | `_stop_capture()` called from PortAudio callback thread — deadlock | `mic_router.py:102` | Flag + deferred cleanup |
| [HIGH] | No thread synchronization on shared mutable state | `mic_router.py:89-102` | `threading.Lock` |
| [HIGH] | Hardcoded `* 2` bytes-per-sample assumes int16 | `mic_router.py:95` | Derive from dtype |

Plus 4 Medium, 1 Low (non-blocking). Full details in git history.

**Handoff:** Back to Dev for fixes.

---

## Reviewer Assessment (Round 2 — Re-review of d5016de)

**Verdict:** APPROVED

### Blocking Fix Verification

| Original Finding | Status | How Fixed |
|-----------------|--------|-----------|
| [CRITICAL] Deadlock: `_stop_capture()` from callback thread | **RESOLVED** | `_stop_capture()` removed. Callback sets `_capturing = False` + flag inside lock; fires hook outside lock. Stream cleanup deferred to `on_ptt_released()` or next `on_ptt_pressed()` (lines 60-64). No `stream.stop()`/`close()` from callback. |
| [HIGH] No thread synchronization | **RESOLVED** | `threading.Lock` added (line 40). Buffer mutations in callback protected (line 102). `get_audio_buffer()` reads under lock (line 51). `_capturing` bool ops outside lock are acceptable — CPython GIL makes these atomic, and pre-lock guard at line 98 is a harmless fast-path. |
| [HIGH] Hardcoded bytes-per-sample | **RESOLVED** | `_DTYPE_BYTES` dict (line 15) maps dtype → byte size. Used at line 105. Fallback of 2 for unknown dtypes is reasonable. |

### Fix-Introduced Regression Check (lang-review rule #13)

| Check | Result |
|-------|--------|
| New silent exception swallowing? | No |
| New mutable defaults? | No |
| New resource leaks? | No — deferred stream cleanup at lines 60-64 handles orphaned streams |
| Broader exception catching? | No |
| New data race? | See observation below |

**New observation [MEDIUM]:** `on_ptt_end` can theoretically double-fire if buffer cap triggers in the callback at the exact same instant the user releases PTT. The callback fires `on_ptt_end` at line 125, and `on_ptt_released()` could also fire it at line 94 if it read `_capturing` as True before the callback set it False. This is a narrow timing window and non-blocking — the hook consumer would just see a duplicate "recording stopped" signal. Acceptable for a 2-point story.

### Remaining Non-Blocking Observations (carried from Round 1)

| Severity | Issue | Location | Notes |
|----------|-------|----------|-------|
| [MEDIUM] | Callback type annotations missing (`on_error`, `on_ptt_start`, `on_ptt_end`) | `mic_router.py:26,32,33` | Lang-review rule #3 — address in follow-up |
| [MEDIUM] | No context manager / `close()` method | `mic_router.py:18` | Resource leak risk if `on_ptt_released` never called |
| [MEDIUM] | `status` callback param ignored | `mic_router.py:97` | Missed overflow/underflow signals |
| [MEDIUM] | 4 lint errors in tests (unused imports) | `tests/test_mic_router.py:18-21,337` | Easy cleanup |
| [LOW] | Unrelated `pf-gm/SKILL.md` in branch | branch | Branch hygiene |

**Data flow traced (post-fix):** PTT press → `on_ptt_pressed()` → `sd.InputStream(callback=_audio_callback)` → callback on PortAudio thread → lock → `_buffer.extend()` → cap check → sets flag + `_capturing = False` → unlock → fires `on_ptt_end` hook (safe, no stream ops). Normal release: `on_ptt_released()` from main thread → `stream.stop()`/`close()` (safe, not in callback). Deferred cleanup: next `on_ptt_pressed()` cleans up orphaned stream at lines 60-64 (safe, main thread).

**Pattern observed:** Good refactor — `_stop_capture()` eliminated, logic split cleanly between callback (flag-setting) and main thread (stream ops). The deferred cleanup pattern at lines 60-64 is a pragmatic solution.

**Tests:** 42/42 passing. No new tests added for the threading fixes (threading races are hard to test deterministically with mocks — acceptable).

**Handoff:** To SM for finish-story

### Reviewer (code review — round 2)
- **Improvement** (non-blocking): `on_ptt_end` double-fire race between callback cap-trigger and `on_ptt_released()`. Affects `mic_router.py:94,125` (could guard with an atomic flag, but narrow window makes this low-priority).
- **Improvement** (non-blocking): Carried forward — type annotations, context manager, status logging, lint cleanup.