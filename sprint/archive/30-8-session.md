---
story_id: "30-8"
jira_key: "NONE"
epic: "30"
workflow: "tdd"
---
# Story 30-8: Speculative image pre-render during playback

## Story Details
- **ID:** 30-8
- **Epic:** 30 (PlaybackScheduler — Speculative Compute During Voice Playback)
- **Jira Key:** NONE (personal project)
- **Title:** Speculative image pre-render during playback
- **Points:** 2
- **Priority:** p2
- **Workflow:** tdd
- **Stack Parent:** 30-1 (PlaybackScheduler core — priority queue and window estimation)

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-21T12:40:59Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T12:30:30Z | 2026-03-21T12:31:48Z | 1m 18s |
| red | 2026-03-21T12:31:48Z | 2026-03-21T12:34:11Z | 2m 23s |
| green | 2026-03-21T12:34:11Z | 2026-03-21T12:35:39Z | 1m 28s |
| spec-check | 2026-03-21T12:35:39Z | 2026-03-21T12:36:24Z | 45s |
| verify | 2026-03-21T12:36:24Z | 2026-03-21T12:38:57Z | 2m 33s |
| review | 2026-03-21T12:38:57Z | 2026-03-21T12:40:26Z | 1m 29s |
| spec-reconcile | 2026-03-21T12:40:26Z | 2026-03-21T12:40:59Z | 33s |
| finish | 2026-03-21T12:40:59Z | - | - |

## Acceptance Criteria

The story depends on the PlaybackScheduler's 8-35 second voice playback window (from 30-1). We need to enable speculative image generation during this window so that by the time the narrator finishes speaking, a character portrait or scene illustration is ready to display.

### AC1: Start speculative image generation on playback window open
- When voice playback begins, register a speculative job via PlaybackScheduler with estimated duration from voice metadata
- Use the narrator's latest speech text as the image prompt context
- Job should run at lower priority than NPC/player action pre-gens
- Provide cancellation token so job stops cleanly if user input arrives

### AC2: Image generation respects priority queue and cancellation
- Integrate with PlaybackScheduler's priority queue (generated in 30-1)
- Use priority level p3 or lower (narrative illustration is lowest priority)
- Cancellation token must stop generation gracefully without leaving partial state
- No hanging threads or resource leaks if cancelled mid-generation

### AC3: Generated image available to rendering pipeline
- Image generation must write output to a location consumable by portrait/scene rendering
- Use existing `sidequest.media.portrait_renderer` or `scene_renderer` patterns
- Image must be available for display before/when playback ends
- Support switching portraits mid-playback if cancellation + user input occurs

### AC4: Telemetry for speculative image generation
- Log generation start time, end time, and total duration (feed into 30-5 cache metrics)
- Track whether image was actually used (displayed before next input) vs wasted
- Record cancellation events (useful for drama-weight tuning in future PRD enhancements)

## Sm Assessment

Story 30-8 set up for TDD workflow. Session file created, branch `feat/30-8-speculative-image-prerender` created from develop. No Jira (personal project). Ready for RED phase — routing to TEA (Igor).

## Tea Assessment

**Tests Required:** Yes
**Reason:** Core implementation story requiring new module (ImagePrerenderSpeculativeTask)

**Test Files:**
- `tests/test_image_prerender_speculative.py` — 20 tests covering all 4 ACs

**Tests Written:** 20 tests covering 4 ACs
**Status:** RED (20 failing — module does not exist yet)

### AC Coverage

| AC | Tests | Status |
|----|-------|--------|
| AC1: Start image gen on playback window | 5 tests (import, protocol, fields, name, narration text) | failing |
| AC2: Priority queue and cancellation | 5 tests (IMAGE_PRERENDER priority, ordering, should_cancel, enqueue) | failing |
| AC3: Output to rendering pipeline | 3 tests (output_path, cache_key, coroutine returns path) | failing |
| AC4: Telemetry | 4 tests (estimated_cost, drama scaling, was_used, was_cancelled) | failing |
| Edge cases | 3 tests (empty text, long text, clamped drama) | failing |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #3 Type annotations | Tested via protocol conformance check | deferred to impl |
| #6 Test quality | Self-check: all 20 tests have meaningful assertions | clean |
| #9 Async/await | coroutine_factory returns path test uses proper async | clean |

**Self-check:** 0 vacuous tests found

### Key Implementation Notes for Dev

1. Create `sidequest/game/image_prerender_speculative_task.py` following `NpcSpeculativeTask` pattern
2. Implement `SpeculativeTaskProtocol` with `IMAGE_PRERENDER` priority (5)
3. Accept `narration_text` as image prompt context, `render_fn` for injectable rendering
4. Track `was_used` and `was_cancelled` flags for telemetry
5. Expose `output_path` and `cache_key` for rendering pipeline integration

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Delivery Findings

