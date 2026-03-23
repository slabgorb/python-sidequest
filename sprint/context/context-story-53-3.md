---
parent: context-epic-53.md
workflow: tdd
---
# Story 53-3: SQLite-vec lore store — schema, connection, insert, search

## Business Context

The embedding-based retriever (53-4) needs a persistent vector store that survives game sessions and supports nearest-neighbor search over lore fragment embeddings. This story builds that store: a SQLite-vec database alongside the game's existing `state.json` save file.

SQLite-vec was chosen because it requires no external service, runs fully embedded in the process, and integrates naturally with the existing save-directory pattern already established by `sidequest/game/persistence.py`. A game session's lore embeddings live in the same directory as its save state — they travel together, can be backed up together, and are cleaned up together.

This story delivers the raw storage layer: schema creation, connection management, insert, and nearest-neighbor search. It does not embed anything (that is 53-4) — it only stores and retrieves pre-computed vectors.

## Technical Guardrails

- **Create:** `sidequest/lore/store.py` — `LoreStore` class
- **Depends on:** `LoreFragment` from 53-1 (`sidequest/lore/models.py`)
- **DB path convention:** `{save_dir}/lore.db` — alongside `state.json`. The save directory is determined by `sidequest/game/persistence.py`; the store accepts the path as a constructor argument

**SQLite-vec schema (two tables):**

```sql
-- Relational metadata table
CREATE TABLE IF NOT EXISTS lore_fragments (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    content TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    token_estimate INTEGER NOT NULL DEFAULT 0
);

-- Virtual table for vector similarity search
CREATE VIRTUAL TABLE IF NOT EXISTS lore_vec USING vec0(
    id TEXT PRIMARY KEY,
    embedding FLOAT[384]
);
```

- Use `sqlite-vec` Python package (`import sqlite_vec`) and `sqlite3` stdlib
- Load the sqlite-vec extension via `sqlite_vec.load(conn)` after connection open
- WAL mode: `conn.execute("PRAGMA journal_mode=WAL")` immediately after opening — required for concurrent read access from multiple agent coroutines
- `created_at` is ISO-8601 UTC string: `datetime.utcnow().isoformat()`

**LoreStore API:**
```python
class LoreStore:
    def __init__(self, db_path: Path) -> None: ...
    async def open(self) -> None: ...
    async def close(self) -> None: ...
    async def insert(self, fragment: LoreFragment, embedding: list[float]) -> None: ...
    async def search(self, query_embedding: list[float], top_k: int = 5, threshold: float = 0.0) -> list[tuple[LoreFragment, float]]: ...
    async def __aenter__(self) -> LoreStore: ...
    async def __aexit__(self, *args) -> None: ...
```

- `open()` creates the DB file if absent, runs `CREATE TABLE IF NOT EXISTS` DDL, enables WAL mode
- `close()` commits and closes the connection
- Context manager support (`async with LoreStore(path) as store:`) — preferred usage pattern
- `insert()` is an upsert on `id` — inserting a fragment that already exists updates its embedding and content (handles re-indexing after lore edits)
- `search()` returns `list[tuple[LoreFragment, float]]` — each tuple is `(fragment, similarity_score)`. Filter out results where `similarity_score < threshold`. Results are ordered by descending similarity.
- `search()` uses sqlite-vec's `knn_search` or `vec_distance_cosine` — check sqlite-vec docs for the correct query form for cosine similarity with `vec0` virtual tables
- The sqlite3 connection runs in a thread executor to avoid blocking the asyncio event loop: `await asyncio.get_event_loop().run_in_executor(None, self._sync_insert, ...)` — use sync helper methods internally

**Do not touch:**
- `sidequest/game/persistence.py` — do not modify save/load logic; only accept the path as a parameter
- `sidequest/game/state.py` — `GameState` is not modified
- `sidequest/lore/retriever.py` — the ABC is not modified
- Any agent files

## Scope Boundaries

**In scope:**
- `sidequest/lore/store.py` with `LoreStore` class
- SQLite-vec schema creation (`lore_fragments` + `lore_vec` virtual table)
- WAL mode configuration
- `open()` / `close()` connection management
- Async context manager support
- `insert()` with upsert semantics
- `search()` with top-k and similarity threshold filtering
- Unit tests using a temp-directory DB path (`tmp_path` pytest fixture)

**Out of scope:**
- Embedding computation (53-4) — `insert()` accepts a pre-computed `list[float]`
- `LoreRetriever` ABC implementation (53-4)
- Chunking (53-5)
- Any integration with the orchestrator or prompt composer
- Migration of existing lore data — the store starts empty; indexing happens at session start in 53-4

## AC Context

**AC1: Schema creates cleanly on a fresh database.**
Test: `async with LoreStore(tmp_path / "lore.db") as store:` — no exception. Verify via `sqlite3` that `lore_fragments` and `lore_vec` tables exist. Verify WAL mode is active (`PRAGMA journal_mode` returns `'wal'`).

**AC2: insert() stores a fragment and its embedding.**
Test: Insert a `LoreFragment` with a 384-dim zero vector. Query `SELECT id, content FROM lore_fragments WHERE id=?` — verify row exists with matching content. Verify `lore_vec` also has the row (query `SELECT id FROM lore_vec WHERE id=?`).

**AC3: search() returns the nearest fragment.**
Test: Insert two fragments with embeddings `[1.0, 0.0, ...]` and `[0.0, 1.0, ...]` (384 dims). Search with query `[1.0, 0.0, ...]` — verify the first fragment is ranked higher than the second. Similarity scores are in descending order.

**AC4: search() respects top_k.**
Test: Insert 10 fragments with random embeddings. `store.search(query, top_k=3)` returns exactly 3 results.

**AC5: search() respects threshold.**
Test: Insert one fragment with embedding orthogonal to the query (similarity ≈ 0.0). `store.search(query, top_k=5, threshold=0.5)` returns 0 results. Same search with `threshold=0.0` returns the fragment.

**AC6: insert() is an upsert — re-inserting updates content.**
Test: Insert fragment with `id="frag-1"`, `content="original"`. Insert again with same `id` but `content="updated"`. `search()` returns the updated content; `SELECT count(*) FROM lore_fragments WHERE id='frag-1'` returns 1 (not 2).

**AC7: Context manager closes the connection.**
Test: `store = LoreStore(path); await store.open(); await store.close()`. Attempt a second `await store.close()` — should not raise. The DB file exists on disk after close.

**AC8: DB is created in the specified path.**
Test: `LoreStore(tmp_path / "subdir" / "lore.db")` — raises if parent directory does not exist (caller must create it), OR auto-creates parent directories. Document which behavior is implemented.

## Assumptions

- `sqlite-vec` is added to `pyproject.toml` dependencies before this story begins
- The embedding dimension is fixed at 384 (matches `all-MiniLM-L6-v2` from 53-4). The `FLOAT[384]` schema is not parameterized.
- sqlite3 blocking I/O is offloaded to a thread executor; tests can use `asyncio.run()` or `pytest-asyncio`
- The store does not manage the save directory itself — the caller passes the path. This mirrors how `sidequest/game/persistence.py` operates.
- 53-1 is merged before this story begins; 53-3 can be developed in parallel with 53-2
