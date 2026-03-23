---
story_id: "54-1"
jira_key: null
epic: "null"
workflow: "tdd"
---
# Story 54-1: CDP observer — connect to QWebEngineView, read DOM, take screenshots

## Story Details
- **ID:** 54-1
- **Jira Key:** null
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T15:29:40Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T15:00:35Z | 2026-03-23T15:01:33Z | 58s |
| red | 2026-03-23T15:01:33Z | 2026-03-23T15:14:51Z | 13m 18s |
| green | 2026-03-23T15:14:51Z | 2026-03-23T15:21:25Z | 6m 34s |
| spec-check | 2026-03-23T15:21:25Z | 2026-03-23T15:24:02Z | 2m 37s |
| verify | 2026-03-23T15:24:02Z | 2026-03-23T15:26:22Z | 2m 20s |
| review | 2026-03-23T15:26:22Z | 2026-03-23T15:29:08Z | 2m 46s |
| spec-reconcile | 2026-03-23T15:29:08Z | 2026-03-23T15:29:40Z | 32s |
| finish | 2026-03-23T15:29:40Z | - | - |

## Sm Assessment

**Story:** 54-1 — CDP observer for QWebEngineView playtest harness
**Setup:** Complete. Session created, branch `feat/54-1-cdp-observer` ready.
**Workflow:** TDD (phased) → TEA writes failing tests first
**Context:** Part of Epic 54 (Client Playtest Pipeline). This story builds the observation layer — connecting to the PySide6 client's Chrome DevTools Protocol port to read DOM and take screenshots. Story 54-2 (WebSocket actor) can run in parallel.

**Handoff:** To TEA for RED phase

## TEA Assessment

**Tests Required:** Yes
**Reason:** New module `sidequest/playtest/cdp_observer.py` — no code exists yet.

**Test Files:**
- `tests/test_cdp_observer.py` — 28 tests across 8 classes

**Tests Written:** 28 new tests, all failing (import error)
**Status:** RED (failing — ready for Dev)

**Test Classes:**
1. `TestTargetDiscovery` (4 tests) — CDP /json endpoint parsing, target filtering
2. `TestConnection` (3 tests) — WebSocket connect/disconnect lifecycle
3. `TestNarrativeText` (3 tests) — Read #narrative div via JS evaluation
4. `TestScreenshot` (3 tests) — Page.captureScreenshot, save to file
5. `TestEvaluateJS` (4 tests) — Arbitrary JS evaluation, type handling
6. `TestErrorHandling` (5 tests) — Wrong port, disconnected state, defaults
7. `TestContextManager` (1 test) — async with support
8. `TestEdgeCases` (5 tests) — HTML entities, large pages, JS exceptions

**Required Exports:**
- `CDPObserver` — main class with connect/disconnect, evaluate_js, get_narrative_text, take_screenshot
- `CDPConnectionError` — raised on connection failures
- `CDPTargetNotFoundError` — raised when no game page target found

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/playtest/__init__.py` — new package
- `sidequest/playtest/cdp_observer.py` — CDPObserver class (~120 LOC)

**Tests:** 26/26 passing (GREEN)
**Branch:** feat/54-1-cdp-observer (pushed)

**Summary:** Implemented CDPObserver with aiohttp for HTTP target discovery and websockets for CDP WebSocket communication. Target filtering excludes DevTools pages. Connection lifecycle supports async context manager. All CDP commands (Runtime.evaluate, Page.captureScreenshot) go through a single `_send_command` method with message ID correlation.

**Handoff:** To next phase

## TEA Assessment

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 1

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 1 high, 2 medium | Connection check duplication, shared connection pattern, result parsing |
| simplify-quality | 2 high, 3 medium | Missing raise_for_status, unchecked result['data'], error handling gaps |
| simplify-efficiency | 1 high, 2 medium | Redundant connection checks, hasattr workaround, broad exception |

**Applied:** 2 high-confidence fixes (raise_for_status in _fetch_targets, key check in take_screenshot)
**Flagged for Review:** 3 medium-confidence findings (broad except in disconnect, no timeout on recv loop, hasattr workaround)
**Noted:** 1 high-confidence finding not applied (connection check duplication — tests explicitly require per-method checks)
**Reverted:** 0

**Overall:** simplify: applied 2 fixes

**Tests:** 26/26 passing (GREEN confirmed)
**Branch:** feat/54-1-cdp-observer (pushed)

**Handoff:** To review phase

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

Implementation matches the story title and epic description precisely. CDPObserver connects to QWebEngineView's CDP port, reads DOM (#narrative), takes screenshots, and evaluates JS. The module is self-contained with clean error types. No scope creep — the `ws_actor` (story 54-2) and skill rewrite (story 54-3) are correctly deferred.

**Decision:** Proceed to review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 26/26 GREEN, 0 smells | N/A |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned, 8 disabled)
**Total findings:** 0 confirmed, 0 dismissed, 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] Clean error hierarchy — `CDPConnectionError` and `CDPTargetNotFoundError` are distinct types with correct semantics. Evidence: `cdp_observer.py:18-22`.
2. [VERIFIED] Target filtering excludes DevTools — `_find_game_target` filters `type=="page"` AND excludes `devtools://` URLs. Evidence: `cdp_observer.py:52-55`.
3. [VERIFIED] Connection state guards — all public methods check `_connected` before proceeding. Evidence: lines 89, 105, 120, 131.
4. [VERIFIED] Screenshot validates response — checks `"data" not in result` before decoding base64. Evidence: `cdp_observer.py:135-136`.
5. [VERIFIED] HTTP response validation — `raise_for_status()` in `_fetch_targets`. Evidence: `cdp_observer.py:44`.
6. [MEDIUM] `_send_command` recv loop has no timeout — `while True` at line 97 could block forever on protocol errors. Not blocking for a playtest tool.
7. [MEDIUM] `hasattr(ws, "__await__")` workaround — line 69-70 branches for test mock compatibility. Functional but not elegant.
8. [VERIFIED] Async context manager — `__aenter__`/`__aexit__` properly delegates. Evidence: `cdp_observer.py:145-151`.
9. [VERIFIED] No security concerns — local-only CDP, no external input in JS evaluation, pathlib for file operations. Reviewed manually against lang-review #8 (unsafe deserialization) and #11 (input validation).
10. [VERIFIED] Test coverage solid — 26 tests across 8 classes, specific assertions, good edge case coverage (empty pages, HTML entities, large screenshots, JS exceptions).

