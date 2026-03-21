---
story_id: "30-9"
jira_key: "NONE"
epic: "Epic 30"
workflow: "trivial"
---
# Story 30-9: Speculative pre-gen cache UI feedback

## Story Details
- **ID:** 30-9
- **Title:** Speculative pre-gen cache UI feedback
- **Points:** 1
- **Priority:** p3
- **Jira Key:** NONE (personal project)
- **Workflow:** trivial
- **Stack Parent:** 30-1 (PlaybackScheduler core)
- **Repos:** sidequest

## Workflow Tracking

**Workflow:** trivial
**Phase:** finish
**Phase Started:** 2026-03-21T12:48:25Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T12:43:53Z | 2026-03-21T12:44:48Z | 55s |
| implement | 2026-03-21T12:44:48Z | 2026-03-21T12:47:22Z | 2m 34s |
| review | 2026-03-21T12:47:22Z | 2026-03-21T12:48:25Z | 1m 3s |
| finish | 2026-03-21T12:48:25Z | - | - |

## Context

This story builds on the PlaybackScheduler system (story 30-1) and the speculative pre-generation system (stories 30-2 through 30-5). The task is to gather UI feedback about the speculative pre-gen cache — how visual feedback should communicate cache hit rate, pre-generation progress, and resource allocation status during voice playback.

**Epic Goal:** Speculative pre-gen during voice playback window (8-35s). Priority queue with cancellation, 3-action branching cache, drama-weighted resource allocation, streaming text sync, listening indicator.

**Related Stories:**
- 30-1: PlaybackScheduler core (done)
- 30-2: Speculative NPC turn pre-generation (done)
- 30-3: Speculative player action pre-generation (done)
- 30-4: Cancellation system (done)
- 30-5: Cache hit rate and utilization telemetry (done)
- 30-6: Voice timing integration (done)
- 30-7: Listening indicator and prompt dim-brighten (in_review)
- 30-8: Speculative image pre-render during playback (backlog)

## Sm Assessment

Story 30-9 set up for trivial workflow. Session file created, branch `feat/30-9-speculative-pregen-cache-ui` created from develop. No Jira (personal project). Ready for implement phase — routing to Dev.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/ui/audio_status.py` — Added `CacheSnapshot` dataclass with `hit_rate` property, `update_cache_state()` on `AudioStatus`, cache info in mixer rendering
- `sidequest/ui/app.py` — Wire `PlaybackScheduler.get_metrics()` into `CacheSnapshot` and update audio status after each command
- `tests/test_cache_ui_feedback.py` — 11 tests for CacheSnapshot and AudioStatus cache integration

**Tests:** 11/11 new tests passing, 29/29 existing tests passing (no regressions)
**Branch:** feat/30-9-speculative-pregen-cache-ui (pushed)

**Handoff:** To Reviewer

## Delivery Findings

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- No upstream findings during code review.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned clean, 8 disabled)
**Total findings:** 0 confirmed, 0 dismissed

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] Division by zero guarded in `hit_rate`: checks `total == 0` before dividing. Evidence: `audio_status.py:73-76`. [EDGE] Safe.

2. [VERIFIED] `update_cache_state` follows existing `update_state` pattern: store snapshot + refresh. Evidence: `audio_status.py:155-158`. [SIMPLE] [RULE] Consistent.

3. [VERIFIED] Cache display conditional on `total > 0` — no "0/0" clutter. Evidence: `audio_status.py:244-247`. [EDGE] Clean.

4. [VERIFIED] App wiring defensive: `hasattr` check + `metrics.get()` with defaults. Evidence: `app.py:453-468`. [SILENT] No swallowed errors. [SEC] No user input in metrics path.

5. [VERIFIED] All types annotated: `CacheSnapshot` fields, `hit_rate -> float`, `update_cache_state(CacheSnapshot | None) -> None`. [TYPE] [DOC] [TEST] Compliant.

6. [LOW] Import inside function body at `app.py:455` — follows codebase pattern, Python caches after first call. Non-blocking.

### Rule Compliance

| Rule | Items Checked | Result |
|------|--------------|--------|
| #3 Type annotations | CacheSnapshot fields, hit_rate, update_cache_state | Compliant |
| #6 Test quality | 11 tests with meaningful assertions | Compliant |
| #9 Async/await | No async in this change | N/A |
| #10 Import hygiene | Inline import follows existing pattern | Acceptable |

### Devil's Advocate

What if `get_metrics()` returns keys not in CacheSnapshot? The `.get(key, 0)` pattern handles unknown keys gracefully — extra keys are ignored, missing keys default to 0. What if cache_hits is negative? The dataclass doesn't validate — but PlaybackScheduler only increments, never decrements. What if `_render_mixer` is never called (no MixerSnapshot)? The cache info only appears in `_render_mixer` — if no mixer snapshot is set, cache info is invisible. This is correct: cache metrics are only meaningful when audio is active.

**Data flow traced:** PlaybackScheduler.get_metrics() → CacheSnapshot → AudioStatus._cache_snapshot → _render_mixer appends "Cache: X% (N/M)"
**Error handling:** Division by zero guarded; hasattr check; .get() defaults
**Handoff:** To Captain Carrot (SM) for finish-story

## Design Deviations

None at setup.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No deviations found.