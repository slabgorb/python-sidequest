---
story_id: "23-7"
jira_key: null
epic: "23"
workflow: "tdd"
---
# Story 23-7: Wire merchant context to NPC agent for shopping interactions

## Story Details
- **ID:** 23-7
- **Jira Key:** (none - personal project)
- **Epic:** 23 (Integration Wiring Catch-Up)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** green
**Phase Started:** 2026-03-21T09:50:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T05:37:01Z | 2026-03-21T09:40:07Z | 4h 3m |
| red | 2026-03-21T09:40:07Z | 2026-03-21T09:50:00Z | 10m |
| green | 2026-03-21T09:50:00Z | 2026-03-21T09:55:00Z | 5m |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No deviations logged

## Sm Assessment

**Story:** 23-7 — Wire merchant context to NPC agent for shopping interactions
**Workflow:** tdd (phased)
**Routing:** TEA (Mr. Praline) for RED phase

Story setup complete. Session file created, feature branch `feat/23-7-wire-merchant-context-npc` active. Part of Epic 23 wiring sweep — running stories in priority order via peloton.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Wiring story — must verify orchestrator injects merchant context into NPC agent

**Test Files:**
- `tests/test_merchant_context_wiring.py` - 14 tests covering merchant context injection into orchestrator

**Tests Written:** 14 tests covering 5 ACs
- AC1: Merchant detection (role="merchant") — 2 tests
- AC2: format_merchant_context output in built context — 4 tests
- AC3: Non-merchant NPCs excluded — 2 tests
- AC4: Wares/prices/gold content — 3 tests
- AC5: Disposition visible in context — 2 tests
- Import verification: orchestrator calls format_merchant_context — 1 test

**Status:** RED (7 failing, 7 passing — failures all due to missing wiring)

**Failing tests expect Dev to:**
1. Import `format_merchant_context` from `sidequest.game.shopping` in `orchestrator.py`
2. In `_build_agent_context("npc", ...)`, after finding an NPC with `role="merchant"`, append `format_merchant_context(npc_obj)` to the context block
3. Non-merchant NPCs must not trigger merchant context injection

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/orchestrator.py` - Added `format_merchant_context` import + merchant role check in `_build_agent_context`

**Tests:** 14/14 passing (GREEN)
**Branch:** feat/23-7-wire-merchant-context-npc (pushed)
**PR:** https://github.com/slabgorb/sidequest/pull/234

**Handoff:** To review phase

## Architect Assessment

**Decision:** Implementation APPROVED — passes spec-check
**Phase:** spec-check (validating Dev's GREEN implementation)

**AC Validation:**
| AC | Description | Status | Evidence |
|----|-------------|--------|----------|
| AC1 | Merchant detection (role="merchant") | PASS | `npc_obj.role == "merchant"` guard at orchestrator.py:847 |
| AC2 | format_merchant_context in built context | PASS | Appended via string concat at orchestrator.py:848; test_format_merchant_context_output_in_built_context verifies exact substring |
| AC3 | Non-merchant NPCs excluded | PASS | Guard only fires for role="merchant"; guard NPC tests confirm no leakage |
| AC4 | Wares/prices/gold content | PASS | format_merchant_context produces structured output; 3 tests verify items, prices, gold |
| AC5 | Disposition visible in context | PASS | Disposition appears via format_npc_context (base) + format_merchant_context; friendly/hostile tests pass |

**Implementation Quality:**
- Minimal change: 1 import + 2 lines of wiring logic — exactly right for a wiring story
- No new abstractions, no over-engineering
- Appends merchant context after standard NPC context, preserving existing behavior for non-merchants
- `format_merchant_context` already existed in `sidequest.game.shopping` — pure reuse, zero new code

**Alternatives Considered:**
- Injecting merchant context inside `format_npc_context` itself: rejected — violates SRP, shopping concern doesn't belong in generic NPC formatting
- Adding a merchant-specific agent: rejected — overkill, NPC agent with enriched context is sufficient

**Mismatch Analysis:** No mismatches found. Implementation matches all ACs exactly.

**Tests:** 14/14 passing, covering all 5 ACs plus import verification

**Handoff:** To Reviewer for code review