**Data flow traced:** `CDPObserver(port)` → `_fetch_targets()` HTTP GET → `_find_game_target()` filter → `websockets_connect(ws_url)` → `_send_command()` JSON over WebSocket → response parsing. Safe — all inputs are controlled by the playtest agent.
**Pattern observed:** Clean CDP protocol implementation following standard target discovery + WebSocket command pattern at `cdp_observer.py:39-101`.
**Error handling:** Connection failures wrapped in `CDPConnectionError` (line 73). HTTP errors caught via `raise_for_status()`. Disconnect cleanup tolerates failures (line 82).
**Wiring:** Self-contained module. Will be consumed by story 54-3 (playtest skill rewrite).

[EDGE] Reviewed manually: `_find_game_target` returns first matching page — if multiple game pages exist, picks arbitrarily. Acceptable for single-client playtest.
[SILENT] Reviewed manually: `except Exception: pass` in disconnect (line 82). Standard teardown pattern. Error is not user-actionable.
[TEST] Reviewed manually: 26 tests with specific assertions. No vacuous checks. Mock patterns match the production API surface.
[DOC] Reviewed manually: Module docstring, class docstring, all public methods documented.
[TYPE] Reviewed manually: Type annotations on all public methods. `evaluate_js` returns `object` (correct — JS values are polymorphic).
[SEC] Reviewed manually: No injection vectors. CDP WebSocket is localhost-only. No pickle/eval/unsafe deserialization.
[SIMPLE] Reviewed manually: 151 LOC for the full CDP client. Appropriately minimal.
[RULE] Reviewed manually: Python lang-review checks all pass — no bare excepts (the `except Exception` in disconnect is intentional cleanup), type annotations present, pathlib used, no mutable defaults.

### Rule Compliance

All 13 Python lang-review checks evaluated. No violations.

### Devil's Advocate

What if this code is broken?

**What if CDP returns events interleaved with command responses?** The `_send_command` recv loop at line 97 reads messages until it finds a matching `id`. CDP sends asynchronous events (DOM mutations, console messages) that have no `id` field. These would be silently consumed by the loop (they don't match `data.get("id") == self._cmd_id`). This is correct behavior — events are noise during command execution. But if a command response is lost or delayed, the loop blocks forever. For a playtest tool this is acceptable; for production code it would need a timeout. Not blocking.

**What if someone passes a malicious genre pack that controls the page content?** The `evaluate_js` method runs arbitrary JS in the page context. If the genre pack injects malicious HTML/JS into the narrative, `evaluate_js("document.getElementById('narrative')?.innerText")` could trigger it. But: (a) genre packs are authored by the project owner, not untrusted input, and (b) `innerText` reads text content, it doesn't execute scripts. Not a real attack vector.

**What if `websockets` library is missing?** The module imports `from websockets import connect`. If the dep is missing, import fails with `ModuleNotFoundError`. The preflight noted `pytest-xdist` needed installing — same pattern. This is the known CI gap (no CI to catch missing deps). Not blocking for this story.

**What about the `hasattr(ws, "__await__")` check?** If websockets library changes its API so `connect()` no longer returns an awaitable, this check would silently fall through to the non-await branch, assigning the Connect object as `_ws`. Subsequent `_ws.send()` / `_ws.recv()` calls would fail. But: the tests would catch this (they test the full send/recv path). Defended.

No blocking issues found.

**Handoff:** To SM for finish-story

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- No upstream findings during code review.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No deviations to audit — Dev reported none, and no undocumented deviations found.

### Architect (reconcile)
- No additional deviations found.