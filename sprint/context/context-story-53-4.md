---
parent: context-epic-53.md
workflow: tdd
---
# Story 53-4: EmbeddingLoreRetriever — sentence-transformers + SQLite-vec search

## Business Context

This is the V2 retriever described in `docs/adr-rag-lore-retrieval.md` (Option B: Embedding-Based Retrieval). It replaces the blunt static dump with semantic nearest-neighbor search: lore fragments are embedded at index time using a local sentence-transformer model, and each turn's player input + location context is embedded and searched against the store.

The payoff: fragments that are semantically related to the current scene surface automatically, without manual tagging. A player asking about "the old war" retrieves the Sundering fragment even though the word "sundering" never appeared. Factions surface when their names or domains are implicitly referenced.

The ADR's token budget analysis (`docs/adr-rag-lore-retrieval.md`, Token Budget Analysis) shows the typical case saves 50 tokens per agent per turn. More important: the retrieved lore lands in a higher-quality attention position because it competes with less irrelevant content.

The model (`all-MiniLM-L6-v2`) runs locally — no API key, no latency spike, no per-token cost. It is a 22MB model that fits in memory with negligible overhead on the M3 Max hardware.

## Technical Guardrails

- **Create:** `sidequest/lore/embedding_retriever.py` — `EmbeddingLoreRetriever` class
- **Depends on:** `LoreFragment`, `LoreRetriever` (53-1), `LoreStore` (53-3)
- **Model:** `sentence-transformers` package, model `all-MiniLM-L6-v2`, 384-dim output
- **Add to pyproject.toml:** `sentence-transformers` (if not already added for 53-3)

**Constructor:**
```python
class EmbeddingLoreRetriever(LoreRetriever):
    def __init__(self, store: LoreStore, top_k: int = 5, threshold: float = 0.3) -> None:
        self._store = store
        self._top_k = top_k
        self._threshold = threshold
        self._model = SentenceTransformer("all-MiniLM-L6-v2")
```

- Load the model in `__init__` — it is cached by sentence-transformers after first load. Do not reload per-call.
- Model loading is synchronous and blocks briefly (~100ms on first call, ~0ms thereafter due to caching)

**retrieve() implementation:**
```python
def retrieve(
    self,
    player_input: str,
    game_state: GameState,
    agent_name: str,
    budget_tokens: int = 200,
) -> list[LoreFragment]:
```
1. Build query text: `f"{player_input} {game_state.location}"` — location context improves geographic and faction retrieval
2. Embed query: `embedding = self._model.encode(query_text).tolist()`
3. Search store: `results = await self._store.search(embedding, top_k=self._top_k, threshold=self._threshold)`
4. Apply budget: iterate results in descending similarity order, accumulate `token_estimate`, stop when adding the next fragment would exceed `budget_tokens`
5. Return the selected `LoreFragment` list (without the similarity scores)

**Note:** `retrieve()` is defined as synchronous in the `LoreRetriever` ABC (53-1). However, it calls `self._store.search()` which is `async`. Use `asyncio.get_event_loop().run_until_complete()` or restructure with `asyncio.run()` if called from a sync context. Preferred: make `retrieve()` `async` if the ABC allows it, or use `asyncio.new_event_loop().run_until_complete()`. Document the decision in a code comment.

**index() implementation:**
```python
async def index(self, fragment: LoreFragment) -> None:
    embedding = self._model.encode(fragment.content).tolist()
    await self._store.insert(fragment, embedding)
```

**Query text construction:**
- `game_state.location` is the player's current location string. Check `sidequest/game/state.py` for the exact attribute name.
- If `game_state.location` is empty or None, fall back to `player_input` alone
- Do not include agent_name in the query — it does not improve retrieval and adds noise

