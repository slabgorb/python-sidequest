---
story_id: "30-6"
jira_key: "NONE"
epic: "30"
workflow: "tdd"
---
# Story 30-6: PlaybackScheduler voice timing integration

## Story Details
- **ID:** 30-6
- **Jira Key:** NONE (personal project)
- **Epic:** 30 — PlaybackScheduler — Speculative Compute During Voice Playback
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p2
- **Stack Parent:** 30-1 (PlaybackScheduler core — priority queue and window estimation)

## Story Context

This story integrates voice playback timing into the PlaybackScheduler system. The PlaybackScheduler manages speculative pre-generation during a character's voice playback window (typically 8-35 seconds), allowing the AI to compute the next narrative action or branching choice while the player is still listening.

The voice timing integration specifically requires:

1. **Voice duration estimation** — Hook into Piper TTS or voice actor's duration signal to determine playback window
2. **Window synchronization** — Pass voice duration to PlaybackScheduler to set correct start/end times for speculative compute
3. **Cancellation integration** — Ensure speculative work stops cleanly when voice finishes or is interrupted
4. **Telemetry hooks** — Track how many speculative results were ready before voice finished (hit rate correlation)

## Acceptance Criteria

1. Narrator agent can pass voice duration (seconds) to PlaybackScheduler during voice playback start
2. PlaybackScheduler window uses actual voice duration, not hardcoded estimate
3. Voice interruption triggers cancellation signal through CancellationManager (from 30-4)
4. Telemetry tracks voice duration vs speculative work completion (for 30-5 hit rate analysis)
5. All tests pass with voice timing mocked in test harness

## Technical Design

### Current State
- PlaybackScheduler core (30-1) has window estimation with default times
- Cancellation system (30-4) exists for stopping speculative work
- Voice actor/Piper TTS integration is active in narrator

### Integration Points
- **narrator.py** — Voice playback start needs to emit duration signal
- **orchestrator.py** — Routes voice duration to PlaybackScheduler
- **playback_scheduler.py** — Accepts voice_duration_seconds parameter to recalculate window
- **cancellation_manager.py** — Listens for voice interruption signals

### Branch Parent
This story stacks on 30-1 (feat/30-1-*). Will branch from that commit.

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-21T12:08:28Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T11:52:02Z | 2026-03-21T11:53:15Z | 1m 13s |
| red | 2026-03-21T11:53:15Z | 2026-03-21T11:57:45Z | 4m 30s |
| green | 2026-03-21T11:57:45Z | 2026-03-21T12:00:39Z | 2m 54s |
| spec-check | 2026-03-21T12:00:39Z | 2026-03-21T12:01:33Z | 54s |
| verify | 2026-03-21T12:01:33Z | 2026-03-21T12:05:00Z | 3m 27s |
| review | 2026-03-21T12:05:00Z | 2026-03-21T12:07:44Z | 2m 44s |
| spec-reconcile | 2026-03-21T12:07:44Z | 2026-03-21T12:08:28Z | 44s |
| finish | 2026-03-21T12:08:28Z | - | - |

## Sm Assessment

Story 30-6 set up for TDD workflow. Session file created, branch `feat/30-6-playback-scheduler-voice-timing` created from develop. Story context and acceptance criteria written. No Jira (personal project). Ready for RED phase — routing to TEA (Igor) for failing tests.

## Tea Assessment

**Tests Required:** Yes
**Reason:** Core integration story with 5 ACs requiring new behavior

**Test Files:**
- `tests/test_playback_voice_timing.py` — 22 tests covering all 5 ACs

**Tests Written:** 22 tests covering 5 ACs
**Status:** RED (15 failing, 7 passing on existing behavior — ready for Dev)

### AC Coverage

