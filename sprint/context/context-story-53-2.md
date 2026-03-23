---
parent: context-epic-53.md
workflow: tdd
---
# Story 53-2: StaticLoreRetriever — wrap current behavior as drop-in default

## Business Context

Before any smart retrieval can be activated, the system needs a zero-risk migration path: a `StaticLoreRetriever` that preserves today's behavior exactly — returning all lore fragments always — while conforming to the new `LoreRetriever` interface from 53-1. This is the refactor story that makes the interface real without changing what agents receive in their prompts.

The ADR (`docs/adr-rag-lore-retrieval.md`, Migration Path Phase 1) explicitly calls this out: "No behavior change — `StaticLoreRetriever` returns everything, same as today." The value is architectural: once `StaticLoreRetriever` is wired into `GamePromptComposer`, every subsequent retriever story (53-4: EmbeddingLoreRetriever) becomes a pure swap — not a new integration. The interface is tested here so that later implementations don't need to re-verify the wiring.

This story also provides the long-term fallback: genre packs that don't define tagged fragments continue to receive full static lore injection via this retriever indefinitely.

## Technical Guardrails

- **Create:** `sidequest/lore/static_retriever.py` — `StaticLoreRetriever` class
- **Existing code to wrap (do not delete):** `sidequest/genre/lore.py` — `format_lore_context()` (line 11) and `format_factions_context()` (line 30). These functions remain in place; `StaticLoreRetriever` calls them internally to build `LoreFragment` objects from a `Lore` model.
- **Depends on:** `LoreFragment` and `LoreRetriever` from 53-1 (`sidequest/lore/models.py`, `sidequest/lore/retriever.py`)

**StaticLoreRetriever design:**
- Constructor: `__init__(self, lore: Lore)` — accepts the `Lore` model from `sidequest/genre/models.py`
- Builds internal `self._fragments: list[LoreFragment]` from the `Lore` model at init time
- Each lore field (history, cosmology, geography) becomes one `LoreFragment` with `source='genre_pack'`
- Each faction becomes one `LoreFragment` with `source='genre_pack'`
- `score` is `1.0` for all fragments (static: always fully relevant by definition)
- `token_estimate`: use a simple word-count heuristic (`len(content.split()) * 4 // 3`) — same approach the chunker (53-5) will use
- `id` convention: `"static:history"`, `"static:cosmology"`, `"static:geography"`, `"static:faction:{faction.name.lower().replace(' ', '-')}"`
- `retrieve()` returns all `self._fragments` regardless of `player_input`, `game_state`, or `budget_tokens` — this is the defining characteristic of the static retriever
- `index()` appends a new `LoreFragment` to `self._fragments` (supports runtime lore addition; same semantics as the current `lore_established` dict)

**Pattern from ADR (`docs/adr-rag-lore-retrieval.md`, Retriever Interface section):**
```python
class StaticLoreRetriever(LoreRetriever):
    """Current behavior — returns all lore always. Drop-in default."""

    def retrieve(self, player_input, game_state, agent_name, budget_tokens=200):
        return self._all_fragments  # same as today
```

**Do not touch:**
- `sidequest/genre/lore.py` — do not modify the existing `format_lore_context()` or `format_factions_context()` functions. They may continue to be used by other callers (orchestrator, prompt composer) until wiring stories complete.
- `sidequest/orchestrator.py` — no wiring in this story
- `sidequest/prompt_composer.py` — no wiring in this story
- `sidequest/lore/models.py` or `sidequest/lore/retriever.py` — these are 53-1's outputs; do not modify

## Scope Boundaries

**In scope:**
- `sidequest/lore/static_retriever.py` with `StaticLoreRetriever` implementing `LoreRetriever`
- Fragment construction from `Lore` model (history, cosmology, geography, factions)
- `retrieve()` returning full fragment list regardless of query context
- `index()` appending new fragments to internal list
- Unit tests: verify fragment count matches lore fields, verify `retrieve()` ignores all query parameters, verify `index()` grows the list, verify empty lore fields produce no fragments

**Out of scope:**
- Wiring into `GamePromptComposer` or `orchestrator.py` — that is a separate integration story
- Keyword scoring or relevance filtering of any kind
- SQLite or embedding operations (53-3, 53-4)
- Chunking (53-5)
- Modifying `format_lore_context()` or `format_factions_context()`

## AC Context

**AC1: StaticLoreRetriever implements LoreRetriever.**
Test: `from sidequest.lore.static_retriever import StaticLoreRetriever; assert issubclass(StaticLoreRetriever, LoreRetriever)`. Instantiation with a valid `Lore` object does not raise.

**AC2: retrieve() returns all fragments regardless of input.**
Test: Build a `Lore` with history, cosmology, geography, and two factions. Call `retriever.retrieve("completely unrelated query", mock_state, "narrator", budget_tokens=10)` — verify all five fragments are returned even though the budget is only 10 tokens. The static retriever never truncates.

**AC3: Fragment count matches non-empty lore fields.**
Test: `Lore(world_name="X", history="some history", cosmology="", geography="geo", factions=[f1, f2])` — expect exactly four fragments: history, geography, faction-1, faction-2. The empty cosmology field produces no fragment.

**AC4: Fragment source is 'genre_pack' for all static fragments.**
Test: Every fragment in `retriever.retrieve(...)` has `fragment.source == 'genre_pack'`.

**AC5: Fragment score is 1.0 for all static fragments.**
Test: Every fragment in `retriever.retrieve(...)` has `fragment.score == 1.0`.

**AC6: index() appends to the fragment list.**
Test: Count fragments before and after `await retriever.index(new_fragment)` — after-count equals before-count + 1. The new fragment is included in subsequent `retrieve()` calls.

**AC7: Fragment content matches the original lore field text.**
Test: `Lore(history="Three generations ago...")` → the history fragment's `content` contains `"Three generations ago..."`. The text must not be truncated or reformatted (the static retriever is a wrapper, not a transformer).

**AC8: Zero-fragment retriever works (edge case).**
Test: `Lore(world_name="Empty World")` with no history/cosmology/geography/factions → `retriever.retrieve(...)` returns `[]` without error.

## Assumptions

- This story is a pure refactor — game behavior is unchanged. No A/B testing or feature flag needed until the embedding retriever (53-4) is activated.
- `format_lore_context()` and `format_factions_context()` in `sidequest/genre/lore.py` remain the canonical format functions for the existing call sites; `StaticLoreRetriever` builds `LoreFragment` objects independently rather than calling those functions (to avoid coupling the model layer to the format functions)
- `Lore` model is at `sidequest/genre/models.py` line 96; the fields `history`, `cosmology`, `geography`, and `factions` are the exhaustive set to wrap
- 53-1 is merged before this story begins
