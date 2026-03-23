---
story_id: "53-2"
jira_key: null
epic: "53"
workflow: "tdd"
---
# Story 53-2: StaticLoreRetriever — wrap current behavior as drop-in default

## Story Details
- **ID:** 53-2
- **Jira Key:** none
- **Workflow:** tdd
- **Points:** 2
- **Stack Parent:** none

## Story Context

Before any smart retrieval can be activated, the system needs a zero-risk migration path: a `StaticLoreRetriever` that preserves today's behavior exactly — returning all lore fragments always — while conforming to the new `LoreRetriever` interface from 53-1. This is the refactor story that makes the interface real without changing what agents receive in their prompts.

The ADR (`docs/adr-rag-lore-retrieval.md`, Migration Path Phase 1) explicitly calls this out: "No behavior change — `StaticLoreRetriever` returns everything, same as today." The value is architectural: once `StaticLoreRetriever` is wired into `GamePromptComposer`, every subsequent retriever story (53-4: EmbeddingLoreRetriever) becomes a pure swap — not a new integration. The interface is tested here so that later implementations don't need to re-verify the wiring.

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
**Phase Started:** 2026-03-23T10:32:07Z
**Branch:** feat/53-2-static-lore-retriever

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T10:16:17Z | 2026-03-23T10:20:00Z | 4m |
| red | 2026-03-23T10:20:00Z | - | - |

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Reviewer (code review)

- **Improvement** (non-blocking): LoreFragment dataclass should consider `frozen=True` or deep-copy in `retrieve()` to prevent callers from mutating shared fragment objects. Affects `sidequest/lore/models.py` (add `@dataclass(frozen=True)`) or `sidequest/lore/static_retriever.py:44` (use `copy.deepcopy`). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `-> type(None)` return annotation on `index()` should be `-> None`. Affects `sidequest/lore/retriever.py:23` (change annotation). Already documented as TEA F2. *Found by Reviewer during code review — confirming TEA finding.*
- **Improvement** (non-blocking): `game_state` parameter should be typed via `TYPE_CHECKING` import to satisfy Rule 3. Affects `sidequest/lore/retriever.py:15` (add type annotation). *Found by Reviewer during code review — inherited from 53-1.*

### TEA Findings (RED phase)

**F1 — 53-1 code not on develop:** The 53-1 feature branch (`feat/53-1-lore-fragment-retriever-abc`) was never merged to develop. Only the sprint YAML completion commit landed. Cherry-picked commits `83a0a0c` and `99425e2` into this branch to unblock.

**F2 — `index()` return annotation:** The ABC declares `async def index(...) -> type(None)` which is unusual (should be `-> None`). Tests work with it but Dev should note this is inherited from 53-1.

## Design Deviations

No deviations yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- **TEA: No deviations from spec** → ACCEPTED by Reviewer: confirms implementation matches all 8 ACs exactly as specified
- **Dev: No deviations from spec** → ACCEPTED by Reviewer: agrees, static_retriever.py follows the design section precisely

### Architect (reconcile)
- No additional deviations found.

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** none (47-line implementation, below threshold)
**Files Analyzed:** 1
**Overall:** simplify: clean

**Quality Checks:** 31/31 tests passing. Ruff clean on story files.

**Handoff:** To Reviewer for code review

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

Implementation matches all 8 ACs. StaticLoreRetriever correctly wraps existing lore fields into LoreFragment objects without modifying any existing code.

