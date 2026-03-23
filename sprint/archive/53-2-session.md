---
story_id: "53-2"
jira_key: "none"
epic: "53"
workflow: "tdd"
---
# Story 53-2: StaticLoreRetriever — wrap current behavior as drop-in default

## Story Details
- **ID:** 53-2
- **Jira Key:** none
- **Workflow:** tdd
- **Points:** 2
- **Type:** refactor
- **Stack Parent:** none

## Story Context

Before any smart retrieval can be activated, the system needs a zero-risk migration path: a `StaticLoreRetriever` that preserves today's behavior exactly — returning all lore fragments always — while conforming to the new `LoreRetriever` interface from 53-1. This is the refactor story that makes the interface real without changing what agents receive in their prompts.

The ADR (`docs/adr-rag-lore-retrieval.md`, Migration Path Phase 1) explicitly calls this out: "No behavior change — `StaticLoreRetriever` returns everything, same as today." The value is architectural: once `StaticLoreRetriever` is wired into `GamePromptComposer`, every subsequent retriever story (53-4: EmbeddingLoreRetriever) becomes a pure swap — not a new integration. The interface is tested here so that later implementations don't need to re-verify the wiring.

This story also provides the long-term fallback: genre packs that don't define tagged fragments continue to receive full static lore injection via this retriever indefinitely.

## Technical Requirements

**Create:** `sidequest/lore/static_retriever.py` — `StaticLoreRetriever` class

**Design:**
- Constructor: `__init__(self, lore: Lore)` — accepts the `Lore` model from `sidequest/genre/models.py`
- Builds internal `self._fragments: list[LoreFragment]` from the `Lore` model at init time
- Each lore field (history, cosmology, geography) becomes one `LoreFragment` with `source='genre_pack'`
- Each faction becomes one `LoreFragment` with `source='genre_pack'`
- `score` is `1.0` for all fragments (static: always fully relevant by definition)
- `token_estimate`: simple word-count heuristic (`len(content.split()) * 4 // 3`)
- `id` convention: `"static:history"`, `"static:cosmology"`, `"static:geography"`, `"static:faction:{faction.name.lower().replace(' ', '-')}"`
- `retrieve()` returns all `self._fragments` regardless of input parameters — never truncates based on budget
- `index()` appends a new `LoreFragment` to `self._fragments`

**Acceptance Criteria:**
1. StaticLoreRetriever implements LoreRetriever interface
2. retrieve() returns all fragments regardless of input
3. Fragment count matches non-empty lore fields
4. Fragment source is 'genre_pack' for all static fragments
5. Fragment score is 1.0 for all static fragments
6. index() appends to the fragment list
7. Fragment content matches the original lore field text
8. Zero-fragment retriever works (edge case with empty lore)

**Do not touch:**
- `sidequest/genre/lore.py` — do not modify existing `format_lore_context()` or `format_factions_context()` functions
- `sidequest/orchestrator.py` — no wiring in this story
- `sidequest/prompt_composer.py` — no wiring in this story
- `sidequest/lore/models.py` or `sidequest/lore/retriever.py` — these are 53-1's outputs

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T12:08:02Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T11:00:00Z | 2026-03-23T11:59:45Z | 59m 45s |
| red | 2026-03-23T11:59:45Z | 2026-03-23T12:02:02Z | 2m 17s |
| green | 2026-03-23T12:02:02Z | 2026-03-23T12:02:41Z | 39s |
| review | 2026-03-23T12:02:41Z | 2026-03-23T12:08:02Z | 5m 21s |
| finish | 2026-03-23T12:08:02Z | - | - |

## Sm Assessment