**Budget enforcement (from ADR, Token Budget Analysis):**
- Default `budget_tokens=200` per the ADR
- Token estimate is on each `LoreFragment.token_estimate` (set by the chunker in 53-5 or by `StaticLoreRetriever` heuristic in 53-2)
- Never return zero fragments if any fragment is under budget — always include at least one result if any matches exceed the threshold

**Do not touch:**
- `sidequest/lore/store.py` — consume the API as defined in 53-3
- `sidequest/genre/lore.py` — not modified
- `sidequest/orchestrator.py` — no wiring in this story
- `sidequest/prompt_composer.py` — no wiring in this story

## Scope Boundaries

**In scope:**
- `sidequest/lore/embedding_retriever.py` with `EmbeddingLoreRetriever`
- Query text construction from `player_input + game_state.location`
- Synchronous `retrieve()` that calls async store search (document the bridge pattern used)
- `index()` that embeds content and inserts into store
- Budget enforcement: accumulate `token_estimate`, stop at `budget_tokens`
- Unit tests: mock the `SentenceTransformer` model and `LoreStore` to avoid I/O in unit tests; integration test with real model optional but not required for CI

**Out of scope:**
- Wiring into `GamePromptComposer` or `orchestrator.py`
- Keyword/tag scoring (that is a separate `KeywordLoreRetriever` if ever implemented)
- Chunking (53-5)
- Fine-tuning or replacing the embedding model
- Any UI or logging changes

## AC Context

**AC1: EmbeddingLoreRetriever implements LoreRetriever.**
Test: `from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever; assert issubclass(EmbeddingLoreRetriever, LoreRetriever)`. Instantiate with a mocked `LoreStore` — no error.

**AC2: retrieve() builds query from player_input + location.**
Test: Mock `self._model.encode` to capture the query string. Call `retriever.retrieve("I look for the tavern", mock_state_with_location="heartland", "narrator")`. Verify `encode` was called with `"I look for the tavern heartland"` (or equivalent concatenation).

**AC3: retrieve() applies budget cutoff.**
Test: Mock store to return 5 fragments, each with `token_estimate=60`. With `budget_tokens=200`, verify only 3 fragments are returned (3 * 60 = 180 ≤ 200; 4 * 60 = 240 > 200).

**AC4: retrieve() always returns at least one fragment when results exceed threshold.**
Test: Mock store to return one fragment with `token_estimate=500` and `budget_tokens=50`. Verify the fragment IS returned despite exceeding budget — the "at least one" rule overrides the budget floor.

**AC5: index() embeds content and stores it.**
Test: Mock `self._model.encode` to return a fixed 384-dim vector. Mock `self._store.insert`. Call `await retriever.index(fragment)`. Verify `encode` was called with `fragment.content` and `insert` was called with `(fragment, <the_vector>)`.

**AC6: retrieve() returns LoreFragment list (not tuples).**
Test: `results = retriever.retrieve(...)` — verify each element is a `LoreFragment` instance, not a `(LoreFragment, float)` tuple. The similarity score is stripped before returning.

**AC7: retrieve() returns empty list when no fragments exceed threshold.**
Test: Mock store to return `[]` (no results above threshold). `retriever.retrieve(...)` returns `[]` without error.

**AC8: Model is loaded once, not per-call.**
Test: Call `retrieve()` three times. Verify `SentenceTransformer.__init__` (or `load`) was called exactly once (mock or monkeypatch the constructor).

## Assumptions

- `sentence-transformers` is a pure-Python package that runs on CPU without GPU; acceptable latency on M3 Max
- `all-MiniLM-L6-v2` model files are downloaded on first use to `~/.cache/torch/sentence_transformers/` — this is an acceptable one-time network call during development; CI tests mock the model
- `game_state.location` is a `str` attribute on `GameState` — verify the exact attribute name in `sidequest/game/state.py` before implementation
- The async/sync bridge in `retrieve()` is acceptable given that the orchestrator already manages its own event loop; document the bridge pattern chosen
- 53-1 and 53-3 are merged before this story begins
