---
parent: context-epic-53.md
workflow: tdd
---
# Story 53-1: LoreFragment model and LoreRetriever ABC

## Business Context

Every piece of lore injected into agent prompts — history, cosmology, geography, faction detail — currently arrives as a monolithic text dump via `format_lore_context()` and `format_factions_context()` in `sidequest/genre/lore.py`. All content goes into every prompt on every turn, regardless of relevance. The low_fantasy genre pack alone contributes 185–265 tokens of attention-valley content per agent per session init — most of it irrelevant to the scene at hand.

This story establishes the foundational data contract for the RAG lore retrieval system defined in `docs/adr-rag-lore-retrieval.md`. It defines two things: the `LoreFragment` dataclass (the atom of retrieved lore) and the `LoreRetriever` ABC (the interface every retriever implementation must satisfy). Nothing is wired yet — this is the contract layer that all subsequent stories (53-2 through 53-4) depend on.

Without a stable interface, later stories cannot be developed independently or tested in isolation. Getting the signature right here prevents churn across the retriever implementations.

## Technical Guardrails

- **Create new package:** `sidequest/lore/__init__.py` — empty package init
- **Create:** `sidequest/lore/models.py` — `LoreFragment` dataclass
- **Create:** `sidequest/lore/retriever.py` — `LoreRetriever` ABC

**LoreFragment fields (all required unless noted):**
- `id: str` — unique identifier, e.g. `"genre:history:0"` or `"npc:tavern-keeper"`
- `source: Literal['genre_pack', 'lore_established', 'npc', 'quest']` — origin of the fragment
- `content: str` — the actual lore text to be injected into the prompt
- `score: float` — relevance score assigned by the retriever (0.0–1.0); default `0.0` for static retrieval
- `token_estimate: int` — estimated token count of `content`
- `metadata: dict` — arbitrary key-value bag for tags, locations, faction names, etc.

**LoreRetriever ABC pattern:**
- Import `ABC, abstractmethod` from `abc`
- Import `GameState` from `sidequest.game.state` using `TYPE_CHECKING` guard
- `retrieve()` is a synchronous method (not `async`) — keyword retrieval is in-memory, <1ms
- `index()` is `async` — embedding-based implementations (53-4) do async I/O during indexing

**Exact signatures from ADR (`docs/adr-rag-lore-retrieval.md`, Retriever Interface section):**
```python
@abstractmethod
def retrieve(
    self,
    player_input: str,
    game_state: GameState,
    agent_name: str,
    budget_tokens: int = 200,
) -> list[LoreFragment]: ...

@abstractmethod
async def index(self, fragment: LoreFragment) -> None: ...
```

- Use `from __future__ import annotations` for forward-compatible type hints
- Use `@dataclass` for `LoreFragment`, not Pydantic — keep it lightweight
- The `source` field should be typed as `Literal['genre_pack', 'lore_established', 'npc', 'quest']`
- Do NOT add any retrieval logic to this story — only the contract

**Do not touch:**
- `sidequest/genre/lore.py` — existing format functions are untouched until 53-2
- `sidequest/genre/models.py` — `Lore` model is unchanged in this story
- `sidequest/orchestrator.py` — no wiring yet

## Scope Boundaries

**In scope:**
- `sidequest/lore/__init__.py` (empty package init)
- `sidequest/lore/models.py` with `LoreFragment` dataclass
- `sidequest/lore/retriever.py` with `LoreRetriever` ABC
- Unit tests: `LoreFragment` instantiation with all fields, `source` field rejects invalid literals, `retrieve()` and `index()` are abstract (cannot instantiate `LoreRetriever` directly)

**Out of scope:**
- Any concrete retriever implementation (53-2, 53-4)
- SQLite store (53-3)
- Chunker (53-5)
- Any wiring into the prompt composer or orchestrator
- Embedding or keyword scoring logic

## AC Context

**AC1: LoreFragment is a dataclass with all six fields.**
Test: `from sidequest.lore.models import LoreFragment` — no `ImportError`. Instantiate with all fields: `LoreFragment(id="test", source="genre_pack", content="...", score=0.5, token_estimate=12, metadata={})`. Verify `dataclasses.fields(LoreFragment)` returns exactly six fields by name. Verify `score=0.0` is the default.

**AC2: source field enforces the four valid literals.**
Test: Constructing `LoreFragment(source="invalid_source", ...)` either raises `TypeError`/`ValueError` at runtime or (acceptable if using `Literal` without validation) is at minimum annotated correctly so mypy catches it. Preferred: use a `__post_init__` guard or `Literal` annotation. The four valid values are `'genre_pack'`, `'lore_established'`, `'npc'`, `'quest'`.

**AC3: LoreRetriever ABC cannot be instantiated directly.**
Test: `LoreRetriever()` raises `TypeError: Can't instantiate abstract class`. A concrete subclass that does not implement both `retrieve()` and `index()` also raises `TypeError`.

**AC4: retrieve() signature matches the ADR exactly.**
Test: A minimal concrete implementation `class _Impl(LoreRetriever): def retrieve(self, player_input, game_state, agent_name, budget_tokens=200): return [] ; async def index(self, fragment): pass` — verify `_Impl().retrieve("hello", mock_state, "narrator")` returns `[]` and `budget_tokens=200` is the default via `inspect.signature`.

**AC5: index() is async.**
Test: `import inspect; assert inspect.iscoroutinefunction(_Impl.index)` passes.

**AC6: Package is importable from top-level path.**
Test: `from sidequest.lore.models import LoreFragment; from sidequest.lore.retriever import LoreRetriever` — both import cleanly from a fresh interpreter.

## Assumptions

- `GameState` is imported under `TYPE_CHECKING` guard to avoid circular imports — the same pattern used in `sidequest/genre/models.py` line 14
- `LoreFragment` does not need Pydantic validation; a plain `@dataclass` is sufficient and keeps the dependency chain minimal
- The `metadata` dict is untyped (`dict`) — per-retriever conventions are documented but not enforced at the model level
- This story is a prerequisite for 53-2, 53-3, 53-4, and 53-5; it must be merged first