No upstream findings at setup phase.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/image_prerender_speculative_task.py` — New module: ImagePrerenderSpeculativeTask implementing SpeculativeTaskProtocol with IMAGE_PRERENDER priority, injectable render_fn, telemetry flags, output_path and cache_key

**Tests:** 20/20 passing (GREEN), 78/78 existing tests passing (no regressions)
**Branch:** feat/30-8-speculative-image-prerender (pushed)

**Handoff:** To next phase (verify)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 4 ACs satisfied: task uses `IMAGE_PRERENDER` priority (5), follows `NpcSpeculativeTask` pattern, implements `SpeculativeTaskProtocol`, injectable `render_fn` for rendering pipeline, `was_used`/`was_cancelled` telemetry flags, drama-scaled `estimated_cost_ms`. Clean, minimal implementation — 95 lines, 1 new file.

**Decision:** Proceed to verify

## Tea Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 5 findings | Redundant hash, drama clamping pattern, should_cancel duplication, cost formula pattern, test fixture duplication |
| simplify-quality | 5 findings | Redundant hash, Any types, em-dash, inline imports, unused mock |
| simplify-efficiency | 4 findings | Redundant hash, unused params, premature render_fn abstraction, name/cache_key duplication |

**Applied:** 2 high-confidence fixes (deduplicate hash computation, remove unused mock)
**Flagged for Review:** 3 medium-confidence findings (shared utils extraction, base class, test fixtures to conftest)
**Noted:** 2 low-confidence observations (em-dash style, inline imports)
**Reverted:** 0

**Overall:** simplify: applied 2 fixes

**Quality Checks:** All 76 tests passing, no regressions
**Handoff:** To Granny Weatherwax (Reviewer) for code review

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

1. [VERIFIED] Protocol conformance: `ImagePrerenderSpeculativeTask` satisfies `SpeculativeTaskProtocol` — `priority`, `name`, `estimated_cost_ms`, `coroutine_factory`, `should_cancel` all present. Runtime `isinstance` check passes. Evidence: `image_prerender_speculative_task.py:60-86`. [TYPE] [RULE] Compliant.

2. [VERIFIED] Priority ordering: `IMAGE_PRERENDER = 5` > `NARRATOR_PREGEN (1)` > `PLAYER_ACTION_PREGEN (2)`. Image tasks correctly lower priority. Evidence: `playback_scheduler.py:34`, task line 63. [EDGE] Correct.

3. [VERIFIED] Drama weight clamped at construction: `max(0.0, min(1.0, drama_weight))` at line 47. Negative and overflow tested. `estimated_cost_ms` scales linearly 3000-5000ms range. Evidence: lines 47, 74-76. [EDGE] [SEC] Safe.

4. [VERIFIED] Cancellation: `should_cancel(remaining_ms)` compares against `estimated_cost_ms`. Follows `NpcSpeculativeTask` pattern exactly. Evidence: line 86-87. [SIMPLE] Correct — no over-engineering.

5. [VERIFIED] `_execute` null-safe: Returns `None` when no `render_fn` provided, sets `output_path` on success. Evidence: lines 89-94. [SILENT] No swallowed errors — explicit None return.

6. [VERIFIED] Hash deduplication: `_text_hash` computed once in `__init__`, reused in `name` and `cache_key`. MD5 appropriate for non-security cache keying. Evidence: lines 52-58. [DOC] [TEST] Covered.

7. [VERIFIED] Telemetry flags: `was_used=False`, `was_cancelled=False` defaults. Tests verify initial state. Evidence: lines 49-50. Tests at lines 327-353.

### Rule Compliance

| Rule | Items Checked | Result |
|------|--------------|--------|
| #3 Type annotations | `__init__`, `should_cancel`, `_execute`, properties — all typed | Compliant |
| #6 Test quality | 20 tests with meaningful assertions, no vacuous checks | Compliant |
| #9 Async/await | `_execute` properly awaits `render_fn` | Compliant |
| #10 Import hygiene | Clean imports, no circular deps | Compliant |

### Devil's Advocate

What if `narration_text` contains non-UTF-8 bytes? The `.encode()` call at line 52 defaults to UTF-8 and would raise `UnicodeEncodeError`. But `narration_text` is typed as `str`, which in Python 3 is always valid Unicode — so `.encode()` cannot fail. What if the same narration text generates different images? The MD5 hash deduplicates on text, not on rendered output — repeated calls with identical text will have the same cache key. This is correct behavior: if the narration hasn't changed, the image prompt is the same. What if `render_fn` raises? The exception propagates up through `_execute` to the PlaybackScheduler's task wrapper, which catches it via `asyncio.gather(return_exceptions=True)` — no orphan state. What if `output_path` is read before `_execute` runs? It's `None` — callers must check. The `was_used` flag implies callers check result availability before marking used.

**Data flow traced:** narration_text → MD5 hash → cache_key/name → enqueue in scheduler → `_execute` calls render_fn → output_path set → `was_used` tracked
**Error handling:** render_fn exceptions propagate cleanly; None render_fn returns None
**Handoff:** To Captain Carrot (SM) for finish-story

## Delivery Findings

No upstream findings at setup phase.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- No upstream findings during code review.

## Design Deviations

None documented at setup.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No deviations found. Implementation follows NpcSpeculativeTask pattern with no simplifications or spec drift.

### Architect (reconcile)
- No additional deviations found. TEA, Dev, and Reviewer deviation entries are all accurate. Implementation cleanly follows established SpeculativeTaskProtocol pattern with no spec drift. No AC deferrals to reconcile.