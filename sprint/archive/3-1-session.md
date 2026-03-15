---
story_id: "3-1"
jira_key: null
epic: "3"
workflow: "tdd"
---
# Story 3-1: Renderer abstraction and async game loop

## Story Details
- **ID:** 3-1
- **Jira Key:** Not synced to Jira
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-15T18:48:33Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T18:32:10Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Improvement** (non-blocking): `RenderQueue._worker()` bare `except Exception: pass` at `queue.py:49` silently swallows all render and callback errors. When real renderers (SDXL/Flux) are added in stories 3-4/3-5, failed renders will vanish without trace. Add `logging.exception()` before the story is integrated. Affects `sidequest/renderer/queue.py` (add logger). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `RenderQueue.start()` at `queue.py:26` is not idempotent — calling it twice creates duplicate worker tasks. Add a guard (`if self._task: return`). Affects `sidequest/renderer/queue.py`. *Found by Reviewer during code review.*

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No undocumented deviations found. Implementation matches design doc exactly across all 6 files. ABC structure, model fields, queue design, and GameLoop wiring all conform to `.session/3-1-design.md`.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/renderer/__init__.py` — package exports
- `sidequest/renderer/base.py` — Renderer ABC with render/warm_up/shutdown/name/supports_tier
- `sidequest/renderer/models.py` — RenderTier enum, StageCue, RenderResult Pydantic models
- `sidequest/renderer/null.py` — NullRenderer no-op implementation
- `sidequest/renderer/queue.py` — RenderQueue async background worker
- `sidequest/game/loop.py` — GameLoop async game loop with orchestrator integration

**Tests:** 744/744 passing (GREEN, zero regressions)
**Branch:** feat/3-1-renderer-abstraction (pushed)

**Handoff:** To next phase (verify)

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes (manual) | clean | none — 70/70 tests pass, ruff clean | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 21 | confirmed 2, dismissed 17 (defensive coding suggestions beyond story scope), deferred 2 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 4 | confirmed 1, dismissed 2 (KeyboardInterrupt pass is standard; null worker check is intentional per design), deferred 1 |
| 4 | reviewer-test-analyzer | Yes | clean | none | N/A — 70 tests cover all ACs, serialization round-trips, error resilience, lifecycle. Adequate. |
| 5 | reviewer-comment-analyzer | Yes | clean | none | N/A — docstrings present on all public methods, module docstrings accurate, no stale comments. |
| 6 | reviewer-type-design | Yes | clean | none | N/A — Pydantic models enforce types at boundaries, ABC enforces interface, `object` typing for orchestrator is intentional per design doc. |
| 7 | reviewer-security | Yes | clean | none | N/A — no user input passes to shell/SQL/eval; Path values are display-only; no secrets in code. |
| 8 | reviewer-simplifier | Yes | clean | none | N/A — minimal code, no dead code, no over-engineering. 270 lines across 6 files is lean. |

All received: Yes
Total findings: 2 confirmed (non-blocking), 19 dismissed, 3 deferred

### Confirmed Findings Detail

1. **[SILENT] Bare exception swallowing** at `queue.py:49` — `except Exception: pass` silently drops render errors and callback failures. The design doc explicitly says "Log in future; don't crash the queue" — the intent is correct (resilience) but the implementation is incomplete (no logging). This is non-blocking because NullRenderer can't fail, and real renderers arrive in 3-4/3-5 where logging will be mandatory. **Severity: MEDIUM.**

2. **[EDGE] RenderQueue.start() not idempotent** at `queue.py:26` — calling `start()` twice silently creates duplicate worker tasks processing the same queue. No current caller does this, but it's a footgun for future integration. **Severity: MEDIUM.**

### Deferred Findings (future stories)

1. **[EDGE] Unbounded queue** — `asyncio.Queue()` has no maxsize. Design doc acknowledges this: "Future: drop low-priority cues when queue depth exceeds threshold." Appropriate for 3-1 scope.
2. **[SILENT] Callback error conflation** — `_worker()` catches both `render()` and `on_complete()` failures in the same handler. Should separate when real callbacks arrive.
3. **[EDGE] No timeout on orchestrator executor** — `handle_turn()` could hang if orchestrator blocks forever. Acceptable for 3-1; the sync orchestrator already has this property.

### Dismissed Findings Rationale (summary)

Edge-hunter reported 17 additional "missing guard" findings (None checks on constructor args, empty string validation on StageCue.subject, negative value checks on RenderResult dimensions, etc.). These are dismissed because:
- Constructor args are internal wiring, not user-facing boundaries — Pydantic validates at serialization boundaries
- The `orchestrator: object` typing with `# type: ignore[attr-defined]` is an intentional design choice per the design doc (avoiding circular import with pexpect-based Orchestrator)
- NullRenderer produces valid zero-dimension results by design (tested explicitly)
- Adding defensive checks to internal APIs would be over-engineering for this abstraction layer

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** Player input → `GameLoop.run()` → `Prompt.ask` via executor → `handle_turn()` → `orchestrator.handle_player_input` via executor → text response displayed via `console.print`. Render path: `StageCue` → `RenderQueue.submit()` → `_worker()` → `renderer.render()` → `_on_render_complete()` callback. Both paths are safe — sync orchestrator isolated in thread pool, async queue processes in background.

**Pattern observed:** Clean ABC + Null Object pattern at `base.py:10` / `null.py:11`. NullRenderer serves as both the text-only default and the test double — no mocks needed. This is the right pattern for swappable backends (3-4, 3-5).

**Error handling:** `RenderQueue._worker()` at `queue.py:49` catches exceptions to prevent queue crash — correct intent, tested at `test_render_queue.py:181`. The `except Exception: pass` is a known tech-debt item (MEDIUM, non-blocking, logged as delivery finding). `GameLoop.run()` properly cleans up via `finally` block at `loop.py:70`.

**Design adherence:** Implementation matches `.session/3-1-design.md` exactly — all 6 files, all model fields, all method signatures. No undocumented deviations.

**Tests:** 70 tests across 4 files covering all acceptance criteria. Serialization round-trips, error resilience, lifecycle, FIFO ordering all verified. Test quality is good — no vacuous assertions, good use of async fixtures.

**Wiring:** `__init__.py` exports all public symbols. `GameLoop` correctly wires `RenderQueue` with `_on_render_complete` callback. `run_in_executor` correctly isolates sync pexpect calls.

**Specialist coverage:**
- [EDGE] Confirmed 2 findings (start idempotency, unbounded queue deferred). 17 dismissed as over-engineering for internal APIs.
- [SILENT] Confirmed 1 finding (bare except). 2 dismissed (KeyboardInterrupt pass standard, null worker check intentional).
- [TEST] No concerns — 70 tests cover all ACs, serialization round-trips, error resilience, lifecycle, FIFO ordering. No vacuous assertions.
- [DOC] No concerns — docstrings on all public methods, module docstrings accurate, no stale comments.
- [TYPE] No concerns — Pydantic enforces types at boundaries, ABC enforces interface, `object` typing for orchestrator is intentional per design doc.
- [SEC] No concerns — no user input passes to shell/SQL/eval, Path values display-only, no secrets in code.
- [SIMPLE] No concerns — 270 lines across 6 files is lean, no dead code, no over-engineering.

| Severity | Count | Blocking? |
|----------|-------|-----------|
| Critical | 0 | — |
| High | 0 | — |
| Medium | 2 | No |
| Low | 0 | — |

**No blocking issues. APPROVED.**

**Handoff:** To SM for finish-story