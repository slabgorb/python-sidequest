---
story_id: "32-2"
jira_key: "none"
epic: "32"
workflow: "tdd"
---
# Story 32-2: Unify SpeculativeTask interface — add should_cancel to NpcSpeculativeTask and extract Protocol

## Story Details
- **ID:** 32-2
- **Title:** Unify SpeculativeTask interface — add should_cancel to NpcSpeculativeTask and extract Protocol
- **Jira Key:** none
- **Workflow:** tdd
- **Type:** refactor
- **Points:** 2
- **Epic:** 32 (Sprint 2611 Retro Follow-ups)
- **Stack Parent:** none

## Problem Statement

Currently `PlayerActionSpeculativeTask` has a `should_cancel(remaining_ms)` method but `NpcSpeculativeTask` does not. This prevents the `PlaybackScheduler` from uniformly calling `should_cancel()` on mixed task types without type guards or isinstance checks.

## Acceptance Criteria

1. Extract a `SpeculativeTaskProtocol` (typing.Protocol) defining the common interface:
   - `priority`
   - `name`
   - `estimated_cost_ms`
   - `coroutine_factory`
   - `should_cancel(remaining_ms)`

2. Add `should_cancel(remaining_ms)` to `NpcSpeculativeTask` matching `PlayerActionSpeculativeTask`'s implementation

3. `PlaybackScheduler.spawn_task()` type-hints its parameter as `SpeculativeTaskProtocol`

4. All existing tests still pass (no regressions)

5. New tests verify both task types satisfy the Protocol

## Workflow Tracking

**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-21T10:24:49Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T00:00:00Z | 2026-03-21T10:16:10Z | 10h 16m |
| red | 2026-03-21T10:16:10Z | 2026-03-21T10:19:12Z | 3m 2s |
| green | 2026-03-21T10:19:12Z | 2026-03-21T10:24:48Z | 5m 36s |
| spec-check | 2026-03-21T10:24:48Z | 2026-03-21T10:24:49Z | 1s |
| verify | 2026-03-21T10:24:49Z | 2026-03-21T10:24:49Z | 0s |
| review | 2026-03-21T10:24:49Z | - | - |

## Sm Assessment

2pt refactor to unify the SpeculativeTask interface. Extract Protocol, add should_cancel to NPC task, type-hint spawn_task. Straightforward — Peloton mode.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Protocol extraction + new method on NpcSpeculativeTask needs coverage

**Test Files:**
- `tests/test_speculative_task_protocol.py` — unified Protocol conformance tests

**Tests Written:** 35 tests covering 5 ACs
**Status:** RED (27 failing, 8 passing — ready for Dev)

### AC Coverage

| AC | Tests | Status |
|----|-------|--------|
| AC1: SpeculativeTaskProtocol exists | 8 tests (import, Protocol type, 5 members, return type) | failing |
| AC2: NpcSpeculativeTask.should_cancel | 8 tests (exists, signature, bool return, boundary cases, parity with Player) | failing |
| AC3: spawn_task type-hint | 1 test (annotation inspection) | failing |
| AC4: Existing tests pass | Verified: 53 passed, 3 xfailed, 2 xpassed | passing |
| AC5: Both types satisfy Protocol | 10 tests (isinstance, all members, edge cases, interchangeability) | failing |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #3 type-annotations at boundaries | `test_spawn_task_parameter_type_hint`, `test_protocol_should_cancel_returns_bool` | failing |
| #6 test quality | Self-checked: all 35 tests have meaningful assertions, no vacuous checks | n/a |
| #9 async pitfalls | No async in Protocol tests (should_cancel is sync) | n/a |

**Rules checked:** 3 of 13 applicable lang-review rules have test coverage (others not applicable to this refactor)
**Self-check:** 0 vacuous tests found

**Handoff:** To Ponder Stibbonth for implementation

## Delivery Findings

No upstream findings at setup phase.

### TEA (test design)
- No upstream findings during test design.

## Design Deviations

No design deviations at setup phase.

### TEA (test design)
- No deviations from spec.