**Decision:** Proceed to verify.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/lore/static_retriever.py` — New module: StaticLoreRetriever extending LoreRetriever ABC (47 lines)

**Tests:** 31/31 passing (GREEN)
**Branch:** feat/53-2-static-lore-retriever (pushed)

**Handoff:** To review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none (31/31 GREEN, ruff clean, 0 smells) | N/A |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | findings | 6 | confirmed 2, dismissed 4 |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (2 returned, 7 disabled)
**Total findings:** 2 confirmed (both inherited from 53-1, non-blocking), 4 dismissed (with rationale)

### Subagent Finding Dispositions

**Confirmed (inherited, non-blocking):**
1. [TYPE] `-> type(None)` return annotation on `index()` — retriever.py:23, static_retriever.py:46. Evaluates to `<class 'NoneType'>` rather than being the standard `-> None` annotation. Already documented as TEA F2. **Inherited from 53-1 — not in scope for 53-2.**
2. [TYPE] `game_state` parameter unannotated — retriever.py:15, static_retriever.py:40. Violates Rule 3 (type annotations at boundaries). ABC comment documents the reason (inspect.get_annotations failure). **Inherited from 53-1 — not in scope for 53-2.**

**Dismissed:**
3. `source: str` is stringly-typed (medium confidence) — Dismissed: runtime validation via `__post_init__` against `VALID_SOURCES` frozenset is adequate for this maturity stage. A Literal/StrEnum is a reasonable future improvement but is 53-1 scope and not required by any project rule.
4. `metadata: dict` bare dict (low confidence) — Dismissed: metadata is intentionally flexible. Bare dict is acceptable when shape is unknown. No project rule requires parameterized dict types.
5. `token_estimate` no negative validation (low confidence) — Dismissed: the only producer is `len(content.split()) * 4 // 3` which cannot produce negative values. Validation would be dead code.
6. `score` no bounds validation (medium confidence) — Dismissed: StaticLoreRetriever hardcodes 1.0, and future retrievers will define their own scoring logic. Bounds validation is a 53-1 model concern, not 53-2.

### Rule Compliance (Python lang-review checklist)

**Files in scope:** `sidequest/lore/static_retriever.py` (53-2 deliverable), `tests/test_static_lore_retriever.py` (53-2 tests)
**Files out of scope:** `models.py`, `retriever.py`, `__init__.py` (53-1 cherry-picks, "do not touch" list)

| # | Rule | Status | Evidence |
|---|------|--------|----------|
| 1 | Silent exception swallowing | PASS | No try/except blocks in static_retriever.py |
| 2 | Mutable default arguments | PASS | `self._fragments = []` in __init__ body (not signature). No mutable defaults in method signatures. |
| 3 | Type annotations at boundaries | PASS* | `__init__(self, lore: Lore) -> None` fully annotated. `retrieve()` and `index()` mirror ABC signatures exactly. *`game_state` unannotated but inherited from ABC — 53-1 scope. |
| 4 | Logging | N/A | No logging module used |
| 5 | Path handling | N/A | No path operations |
| 6 | Test quality | PASS | 31 tests with specific value assertions. No vacuous `assert True`. Tests cover all 8 ACs plus ID conventions and token estimation. Mock used correctly (MagicMock for game_state, patching where used). |
| 7 | Resource leaks | N/A | No resource acquisition |
| 8 | Unsafe deserialization | N/A | No deserialization |
| 9 | Async/await pitfalls | PASS | `index()` is async with sync body (`list.append`). No blocking I/O calls. Acceptable for a simple override. |
| 10 | Import hygiene | PASS | 3 explicit imports, no star imports, no circular deps. `__init__.py` is empty (acceptable for package marker). |
| 11 | Input validation at boundaries | N/A | No user input boundaries |
| 12 | Dependency hygiene | N/A | No new dependencies added |
| 13 | Fix-introduced regressions | N/A | No fix commits in 53-2 |

### Data Flow Trace

`Lore` (Pydantic model from genre pack YAML) → `StaticLoreRetriever.__init__()` → iterates `("history", "cosmology", "geography")` via `getattr(lore, field_name, "")` → skips empty strings → builds `LoreFragment` per non-empty field → iterates `lore.factions` → builds `LoreFragment` per faction → stores all in `self._fragments` → `retrieve()` returns `list(self._fragments)` (shallow copy, new list)

Safe because: Lore is a Pydantic model with validated fields. `getattr` with `""` default handles missing fields gracefully. `LoreFragment.__post_init__` validates source.

### Wiring Check

Per spec: "No wiring in this story." Confirmed — `orchestrator.py` and `prompt_composer.py` are untouched. StaticLoreRetriever is a standalone class with no integration points yet. Wiring is deferred to a future story.

### Error Handling

- `LoreFragment.__post_init__` validates `source` against `VALID_SOURCES` — `"genre_pack"` is always valid. static_retriever.py:19 hardcodes this. SAFE.
- No exception handling needed — pure data transformation with no I/O, no network, no file access.
- Empty Lore → empty `_fragments` list → `retrieve()` returns `[]`. Tested at `TestAC8EmptyLore`. SAFE.

### Security Analysis

- No user input processed (player_input, game_state, agent_name are all ignored by StaticLoreRetriever)
- No file I/O, network calls, subprocess, or deserialization
- No auth, no secrets, no PII
- Minimal attack surface — this is a pure in-memory data transformation