Story 53-2 is a straightforward 2-point refactor. The LoreRetriever ABC (53-1) and EmbeddingLoreRetriever (53-4) are already done, so this story fills in the static fallback implementation. Clear ACs, well-scoped, no external dependencies. Ready for RED phase — TEA writes failing tests for the 8 acceptance criteria.

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Reviewer (code review)
- **Improvement** (non-blocking): `type(None)` return annotation on `index()` in both `LoreRetriever` ABC (retriever.py:23) and `StaticLoreRetriever` (static_retriever.py:46) should be `-> None`. `type(None)` is a runtime expression evaluating to `NoneType`, not a standard type annotation. Affects `sidequest/lore/retriever.py` and `sidequest/lore/static_retriever.py` (change return annotation to `-> None`). *Found by Reviewer during code review.*

## Design Deviations

No deviations yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Reviewer (audit)
- No spec deviations found. Implementation matches all 8 acceptance criteria exactly.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | findings | 4 | confirmed 1, dismissed 3 |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (2 returned, 7 disabled via settings)
**Total findings:** 1 confirmed (deferred — inherited from ABC), 3 dismissed (with rationale)

### Subagent Finding Decisions

**TYPE F1 (confirmed, deferred):** `type(None)` return annotation on `index()` at static_retriever.py:46. This is inherited from the ABC at retriever.py:23. Cannot fix here without changing the ABC, which is out of scope ("Do not touch: sidequest/lore/retriever.py"). Filed as delivery finding.

**TYPE F2 (dismissed):** Missing `__all__` — no module in `sidequest/lore/` defines `__all__`. Consistent with codebase pattern. Not introduced by this PR.

**TYPE F3 (dismissed):** Hardcoded field names ("history", "cosmology", "geography") — spec explicitly requires iterating these three fields. Dynamic iteration via `model_fields` would include `world_name` and `factions` which require different handling. Hardcoded list is intentional and clearer.

**TYPE F4 (dismissed):** Stringly-typed `LoreFragment.source` — this is about the LoreFragment model from story 53-1, not this story's code. Out of scope.

### Rule Compliance