| AC | Tests | Status |
|----|-------|--------|
| AC1: Narrator passes actual voice duration | `test_on_playback_start_receives_actual_voice_duration`, `test_voice_duration_passed_as_milliseconds` | failing |
| AC2: Window uses actual duration | `test_on_playback_start_stores_voice_duration_for_telemetry`, `test_voice_duration_field_is_numeric_after_playback` | failing |
| AC3: Voice interruption cancellation | `test_on_voice_interrupted_*` (5 tests), `test_multiple_interruptions_are_safe` | failing |
| AC4: Telemetry tracks voice duration | `test_metrics_include_voice_duration_ms`, `test_metrics_include_speculative_ready_count`, `test_voice_duration_in_metrics_reset_on_new_playback`, `test_completed_before_voice_end_counted_correctly` | failing |
| AC5: Voice timing mockable | `test_scheduler_accepts_zero_voice_duration`, `test_scheduler_accepts_very_short/long_voice_duration` | passing (existing behavior) |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #3 Type annotations at boundaries | New methods tested via mock spies | deferred to impl |
| #6 Test quality | Self-check pass: fixed 2 vacuous tests (no-assertion + missing assert) | clean |
| #9 Async/await pitfalls | All async tests use pytest.mark.asyncio, proper await patterns | clean |

**Rules checked:** 3 of 13 applicable python lang-review rules have direct relevance
**Self-check:** 2 vacuous tests found and fixed (test_voice_duration_field_is_numeric, test_concurrent_playback)

### Key Implementation Notes for Dev