### Tenant Isolation Audit

N/A — Sidequest is a single-player game. No multi-tenant architecture, no tenant_id fields, no cross-tenant data access concerns. `LoreFragment` holds game lore content, not user-specific data.

### Hard Questions

- **Null inputs?** Lore is Pydantic — required fields enforce type. Can't pass None for `world_name`. Optional string fields default to `""`.
- **Empty inputs?** Handled — `if content:` filters empty strings. Empty factions list → no faction fragments. Tested.
- **Huge inputs?** 100KB history string → large fragment, `token_estimate` of ~100K. No overflow (Python ints are unbounded). No memory issue (just stores the reference).
- **Concurrent access?** `index()` is async, `retrieve()` is sync. `list.append` is atomic under CPython GIL. No race condition in practice.
- **Faction name edge cases?** Names with special chars (e.g., "Drow'kin") → slug `drow'kin` (apostrophe preserved). Only spaces are replaced with hyphens. Acceptable for ID generation.

### VERIFIED Items

1. [VERIFIED] StaticLoreRetriever is a subclass of LoreRetriever — `static_retriever.py:8` declares `class StaticLoreRetriever(LoreRetriever)`. Test `test_is_subclass_of_lore_retriever` confirms at test line 83. No project rules apply to inheritance pattern. Compliant.
2. [VERIFIED] `retrieve()` returns all fragments regardless of input — `static_retriever.py:44` returns `list(self._fragments)` with no filtering logic. Tests confirm with varying player_input, agent_name, and budget_tokens. Compliant with AC2.
3. [VERIFIED] Empty field filtering works — `static_retriever.py:15` checks `if content:` before appending. `getattr(lore, field_name, "")` defaults to empty string. Test `test_empty_cosmology_excluded` confirms. Compliant with AC3.
4. [VERIFIED] Token estimate matches spec — `static_retriever.py:22` uses `len(content.split()) * 4 // 3`. Test `test_token_estimate_uses_word_count_heuristic` at test line 461 verifies exact formula. Compliant with spec.
5. [VERIFIED] `index()` appends to fragment list — `static_retriever.py:47` calls `self._fragments.append(fragment)`. Tests confirm count increases and new fragment appears in subsequent `retrieve()`. Compliant with AC6.
6. [VERIFIED] Content fidelity — `static_retriever.py:20` passes `content=content` directly from Lore field. No transformation, truncation, or wrapping. Tests at `TestAC7ContentFidelity` verify exact string match including 5000-char content. Compliant with AC7.

**VERIFIED challenge against subagent findings:** Type-design flagged `game_state` unannotated and `-> type(None)`. Both are in ABC (retriever.py), not in 53-2's deliverable. StaticLoreRetriever correctly mirrors the ABC signatures — it cannot deviate without violating the interface contract. No contradiction.

**VERIFIED challenge against project rules:** Checked all VERIFIEDs against Rules 1-13. No conflicts. The only rule-relevant concern (Rule 3, type annotations) applies to the ABC, not the implementation.

### Devil's Advocate

Let me argue this code is broken.

**The shallow copy is a ticking time bomb.** `retrieve()` returns `list(self._fragments)` — a new list, but the LoreFragment objects inside are shared references. LoreFragment is a mutable dataclass (no `frozen=True`). Any downstream code that does `fragments[0].content = "something"` or `fragments[0].score = 0.5` will silently corrupt the retriever's internal state. Every subsequent `retrieve()` call returns the mutated data. This is particularly insidious because it's a read method that appears safe but exposes mutable internals. When EmbeddingLoreRetriever (53-4) swaps in, if scoring logic modifies fragment scores in-place before returning, it would corrupt the static retriever's data if code switches between retrievers.

**Counter-argument:** In practice, the callers don't mutate fragments — they read content for prompt composition. And the spec says "returns all fragments" without specifying immutability guarantees. Adding `frozen=True` to LoreFragment would break `index()` patterns that might need to update fragments. The risk is theoretical, not demonstrated by any current code path. This is a valid future improvement but not a blocking issue for a 2-point story.

**Faction slug collision could cause data loss.** If a genre pack defines "Iron Concord" and "Iron-Concord" as separate factions, the second overwrites the first's ID. Both fragments are appended (no dedup by ID), but having two fragments with identical IDs could confuse downstream consumers that use ID as a key.

