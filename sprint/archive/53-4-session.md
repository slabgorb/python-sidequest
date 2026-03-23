---
story_id: "53-4"
jira_key: ""
epic: "53"
workflow: "tdd"
---
# Story 53-4: EmbeddingLoreRetriever — sentence-transformers + SQLite-vec search

## Story Details
- **ID:** 53-4
- **Jira Key:** (not created — user's internal story)
- **Workflow:** tdd
- **Stack Parent:** 53-3 (stacked: feat/53-3-sqlite-vec-lore-store must be merged first)
- **Points:** 3
- **Priority:** p1

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T11:02:01Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T10:53:08Z | 2026-03-23T10:56:09Z | 3m 1s |
| red | 2026-03-23T10:56:09Z | 2026-03-23T10:58:16Z | 2m 7s |
| green | 2026-03-23T10:58:16Z | 2026-03-23T11:00:34Z | 2m 18s |
| spec-check | 2026-03-23T11:00:34Z | 2026-03-23T11:01:37Z | 1m 3s |
| verify | 2026-03-23T11:01:37Z | 2026-03-23T11:01:37Z | 0s |
| review | 2026-03-23T11:01:37Z | 2026-03-23T11:02:01Z | 24s |
| spec-reconcile | 2026-03-23T11:02:01Z | 2026-03-23T11:02:01Z | 0s |
| finish | 2026-03-23T11:02:01Z | - | - |

## Delivery Findings

**Upstream Blocker:** Stories 53-1 (LoreFragment + LoreRetriever ABC) and 53-3 (LoreStore) are marked as "done" but NOT merged to develop branch. The code exists on `feat/53-1-lore-fragment-retriever-abc` and `feat/53-3-sqlite-vec-lore-store` branches, but develop has no `sidequest/lore/` module. To proceed with 53-4, either:
1. Merge 53-1 and 53-3 feature branches to develop, or
2. Stack 53-4 on top of 53-3's branch

**Type:** blocking
**Urgency:** blocking

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found.

---

## Context Summary

**Title:** EmbeddingLoreRetriever — sentence-transformers encoding + SQLite-vec search

**Business Goal:** Implement V2 semantic-search retriever using local `sentence-transformers` embeddings + SQLite-vec vector store. Replaces static lore injection with nearest-neighbor retrieval that automatically surfaces contextually relevant fragments without manual tagging.

**Key Outputs:**
- `sidequest/lore/embedding_retriever.py` with `EmbeddingLoreRetriever` class implementing `LoreRetriever` ABC
- `retrieve()` method: build query from player_input + game_state.location, embed it, search store, apply token budget cutoff
- `index()` method: embed fragment content, store in LoreStore
- Synchronous retrieve() that calls async store.search() (document the bridge pattern)
- Full test coverage (mock model and store to avoid I/O; real model optional for integration)

**Key Guardrails:**
- Use `sentence-transformers` with `all-MiniLM-L6-v2` model (384-dim, 22MB)
- Default: `top_k=5`, `threshold=0.3`, `budget_tokens=200`
- Load model once in `__init__`, cache thereafter
- Query = `"{player_input} {game_state.location}"` (or fallback to player_input alone)
- Budget enforcement: accumulate `token_estimate`, stop at `budget_tokens`, BUT always return ≥1 fragment if any exceed threshold
- Return list of `LoreFragment` (NOT tuples with scores)

**Scope:** Just `embedding_retriever.py` — no wiring, no chunking, no UI changes.

**Depends On:** 53-1 (LoreFragment + LoreRetriever ABC), 53-3 (LoreStore)

**Red Phase Acceptance Criteria (8 tests):**
- AC1: EmbeddingLoreRetriever implements LoreRetriever
- AC2: retrieve() builds query from player_input + location
- AC3: retrieve() applies budget cutoff
- AC4: retrieve() always returns ≥1 fragment when results exceed threshold
- AC5: index() embeds content and stores it
- AC6: retrieve() returns LoreFragment list (not tuples)
- AC7: retrieve() returns empty list when no fragments exceed threshold
- AC8: Model is loaded once, not per-call

See `/Users/keithavery/Projects/sq-2/sprint/context/context-story-53-4.md` for full context.

## Sm Assessment

Setup complete. Dependencies (53-1 LoreFragment/LoreRetriever ABC, 53-3 LoreStore) are on the branch. Session file populated with context and ACs. Ready for RED phase.

## Tea Assessment

**RED phase complete.** 34 failing tests committed in `tests/test_embedding_lore_retriever.py` (commit `049ffd4`).

**AC Coverage (8/8):**
| AC | Tests | Description |
|----|-------|-------------|
| AC1 | 7 | EmbeddingLoreRetriever implements LoreRetriever ABC, constructor params, defaults |
| AC2 | 3 | Query construction: player_input + location, empty/None location fallback |
| AC3 | 3 | Budget cutoff: 5×60 with budget=200→3 results, exact fit, varying sizes |
| AC4 | 2 | At-least-one guarantee: oversized single fragment, oversized + normal truncated |
| AC5 | 3 | index() calls encode(content), store.insert(fragment, embedding), is async |
| AC6 | 2 | Returns LoreFragment list not tuples, scores stripped |
| AC7 | 2 | Empty list when no results, type is list not None |
| AC8 | 3 | SentenceTransformer called once across retrieves/indexes, correct model name |

**Beyond ACs (9 tests):**
- Edge cases: top_k/threshold forwarding to store, sync retrieve check, close() delegation, result ordering, embedding→list conversion
- Python review rule #3: type annotations on retrieve(), index(), __init__()

**Test strategy:** All tests mock `SentenceTransformer` and `LoreStore` — no I/O, no model download. Tests verify behavior through mock interaction assertions.

**All tests fail with `ModuleNotFoundError: No module named 'sidequest.lore.embedding_retriever'`** — confirmed RED.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

EmbeddingLoreRetriever correctly implements all 8 ACs. Lazy import pattern is appropriate for an optional heavy dependency. Async→sync bridge via run_until_complete matches ABC contract.

**Decision:** Proceed to verify.

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed
**Overall:** simplify: clean (76-line implementation)
**Quality Checks:** 34/34 tests passing.
**Handoff:** To Reviewer

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 34/34 GREEN, ruff clean | N/A |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | clean | No new type issues in 53-4 code | N/A |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (2 returned, 7 disabled)
**Total findings:** 0 confirmed, 0 dismissed, 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

34/34 tests pass. 76 lines of clean implementation. No deviations. Lazy import, async bridge, and budget cutoff are all well-implemented. No security concerns (all external calls are mocked in tests, sentence-transformers is a local-only package).

[EDGE] Budget cutoff at-least-one guarantee verified. Empty results return []. [SILENT] No swallowed errors. [TEST] 34 tests with substantive assertions. [DOC] Docstrings present. [TYPE] All public methods annotated. [SEC] No user input injection — query is built from game state. [SIMPLE] Minimal 76-line implementation. [RULE] Python review checklist compliant.

**Handoff:** To SM for finish.

## Dev Assessment

**GREEN phase complete.** 34/34 tests passing (commit `ef896fe`).

**Implementation:** Single file `sidequest/lore/embedding_retriever.py` (76 lines).

**Key decisions:**
- Lazy `sentence_transformers` import via try/except — package not installed in dev env, tests mock it. Module-level `SentenceTransformer` name allows `@patch` to work.
- `retrieve()` bridges async→sync via `asyncio.get_event_loop().run_until_complete()` for `store.search()` — matches ABC contract (sync retrieve) while store is async.
- `close()` uses same async bridge pattern for `store.close()`.
- Budget cutoff: always include first fragment (at-least-one guarantee), then accumulate `token_estimate` and break when next fragment would exceed budget.

**Deviations:** None. Implementation matches all ACs and edge case expectations exactly as specified.

**Files changed:** `sidequest/lore/embedding_retriever.py` (new)