---
story_id: "17-10"
jira_key: "none"
epic: "17"
workflow: "tdd"
---
# Story 17-10: Ad-hoc item promotion

## Story Details
- **ID:** 17-10
- **Title:** Ad-hoc item promotion
- **Points:** 3
- **Epic:** 17 (Inventory System) — FINAL story in epic, completing it finishes the epic
- **Jira Key:** none (personal project)
- **Workflow:** tdd (phased)
- **Repos:** sidequest (.)
- **Branch:** feat/17-10-ad-hoc-item-promotion
- **Stack Parent:** none

## Context & Integration Points

**User Context:**
We added some inventory stuff in the character advancement, so make sure you hook that in.

**Integration Notes:**
This is the final story in Epic 17 (Inventory System). The story needs to connect with inventory work already implemented in character advancement:
- Character advancement has inventory integration in place (evolve_items, item_evolve patches)
- This story completes the epic once finished
- Ad-hoc item promotion should leverage the established inventory infrastructure

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-20T09:52:05Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20 | 2026-03-20T09:28:42Z | 9h 28m |
| red | 2026-03-20T09:28:42Z | 2026-03-20T09:36:12Z | 7m 30s |
| green | 2026-03-20T09:36:12Z | 2026-03-20T09:44:39Z | 8m 27s |
| spec-check | 2026-03-20T09:44:39Z | 2026-03-20T09:45:41Z | 1m 2s |
| verify | 2026-03-20T09:45:41Z | 2026-03-20T09:47:40Z | 1m 59s |
| review | 2026-03-20T09:47:40Z | 2026-03-20T09:51:21Z | 3m 41s |
| spec-reconcile | 2026-03-20T09:51:21Z | 2026-03-20T09:52:05Z | 44s |
| finish | 2026-03-20T09:52:05Z | - | - |

## Sm Assessment

**Story:** 17-10 — Ad-hoc item promotion (3pts, TDD)
**Epic:** 17 (Inventory System) — this is the final story; completing it closes the epic.

**Integration point:** Character advancement already has inventory integration. TEA and Dev should discover and leverage that existing infrastructure rather than building from scratch.

**Routing:** TDD workflow → RED phase → Igor (TEA) writes failing tests first.

**Checklist:**
- [x] Session file created
- [x] Branch created: `feat/17-10-ad-hoc-item-promotion`
- [x] Workflow: tdd (phased)
- [x] Jira: skipped (personal project)
- [x] User context captured (character advancement inventory hooks)

## TEA Assessment

**Tests Required:** Yes
**Reason:** 3-point TDD story with implementation gap in catalog-aware patch promotion

**Test Files:**
- `tests/test_adhoc_item_promotion.py` — 29 total tests (21 from prior attempt + 8 new)

**Tests Written:** 8 new tests covering 3 new ACs (advancement integration)
**Status:** RED (1 failing — ready for Dev)

### New Test Classes

| Class | Tests | Status | Purpose |
|-------|-------|--------|---------|
| TestPromotionEvolutionIntegration | 4 | GREEN | Promotion → evolution pipeline |
| TestPromotionProgressionEvents | 2 | GREEN | Promotion event tracking |
| TestCatalogPromotionViaPatch | 2 | 1 RED, 1 GREEN | Catalog-aware promotion through patches |

### Key Finding: Evolution Integration Already Works

The promoted items naturally land in `character.inventory.items` where `evolve_items()` picks them up.

### Implementation Gap: Catalog Through Patches

- `GameState.apply_patch()` doesn't accept `inventory_config` parameter
- The underlying `promote_item()` already supports `catalog=` kwarg
- Just needs wiring: add optional param to `apply_patch`, pass through when `"catalog": True` in promo data