1. **orchestrator.py:1150** — Replace `len(tts_text) * 60` with actual TTS duration sum
2. **playback_scheduler.py** — Add `on_voice_interrupted()` method and `_voice_duration_ms` field
3. **playback_scheduler.py** — Add `voice_duration_ms` and `tasks_completed_before_voice_end` to metrics
4. **orchestrator.py** — Sum `AudioSegment.duration_ms` from synthesis pipeline before calling `on_playback_start`

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/playback_scheduler.py` — Added `_voice_duration_ms` field, `on_voice_interrupted()` method, `voice_duration_ms` and `tasks_completed_before_voice_end` metrics, voice duration clamping in `on_playback_start`
- `sidequest/orchestrator.py` — Restructured `_process_voice_narration` to collect synthesis segments first, sum actual `duration_ms`, then pass to `on_playback_start` instead of rough `len(text)*60` estimate

**Tests:** 22/22 passing (GREEN), 80/80 existing tests passing (no regressions)
**Branch:** feat/30-6-playback-scheduler-voice-timing (pushed)

**Handoff:** To next phase (verify)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 5 ACs are satisfied by the implementation:
- AC1/AC2: Orchestrator now collects synthesis segments eagerly and sums actual `duration_ms` before calling `on_playback_start`. The rough `len(text)*60` estimate is eliminated.
- AC3: Voice interruption cancellation via `on_voice_interrupted()` on PlaybackScheduler. Deviation from "CancellationManager" spec is documented and justified — no such class exists; the new method follows the existing `on_player_input()` pattern.
- AC4: Two new metrics (`voice_duration_ms`, `tasks_completed_before_voice_end`) properly tracked and reset per playback cycle. `tasks_completed_before_voice_end` uses wall-clock deadline comparison — sound approach for hit-rate analysis.
- AC5: All 22 tests use mocked synthesis streams; 102 total tests passing.

Both TEA and Dev deviation entries are properly formatted with all 6 fields. The eager-collection tradeoff is architecturally sound — narrations are short, and accurate timing is worth the minor memory overhead.

**Decision:** Proceed to verify

## Tea Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 3

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 4 findings | Duration extraction helper, sum_segment_durations, normalize_drama_weight, duplicate clamping |
| simplify-quality | 4 findings | AC1 docstring seconds→ms, "teth" persona voice, unused import, silent exception |
| simplify-efficiency | 7 findings | Unused _current_drama_weight, _empty_metrics abstraction, redundant checks, property indirection |

**Applied:** 2 high-confidence fixes (docstring correction, unused import removal)
**Flagged for Review:** 3 medium-confidence findings (duplicate clamping, silent exception, unused import of WindowEstimate in other tests)
**Noted:** 10 low/pre-existing observations (most target pre-existing code outside 30-6 scope)
**Reverted:** 0

**Overall:** simplify: applied 2 fixes

**Quality Checks:** All 102 tests passing, no regressions
**Handoff:** To Granny Weatherwax (Reviewer) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 1 pre-existing lint (ProgressionEvent unused) | dismissed — pre-existing, not from this PR |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned with findings, 8 disabled via settings)
**Total findings:** 0 confirmed, 1 dismissed (pre-existing lint)

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] Data flow traced: voice narration text → synthesis pipeline → `segment.duration_ms` summed via `getattr` + `isinstance` guard → `total_voice_duration_ms` → `on_playback_start(duration_ms=...)` → stored in `_voice_duration_ms` and metrics. Safe: no user input touches duration path. Evidence: `orchestrator.py:1143-1145` defensive extraction, `playback_scheduler.py:235-237` clamping.

2. [VERIFIED] Error handling: outer `try/except Exception` at `orchestrator.py:1158` catches synthesis failures and logs warning. `on_voice_interrupted` safely handles idle state via `_cancel_task_group` null check at `playback_scheduler.py:297`. Compliant with Python checklist #1 (existing pattern, not newly introduced).

3. [VERIFIED] Type annotations present on `on_voice_interrupted(self) -> None` at `playback_scheduler.py:322`. `_voice_duration_ms: int = 0` properly typed at `playback_scheduler.py:95`. Compliant with Python checklist #3.

4. [VERIFIED] Async correctness: `on_voice_interrupted` properly `await`s `_cancel_task_group()`. No blocking calls in async paths. `tasks_completed_before_voice_end` metric checked via `time.monotonic()` comparison — non-blocking. Compliant with Python checklist #9.

5. [LOW] Minor inconsistency: `on_playback_start` clamps `duration_ms` to `clamped_duration` at `playback_scheduler.py:235` but passes the unclamped `duration_ms` to `estimate_window()` at line 238. Functionally safe — `estimate_window` does its own `max(0, duration_ms)` clamping at line 166. Not blocking.

6. [LOW] `on_voice_interrupted` and `on_player_input` have identical method bodies (both call `_cancel_task_group`, set `_is_active=False`, clear `_deadline`). The docstring claims they're "separate telemetry events" but no metric distinguishes the source. Acceptable for now — AC4 only requires `voice_duration_ms` and `tasks_completed_before_voice_end`, not cancellation source tracking.

7. [VERIFIED] Wiring: orchestrator correctly captures first element of synthesis tuple as `segment` (line 1139), extracts `duration_ms` via `getattr` with fallback 0, type-checks with `isinstance`. Defensive pattern matches existing codebase style. [EDGE] Boundary: empty synthesis stream → `audio_segments` stays empty → early return at line 1149 — correct.

### Rule Compliance

| Rule | Items Checked | Result |
|------|--------------|--------|
| #1 Silent exception swallowing | `on_playback_start` try/except at :245 (pre-existing) | Pre-existing — not introduced by this PR |
| #3 Type annotations at boundaries | `on_voice_interrupted`, `_voice_duration_ms` | Compliant |
| #6 Test quality | 22 tests with meaningful assertions | Compliant — TEA self-checked for vacuous tests |
| #9 Async/await pitfalls | All new async methods properly awaited | Compliant |
| #10 Import hygiene | No new star imports, no circular deps | Compliant |

### Devil's Advocate

What if the synthesis stream yields segments where `duration_ms` is a string? The `isinstance(seg_duration, (int, float))` check at orchestrator.py:1144 handles this — it would be treated as 0, and `total_voice_duration_ms` would undercount. In the worst case, the scheduler receives 0 and falls back to the minimum 8-second window — degraded but not broken. What about a synthesis engine that reports wildly incorrect durations (e.g., 999999ms for a 2-second clip)? The `estimate_window` clamps to 35s max, and the deadline would be set from the unclamped value — meaning speculative tasks might think they have 16 minutes. However, `on_player_input` or `on_voice_interrupted` will cancel everything when the actual playback ends, so speculative tasks don't run forever. The pathological case is wasted compute, not a crash or data corruption. What if `_synthesis_stream.synthesize()` raises mid-iteration? The segments collected so far are lost (no partial playback), and the outer `except Exception` catches it. This is acceptable — partial voice playback with partial speculative scheduling would be worse than a clean failure. Could a race condition occur between `tasks_completed_before_voice_end` check and deadline expiry? The `time.monotonic() < self._deadline` check is in the same async task coroutine, and asyncio is single-threaded, so no race is possible. Overall: the implementation is sound, minimal, and handles edge cases through existing defensive patterns.

**Pattern observed:** Good defensive extraction pattern at `orchestrator.py:1143-1145` — `getattr` + `isinstance` + `int()` cast. Worth standardizing if reused.
**Data flow traced:** narration → synthesis → segment.duration_ms → sum → on_playback_start → metrics + window + deadline (safe, no user input)
**Error handling:** Pre-existing outer try/except catches synthesis failures; new methods handle idle state correctly
**Handoff:** To Captain Carrot (SM) for finish-story

## Delivery Findings

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Gap** (non-blocking): No CancellationManager class exists as a separate module — story context references it but cancellation is handled inline in PlaybackScheduler._cancel_task_group. Tests target on_voice_interrupted() as the new public API instead.
  Affects `sidequest/game/playback_scheduler.py` (may need AC3 clarification on whether CancellationManager is a separate class or just a method).
  *Found by TEA during test design.*

### Dev (implementation)
- **Improvement** (non-blocking): Orchestrator now eagerly collects all synthesis segments before streaming, changing from lazy to eager evaluation. This uses slightly more memory for long narrations but enables accurate duration computation.
  Affects `sidequest/orchestrator.py` (streaming behavior changed from lazy to eager).
  *Found by Dev during implementation.*

### Reviewer (code review)
- No upstream findings during code review.

## Design Deviations

None at setup.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **on_voice_interrupted instead of CancellationManager** → ✓ ACCEPTED by Reviewer: No CancellationManager exists anywhere in the codebase. The new method follows the established `on_player_input()` pattern on the same class. Sound design choice.
  - Spec source: session file, AC3
  - Spec text: "Voice interruption triggers cancellation signal through CancellationManager (from 30-4)"
  - Implementation: Tests target `on_voice_interrupted()` method on PlaybackScheduler rather than a separate CancellationManager class
  - Rationale: No CancellationManager class exists; cancellation is already handled by PlaybackScheduler._cancel_task_group. Adding a new method on the same class is simpler and consistent with existing on_player_input() pattern.
  - Severity: minor
  - Forward impact: none — the cancellation behavior is functionally equivalent

### Dev (implementation)
- **Eager segment collection instead of lazy streaming** → ✓ ACCEPTED by Reviewer: Required tradeoff to compute duration before playback. Memory impact negligible for typical narration lengths (< 1 min audio).
  - Spec source: session file, AC1
  - Spec text: "Narrator agent can pass voice duration (seconds) to PlaybackScheduler during voice playback start"
  - Implementation: Changed _process_voice_narration from lazy async generator to eager collection of all synthesis segments before streaming
  - Rationale: Must know total duration before calling on_playback_start, which must happen before streaming begins. Narrations are short enough that eager collection has negligible memory impact.
  - Severity: minor
  - Forward impact: none — voice narrations are typically < 1 minute of audio

### Reviewer (audit)
- No additional deviations found.

### Architect (reconcile)
- No additional deviations found. Both TEA and Dev entries are accurate: spec sources reference real session file ACs, spec text is correctly quoted, implementation descriptions match actual code, forward impact assessments are sound. No AC deferrals to reconcile.