**Counter-argument:** Genre packs are author-curated YAML, not user input. Faction names that differ only by space-vs-hyphen would be a data quality bug in the genre pack, not a code bug. The StaticLoreRetriever's job is to faithfully convert what exists, not to validate genre pack naming conventions. And having duplicate IDs is harmless for the static retriever — it returns all fragments regardless, and consumers iterate the list, not look up by ID.

**The `async def index()` with a sync body is misleading.** It promises async behavior but delivers none. A caller might `await` it expecting non-blocking I/O, but it's just a synchronous list append wrapped in an unnecessary coroutine. When the EmbeddingLoreRetriever arrives (which actually does async vector DB operations), code that was written assuming `index()` is fast will still be correct — but the async contract is a lie for the static implementation.

**Counter-argument:** The ABC defines `index()` as async because future implementations (embedding-based) will genuinely need async. The static implementation conforms to the contract. A sync-bodied async function is a standard Python pattern for interface compliance — it's not a bug, it's a protocol adapter.

**Verdict from Devil's Advocate:** No new blocking findings. The shallow copy concern is the most serious but remains MEDIUM severity — it requires downstream code to mutate returned fragments, which no current code does and which would be an anti-pattern regardless.

## Reviewer Assessment

**Verdict:** APPROVED

**Observations:**

1. [VERIFIED] StaticLoreRetriever correctly implements LoreRetriever ABC — evidence: `static_retriever.py:8`, test confirms `issubclass`. All abstract methods implemented with matching signatures.
2. [VERIFIED] `retrieve()` returns all fragments regardless of input — evidence: `static_retriever.py:44` returns `list(self._fragments)` unconditionally. 5 tests confirm across varying inputs.
3. [VERIFIED] Fragment construction correct — source="genre_pack" (line 19), score=1.0 (line 22), token_estimate formula matches spec (line 22), IDs match convention (lines 18, 28). Tests verify each.
4. [VERIFIED] Empty lore edge case handled — evidence: `static_retriever.py:15` `if content:` guard. `TestAC8EmptyLore` confirms empty list returned.
5. [VERIFIED] `index()` correctly appends — evidence: `static_retriever.py:47`. Three async tests verify accumulation.
6. [VERIFIED] Content fidelity preserved — evidence: `static_retriever.py:20` passes content directly. `TestAC7ContentFidelity` verifies with 5000-char string.
7. [MEDIUM] Shallow copy exposes mutable internals — `static_retriever.py:44` shares LoreFragment objects. No `frozen=True` on dataclass. Theoretical corruption if callers mutate. Not blocking — no current code path mutates returned fragments.
8. [LOW] Faction slug collision possible — `static_retriever.py:26`. Names differing only in space/hyphen produce duplicate IDs. Genre packs are curated data — author responsibility.
9. [TYPE] `-> type(None)` unconventional annotation — inherited from 53-1 ABC. Documented as TEA F2. Not 53-2 scope.
10. [TYPE] `game_state` unannotated — inherited from 53-1 ABC with documented reason. Not 53-2 scope.

**[EDGE]** Not assessed — edge-hunter disabled via settings.
**[SILENT]** Not assessed — silent-failure-hunter disabled via settings.
**[TEST]** Not assessed — test-analyzer disabled via settings.
**[DOC]** Not assessed — comment-analyzer disabled via settings.
**[TYPE]** 2 confirmed findings (both inherited from 53-1, non-blocking), 4 dismissed with rationale. See Subagent Finding Dispositions above.
**[SEC]** Not assessed — security disabled via settings.
**[SIMPLE]** Not assessed — simplifier disabled via settings.
**[RULE]** Not assessed — rule-checker disabled via settings.

**Data flow traced:** `Lore` (Pydantic) → `__init__` iterates fields/factions → `LoreFragment` construction with validated source → `self._fragments` list → `retrieve()` returns shallow copy. Safe: no user input processed, no I/O, pure data transformation.
**Pattern observed:** Clean adapter pattern — wraps existing data model into new interface with zero behavior change. Exactly what a migration-path story should look like. `static_retriever.py:8-47`.
**Error handling:** `LoreFragment.__post_init__` validates source at construction. Empty fields filtered. No exception paths needed — pure transformation.

**Handoff:** To Ruby Rhod for finish-story