**Python lang-review checklist (#1–#13) applied to `static_retriever.py`:**

| Rule | Check | Result |
|------|-------|--------|
| #1 Silent exceptions | No try/except in module | PASS |
| #2 Mutable defaults | `_fragments` initialized per-instance in `__init__` body, not as class var | PASS |
| #3 Type annotations | `__init__(lore: Lore) -> None` ✓, `retrieve(...)` all params typed ✓, `game_state` intentionally untyped per ABC ✓, `index(fragment: LoreFragment) -> type(None)` — `type(None)` is technically wrong but matches ABC (deferred) | PASS with note |
| #4 Logging | No logging in module — acceptable for a pure data transformer | PASS |
| #5 Path handling | No path operations | PASS |
| #6 Test quality | 31 tests, specific value assertions, no vacuous asserts, proper async markers | PASS |
| #7 Resource leaks | No file/network/DB resources | PASS |
| #8 Unsafe deserialization | No deserialization | PASS |
| #9 Async pitfalls | `index()` is async with no blocking calls — safe. No missing awaits. | PASS |
| #10 Import hygiene | No star imports, no circular imports. Missing `__all__` consistent with codebase | PASS |
| #11 Input validation | No user input boundaries — internal module | PASS |
| #12 Dependency hygiene | No new dependencies | PASS |
| #13 Fix regressions | N/A — no fixes | PASS |

### Devil's Advocate

Let me argue this code is broken. Minimum 200 words.

**The slug generation is fragile.** `faction.name.lower().replace(" ", "-")` only handles spaces. What about faction names with apostrophes ("O'Brien's Guard" → "o'brien's-guard"), slashes ("North/South Alliance" → "north/south-alliance"), or Unicode characters ("Ñandú Riders")? The ID becomes a quasi-URL-slug but with no real slugification. If two factions have names that slugify identically — "Iron-Concord" and "Iron Concord" — their fragment IDs collide and the second silently overwrites the first in a list (though since they're in a list, both would exist with the same ID, meaning ID-based lookups would return the first match).

**The defensive copy in `retrieve()` protects against external mutation but not against concurrent `index()` calls.** If an async task calls `index()` while another is iterating the returned list, the *list copy* is safe, but `self._fragments` grows. In a multi-task async scenario, `retrieve()` returns a snapshot, which is actually the right behavior — but it's undocumented.

**The `token_estimate` heuristic `len(content.split()) * 4 // 3` rounds down.** For a single-word string, `1 * 4 // 3 = 1`. For empty content (which can't happen due to the `if content` guard), it would be 0. The heuristic is reasonable but the 4/3 ratio assumes roughly 1.33 tokens per word. Real tokenizers produce ~1.3-1.5 tokens per English word, so this is a slight underestimate on average. For budget-aware retrievers downstream, this could mean returning slightly more content than the budget allows. However, `StaticLoreRetriever` ignores the budget entirely, so this is moot here — it only matters when the token_estimate is consumed by `EmbeddingLoreRetriever` or `GamePromptComposer`.

**Faction with empty description?** `Faction(name="Test", description="")` is valid per Pydantic (description is `str`, not `str` with min_length). `"".split()` returns `[]`, `len([]) * 4 // 3 = 0`, so `token_estimate=0`. The fragment would have empty content and zero token estimate — a degenerate but non-crashing case.

**Verdict after devil's advocacy:** None of these issues are blocking. The slug fragility is a known limitation acceptable for genre pack data (authored by developers, not end users). The concurrent access pattern is safe due to the defensive copy. The token estimate is adequate for its purpose (rough budgeting). Empty faction descriptions are theoretically possible but practically irrelevant.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** `Lore` (Pydantic model from genre pack YAML) → `StaticLoreRetriever.__init__()` builds `self._fragments: list[LoreFragment]` → `retrieve()` returns `list(self._fragments)` defensive copy → caller receives snapshot. Safe because: content is copied verbatim (AC7), no transformation or sanitization needed, no user-controlled input reaches the constructor.

**Pattern observed:** [VERIFIED] Defensive copy in `retrieve()` at static_retriever.py:44 — `return list(self._fragments)` prevents external mutation of internal state. Complies with immutable-return-from-mutable-internal pattern. No project rule requires this explicitly, but it's good practice confirmed by the test suite (indexed fragments appear in subsequent retrieve calls but callers can't corrupt the internal list).

**Error handling:** [VERIFIED] Empty lore fields handled by `if content:` guard at static_retriever.py:15. Empty faction list handled by `for faction in lore.factions:` iterating empty list. Both paths tested: `TestAC8EmptyLore` (empty_lore fixture) and `TestAC3FragmentCount.test_empty_cosmology_excluded` (partial_lore fixture). No exceptions possible from normal operation. No project rule requires additional error handling for this internal module.

**Wiring:** Not applicable — story explicitly excludes wiring (`orchestrator.py`, `prompt_composer.py` are do-not-touch).

**Security analysis:** [VERIFIED] No user input reaches this module. `player_input` parameter is accepted by `retrieve()` but completely ignored (static_retriever.py:44 returns fragments regardless). No file I/O, no network, no subprocess, no deserialization. No tenant isolation needed (single-player game engine per SOUL.md).

**[EDGE]** Not assessed — edge-hunter disabled via settings.
**[SILENT]** Not assessed — silent-failure-hunter disabled via settings.
**[TEST]** Not assessed — test-analyzer disabled via settings.
**[DOC]** Not assessed — comment-analyzer disabled via settings.
**[TYPE]** 1 finding confirmed (deferred): `type(None)` return annotation inherited from ABC. 3 findings dismissed: missing `__all__` (codebase-wide pattern), hardcoded field names (per spec), stringly-typed source (out of scope — 53-1 model).
**[SEC]** Not assessed — security disabled via settings.
**[SIMPLE]** Not assessed — simplifier disabled via settings.
**[RULE]** Not assessed — rule-checker disabled via settings.

**Tenant isolation audit:** Not applicable. This is a single-player game engine. No tenant isolation, no multi-tenant data handling. `StaticLoreRetriever` has no trait methods handling tenant data. `LoreFragment` has no tenant-relevant fields.

**Handoff:** To Ruby Rhod (SM) for finish-story