**Self-check:** 0 vacuous tests found. All assertions check meaningful values.

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/state.py` — Added optional `inventory_config` param to `apply_patch()`, wired catalog flag through to `promote_item()`
- `tests/test_silent_error_handling.py` — Fixed mock fixture missing `_progression_events` and `state` attributes

**Tests:** 29/29 passing (GREEN) + 5859/5859 full suite (no regressions)
**Branch:** feat/17-10-ad-hoc-item-promotion (pushed)

**Implementation details:**
1. `apply_patch()` signature: added `inventory_config: object | None = None`
2. Promotion loop: pop `catalog` flag from promo kwargs, pass `catalog=inventory_config` when flagged
3. Backward compatible — existing callers unaffected (optional param, default None)

**Self-review checklist:**
- [x] Code follows project patterns (matches existing apply_patch style)
- [x] All acceptance criteria met (29/29 tests green)
- [x] No debug code
- [x] Full regression suite passes (5859 tests)

**Handoff:** To verify phase (TEA) then review

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

The implementation is minimal and precise — 6 lines of production code wiring an existing capability (`promote_item(catalog=...)`) through the state patch system. The prior attempt's implementation (AC1-AC7) was already complete; this cycle adds the character advancement integration (AC8-AC10) the user requested.

All three deviation entries from TEA and Dev are accurate, properly formatted, and correctly classified as minor with no forward impact. The `object` type hint choice is pragmatic given `apply_patch`'s existing lazy-import patterns.

**Decision:** Proceed to verify

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 3 (sidequest/game/state.py, tests/test_adhoc_item_promotion.py, tests/test_silent_error_handling.py)

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | clean | No duplication or extraction opportunities |
| simplify-quality | clean | No naming, dead code, or readability issues |
| simplify-efficiency | clean | No unnecessary complexity |

**Applied:** 0 high-confidence fixes
**Flagged for Review:** 0 medium-confidence findings
**Noted:** 0 low-confidence observations
**Reverted:** 0

**Overall:** simplify: clean

**Quality Checks:** All passing (29/29 tests, lint clean)
**Handoff:** To Granny Weatherwax (Reviewer) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 1 | confirmed 1 (LOW — silent catalog degradation) |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 1 | confirmed 1 (LOW — catalog=True with no config is silent no-op) |
| 4 | reviewer-test-analyzer | Yes | clean | none | N/A |
| 5 | reviewer-comment-analyzer | Yes | findings | 1 | confirmed 1 (LOW — docstring not updated) |
| 6 | reviewer-type-design | Yes | findings | 1 | confirmed 1 (LOW — object vs InventoryConfig) |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | clean | none | N/A |
| 9 | reviewer-rule-checker | Yes | clean | none | N/A |

**All received:** Yes (9 returned, 4 with findings — all LOW severity)
**Total findings:** 4 confirmed (all LOW), 0 dismissed, 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] Backward compatibility — `apply_patch()` signature adds optional param with `None` default. All 463+ existing callers unaffected. Evidence: `state.py:175` — `inventory_config: object | None = None`.

2. [VERIFIED] Catalog flag properly stripped — `promo_kwargs.pop("catalog", False)` at `state.py:346` removes the flag before `**promo_kwargs` spread, preventing `catalog` from becoming an Item field. Evidence: `pop()` returns and removes.

3. [VERIFIED] `promote_item()` handles `catalog=None` safely — `promotion.py:46` checks `if catalog is not None` before resolution. If `catalog=True` but `inventory_config=None`, falls through to kwargs path. No crash, no exception.

4. [LOW] [EDGE] [SILENT] Silent catalog degradation at `state.py:348` — when `catalog=True` but `inventory_config=None`, the caller intended catalog resolution but gets a minimal Item instead. Not a bug (kwargs fallback is by design), but a potential surprise for agents. No test covers this exact path.

5. [LOW] [DOC] Docstring not updated at `state.py:176` — "Apply a partial update from the world_state agent" doesn't mention the new `inventory_config` parameter. Minor — the param name is self-documenting and callers are internal.

6. [LOW] [TYPE] Loose type annotation at `state.py:175` — `object | None` instead of `InventoryConfig | None`. Follows existing lazy-import pattern (line 342 imports `promote_item` inside the loop). Dev deviation already logged with rationale. Accepted.

7. [VERIFIED] Test coverage — 29/29 tests pass. New tests cover: evolution integration (4 tests), progression events (2 tests), catalog through patches (2 tests). Full suite 5859 tests green. Evidence: TEA assessment + Dev assessment.

8. [VERIFIED] No silent exception swallowing — `promote_item` returns `None` for not-found items (explicit design), no bare `except` blocks added. Complies with Python lang-review rule #1.

9. [VERIFIED] No mutable default arguments — `inventory_config: object | None = None` uses immutable default. Complies with rule #2.

10. [VERIFIED] No security concerns — patch data comes from AI agents (world_state), not user input directly. `**promo_kwargs` spread is onto Pydantic's `Item(**kwargs)` which validates fields. No injection vector.

### Rule Compliance

| Rule | Status | Evidence |
|------|--------|----------|
| #1 Silent exceptions | Pass | No new exception handling added |
| #2 Mutable defaults | Pass | `None` default is immutable |
| #3 Type annotations | Pass (with deviation) | `object | None` — logged deviation, accepted |
| #4 Logging | N/A | No logging added (6-line wiring change) |
| #5 Path handling | N/A | No path operations |
| #6 Test quality | Pass | All assertions check specific values |
| #7 Resource leaks | N/A | No resources opened |
| #8 Unsafe deserialization | N/A | No deserialization added |
| #9 Async pitfalls | N/A | Sync code only |
| #10 Import hygiene | Pass | Lazy import follows existing pattern at line 342 |
| #11 Input validation | Pass | Pydantic validates Item fields |
| #12 Dependency hygiene | N/A | No deps changed |
| #13 Fix regressions | Pass | 5859 tests green |

### Data Flow Traced

`patch["character_updates"]["Thorin"]["inventory_promote"][0]` → `promo_kwargs = dict(promo)` → `pop("name")`, `pop("catalog")` → `promote_item(inventory, name, catalog=config, **remaining_kwargs)` → `_find_catalog_match()` or `Item(**kwargs)` → `inventory.items.append(item)`. Safe — Pydantic validates Item construction.

### Devil's Advocate

What if this code is broken? Let me try to break it.

**Scenario 1: catalog=True, no inventory_config.** The caller passes `{"name": "sword", "catalog": True}` but forgets `inventory_config=`. The `catalog` flag is popped, `use_catalog` is True, but `catalog_arg = None` because `inventory_config` is None. `promote_item` gets `catalog=None` and falls through to kwargs. But there ARE no kwargs (only `name` and `catalog` were in the dict, both popped). So it creates `Item(name="sword", narrative_weight=0.3)` — a bare-minimum item. This is not a crash, but it's a silent failure to resolve catalog metadata. Severity: LOW. The world_state agent would need to pass both `catalog: True` AND call `apply_patch(patch, inventory_config=config)`. If it passes one without the other, it gets a minimal item instead of catalog-enriched one. This is documented behavior — `promote_item` falls back gracefully by design.

**Scenario 2: Unexpected keys in promo dict.** What if the patch has `{"name": "sword", "catalog": True, "evil_field": "malicious"}` after popping `name` and `catalog`, `evil_field` ends up in `**promo_kwargs` and gets passed to `promote_item(**kwargs)`, which passes to `Item(**kwargs)`. But Item has `model_config = ConfigDict(extra="allow")` — extra fields are stored but don't cause errors. Not a security issue for a single-player game with AI-generated patches.

**Scenario 3: Race condition.** Could two patches promote the same item simultaneously? `apply_patch` is synchronous and Python has the GIL. No race condition possible.

**Scenario 4: Empty promo list.** `updates.get("inventory_promote", [])` — empty list, loop doesn't execute. Clean.

**Verdict after devil's advocacy:** No new findings. The silent catalog degradation (Scenario 1) is already captured as finding #4. All scenarios are handled safely.

### Deviation Audit

- TEA: **Evolution integration tests pass without new code** → ✓ ACCEPTED by Reviewer: emergent integration from clean architecture — promoted items are in `inventory.items`, `evolve_items` iterates that list. No new code needed.
- TEA: **Journey summary event type passes via fallback** → ✓ ACCEPTED by Reviewer: generic fallback handler is adequate for an event type that may appear rarely. Dedicated handler would be premature.
- Dev: **Used `object` type hint instead of `InventoryConfig`** → ✓ ACCEPTED by Reviewer: follows existing lazy-import pattern in `apply_patch`. The type narrowing happens inside `promote_item` which has the correct annotation.

**Handoff:** To Captain Carrot (SM) for finish-story

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test verification)
- No upstream findings during test verification.

### Reviewer (code review)
- No upstream findings during code review.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Evolution integration tests pass without new code**
  - Spec source: context-epic-17.md, line 60 (Promotion story description)
  - Spec text: "Player or narrator can promote unstructured strings to full Items mid-game, enabling the coal-to-diamond pattern at runtime"
  - Implementation: Evolution integration with promoted items already works — no new code needed for that path
  - Rationale: Promoted items land in `inventory.items` which `evolve_items()` already iterates. The integration is emergent from existing architecture.
  - Severity: minor
  - Forward impact: none — fewer changes needed, which is a good thing
- **Journey summary event type passes via fallback**
  - Spec source: Session context (user request to hook into character advancement)
  - Spec text: "hook in character advancement inventory stuff"
  - Implementation: `generate_journey_summary` handles `item_promotion` event_type through its generic fallback clause, not a dedicated handler
  - Rationale: The fallback `else: lines.append(f"{event.detail}")` produces acceptable output. A dedicated handler could be added later for richer formatting.
  - Severity: minor
  - Forward impact: If journey summaries need promotion-specific formatting, a dedicated handler will be needed

### Dev (implementation)
- **Used `object` type hint instead of `InventoryConfig`**
  - Spec source: TEA assessment, Implementation Gap section
  - Spec text: "add optional param to apply_patch" with InventoryConfig type
  - Implementation: Used `object | None` instead of importing `InventoryConfig` to avoid circular import risk
  - Rationale: `apply_patch` already uses lazy imports for promotion module; keeping the type loose avoids adding another import to a heavily-imported module
  - Severity: minor
  - Forward impact: none — promote_item() handles the type checking internally

### Reviewer (audit)
- No additional deviations found. All 3 logged deviations are accurate and accepted.

### Architect (reconcile)
- No additional deviations found. All 3 entries verified: spec sources exist (`context-epic-17.md`, session context, TEA assessment), spec text is accurately quoted, implementation descriptions match code, forward impact assessments are correct. No AC deferrals to reconcile.