"""Tests for LoreStore — Story 53-3.

SQLite-vec lore store: schema, connection, insert, search operations.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Schema creates cleanly on a fresh database
  AC2: insert() stores a fragment and its embedding
  AC3: search() returns the nearest fragment
  AC4: search() respects top_k
  AC5: search() respects threshold
  AC6: insert() is an upsert — re-inserting updates content
  AC7: Context manager closes the connection
  AC8: DB is created in the specified path

Rules coverage:
  R7: Resource leaks — sqlite3.connect() without context manager
  R9: Async/await — blocking calls inside async functions
  R5: Path handling — pathlib usage
  R3: Type annotations at boundaries
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from sidequest.lore.models import LoreFragment
from sidequest.lore.store import LoreStore

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EMBEDDING_DIM = 384


def _zero_embedding() -> list[float]:
    """Return a 384-dim zero vector."""
    return [0.0] * EMBEDDING_DIM


def _unit_embedding(index: int) -> list[float]:
    """Return a 384-dim vector with 1.0 at the given index, 0.0 elsewhere."""
    vec = [0.0] * EMBEDDING_DIM
    vec[index] = 1.0
    return vec


def _make_fragment(
    id: str = "frag-1",
    source: str = "genre_pack",
    content: str = "The ancient forest whispers secrets.",
    token_estimate: int = 10,
    metadata: dict | None = None,
) -> LoreFragment:
    """Create a LoreFragment for testing."""
    return LoreFragment(
        id=id,
        source=source,
        content=content,
        token_estimate=token_estimate,
        metadata=metadata or {},
    )


# ===========================================================================
# AC1: Schema creates cleanly on a fresh database
# ===========================================================================


class TestSchemaCreation:
    """AC1: Schema creates cleanly on a fresh database."""

    async def test_creates_db_file(self, tmp_path: Path) -> None:
        """Opening a LoreStore creates the database file on disk."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            assert db_path.exists()

    async def test_lore_fragments_table_exists(self, tmp_path: Path) -> None:
        """The relational lore_fragments table is created on open."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path):
            conn = sqlite3.connect(str(db_path))
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='lore_fragments'"
            )
            assert cursor.fetchone() is not None
            conn.close()

    async def test_lore_vec_virtual_table_exists(self, tmp_path: Path) -> None:
        """The vec0 virtual table for embeddings is created on open."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path):
            conn = sqlite3.connect(str(db_path))
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='lore_vec'"
            )
            assert cursor.fetchone() is not None
            conn.close()

    async def test_wal_mode_enabled(self, tmp_path: Path) -> None:
        """WAL journal mode is activated for concurrent read access."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path):
            conn = sqlite3.connect(str(db_path))
            result = conn.execute("PRAGMA journal_mode").fetchone()
            assert result[0] == "wal"
            conn.close()

    async def test_schema_columns_correct(self, tmp_path: Path) -> None:
        """lore_fragments table has all required columns."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path):
            conn = sqlite3.connect(str(db_path))
            cursor = conn.execute("PRAGMA table_info(lore_fragments)")
            columns = {row[1] for row in cursor.fetchall()}
            expected = {"id", "source", "content", "metadata_json", "created_at", "token_estimate"}
            assert expected.issubset(columns), f"Missing columns: {expected - columns}"
            conn.close()

    async def test_idempotent_open(self, tmp_path: Path) -> None:
        """Opening the store twice on the same DB does not raise."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path):
            pass
        async with LoreStore(db_path):
            pass  # No exception = pass


# ===========================================================================
# AC2: insert() stores a fragment and its embedding
# ===========================================================================


class TestInsert:
    """AC2: insert() stores a fragment and its embedding."""

    async def test_insert_stores_in_lore_fragments(self, tmp_path: Path) -> None:
        """Inserted fragment appears in the relational table."""
        db_path = tmp_path / "lore.db"
        fragment = _make_fragment()
        async with LoreStore(db_path) as store:
            await store.insert(fragment, _zero_embedding())

            conn = sqlite3.connect(str(db_path))
            row = conn.execute(
                "SELECT id, content, source FROM lore_fragments WHERE id=?",
                (fragment.id,),
            ).fetchone()
            assert row is not None
            assert row[0] == fragment.id
            assert row[1] == fragment.content
            assert row[2] == fragment.source
            conn.close()

    async def test_insert_stores_in_lore_vec(self, tmp_path: Path) -> None:
        """Inserted fragment's embedding appears in the vec0 virtual table."""
        db_path = tmp_path / "lore.db"
        fragment = _make_fragment()
        async with LoreStore(db_path) as store:
            await store.insert(fragment, _zero_embedding())

            conn = sqlite3.connect(str(db_path))
            # sqlite-vec uses rowid or id lookup
            row = conn.execute(
                "SELECT rowid FROM lore_vec WHERE id=?",
                (fragment.id,),
            ).fetchone()
            assert row is not None
            conn.close()

    async def test_insert_stores_token_estimate(self, tmp_path: Path) -> None:
        """token_estimate is persisted in the relational table."""
        db_path = tmp_path / "lore.db"
        fragment = _make_fragment(token_estimate=42)
        async with LoreStore(db_path) as store:
            await store.insert(fragment, _zero_embedding())

            conn = sqlite3.connect(str(db_path))
            row = conn.execute(
                "SELECT token_estimate FROM lore_fragments WHERE id=?",
                (fragment.id,),
            ).fetchone()
            assert row[0] == 42
            conn.close()

    async def test_insert_stores_metadata_as_json(self, tmp_path: Path) -> None:
        """metadata dict is serialized as JSON in metadata_json column."""
        import json

        db_path = tmp_path / "lore.db"
        fragment = _make_fragment(metadata={"region": "northlands", "tier": 2})
        async with LoreStore(db_path) as store:
            await store.insert(fragment, _zero_embedding())

            conn = sqlite3.connect(str(db_path))
            row = conn.execute(
                "SELECT metadata_json FROM lore_fragments WHERE id=?",
                (fragment.id,),
            ).fetchone()
            parsed = json.loads(row[0])
            assert parsed["region"] == "northlands"
            assert parsed["tier"] == 2
            conn.close()

    async def test_insert_stores_created_at(self, tmp_path: Path) -> None:
        """created_at is an ISO-8601 UTC string."""
        from datetime import datetime

        db_path = tmp_path / "lore.db"
        fragment = _make_fragment()
        async with LoreStore(db_path) as store:
            await store.insert(fragment, _zero_embedding())

            conn = sqlite3.connect(str(db_path))
            row = conn.execute(
                "SELECT created_at FROM lore_fragments WHERE id=?",
                (fragment.id,),
            ).fetchone()
            # Should parse as ISO-8601 without error
            dt = datetime.fromisoformat(row[0])
            assert isinstance(dt, datetime)
            conn.close()

    async def test_insert_wrong_embedding_dim_raises(self, tmp_path: Path) -> None:
        """Inserting an embedding with wrong dimensions raises ValueError."""
        db_path = tmp_path / "lore.db"
        fragment = _make_fragment()
        wrong_dim = [1.0] * 128  # Wrong: should be 384
        async with LoreStore(db_path) as store:
            with pytest.raises((ValueError, Exception)):
                await store.insert(fragment, wrong_dim)


# ===========================================================================
# AC3: search() returns the nearest fragment
# ===========================================================================


class TestSearch:
    """AC3: search() returns the nearest fragment by vector similarity."""

    async def test_search_returns_closest_match(self, tmp_path: Path) -> None:
        """Search with a query returns the closest fragment first."""
        db_path = tmp_path / "lore.db"
        frag_a = _make_fragment(id="frag-a", content="Fire magic burns bright")
        frag_b = _make_fragment(id="frag-b", content="Water flows through all")

        async with LoreStore(db_path) as store:
            await store.insert(frag_a, _unit_embedding(0))
            await store.insert(frag_b, _unit_embedding(1))

            results = await store.search(_unit_embedding(0), top_k=2)
            assert len(results) >= 1
            top_fragment, top_score = results[0]
            assert top_fragment.id == "frag-a"

    async def test_search_returns_tuple_of_fragment_and_score(self, tmp_path: Path) -> None:
        """Each search result is a (LoreFragment, float) tuple."""
        db_path = tmp_path / "lore.db"
        frag = _make_fragment()
        async with LoreStore(db_path) as store:
            await store.insert(frag, _unit_embedding(0))
            results = await store.search(_unit_embedding(0), top_k=1)
            assert len(results) == 1
            fragment, score = results[0]
            assert isinstance(fragment, LoreFragment)
            assert isinstance(score, float)

    async def test_search_scores_descending(self, tmp_path: Path) -> None:
        """Results are ordered by descending similarity score."""
        db_path = tmp_path / "lore.db"
        frags = [
            _make_fragment(id=f"frag-{i}", content=f"Content {i}")
            for i in range(5)
        ]
        async with LoreStore(db_path) as store:
            for i, frag in enumerate(frags):
                await store.insert(frag, _unit_embedding(i))

            results = await store.search(_unit_embedding(0), top_k=5)
            scores = [score for _, score in results]
            assert scores == sorted(scores, reverse=True)

    async def test_search_empty_store_returns_empty(self, tmp_path: Path) -> None:
        """Searching an empty store returns an empty list."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            results = await store.search(_unit_embedding(0), top_k=5)
            assert results == []

    async def test_search_reconstructs_fragment_fields(self, tmp_path: Path) -> None:
        """Returned LoreFragment has all original fields populated."""
        db_path = tmp_path / "lore.db"
        original = _make_fragment(
            id="rich-frag",
            source="lore_established",
            content="The old king fell in battle.",
            token_estimate=15,
            metadata={"era": "third_age"},
        )
        async with LoreStore(db_path) as store:
            await store.insert(original, _unit_embedding(0))
            results = await store.search(_unit_embedding(0), top_k=1)
            retrieved, _ = results[0]
            assert retrieved.id == original.id
            assert retrieved.source == original.source
            assert retrieved.content == original.content
            assert retrieved.token_estimate == original.token_estimate
            assert retrieved.metadata == original.metadata


# ===========================================================================
# AC4: search() respects top_k
# ===========================================================================


class TestSearchTopK:
    """AC4: search() respects the top_k limit."""

    async def test_top_k_limits_results(self, tmp_path: Path) -> None:
        """Requesting top_k=3 returns at most 3 results."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            for i in range(10):
                frag = _make_fragment(id=f"frag-{i}", content=f"Fragment {i}")
                await store.insert(frag, _unit_embedding(i % EMBEDDING_DIM))

            results = await store.search(_unit_embedding(0), top_k=3)
            assert len(results) == 3

    async def test_top_k_returns_fewer_if_store_small(self, tmp_path: Path) -> None:
        """If fewer fragments exist than top_k, return all available."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            frag = _make_fragment()
            await store.insert(frag, _unit_embedding(0))
            results = await store.search(_unit_embedding(0), top_k=10)
            assert len(results) == 1

    async def test_top_k_default_is_five(self, tmp_path: Path) -> None:
        """Default top_k is 5 when not specified."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            for i in range(10):
                frag = _make_fragment(id=f"frag-{i}", content=f"Fragment {i}")
                await store.insert(frag, _unit_embedding(i % EMBEDDING_DIM))

            results = await store.search(_unit_embedding(0))
            assert len(results) == 5


# ===========================================================================
# AC5: search() respects threshold
# ===========================================================================


class TestSearchThreshold:
    """AC5: search() filters results below similarity threshold."""

    async def test_threshold_filters_low_similarity(self, tmp_path: Path) -> None:
        """Fragments with similarity below threshold are excluded."""
        db_path = tmp_path / "lore.db"
        # Orthogonal embedding — cosine similarity ≈ 0.0
        frag = _make_fragment(id="orthogonal", content="Unrelated content")
        async with LoreStore(db_path) as store:
            await store.insert(frag, _unit_embedding(1))
            results = await store.search(_unit_embedding(0), top_k=5, threshold=0.5)
            assert len(results) == 0

    async def test_threshold_zero_returns_all(self, tmp_path: Path) -> None:
        """threshold=0.0 returns all results regardless of similarity."""
        db_path = tmp_path / "lore.db"
        frag = _make_fragment(id="orthogonal", content="Unrelated content")
        async with LoreStore(db_path) as store:
            await store.insert(frag, _unit_embedding(1))
            results = await store.search(_unit_embedding(0), top_k=5, threshold=0.0)
            assert len(results) >= 1

    async def test_threshold_keeps_high_similarity(self, tmp_path: Path) -> None:
        """Fragments with high similarity pass the threshold filter."""
        db_path = tmp_path / "lore.db"
        frag = _make_fragment(id="exact-match", content="Exact match content")
        async with LoreStore(db_path) as store:
            await store.insert(frag, _unit_embedding(0))
            results = await store.search(_unit_embedding(0), top_k=5, threshold=0.5)
            assert len(results) == 1
            assert results[0][0].id == "exact-match"


# ===========================================================================
# AC6: insert() is an upsert — re-inserting updates content
# ===========================================================================


class TestUpsert:
    """AC6: insert() performs upsert — duplicate id updates, doesn't duplicate."""

    async def test_upsert_updates_content(self, tmp_path: Path) -> None:
        """Re-inserting with the same id updates content."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            original = _make_fragment(id="frag-1", content="original text")
            await store.insert(original, _unit_embedding(0))

            updated = _make_fragment(id="frag-1", content="updated text")
            await store.insert(updated, _unit_embedding(0))

            results = await store.search(_unit_embedding(0), top_k=1)
            assert results[0][0].content == "updated text"

    async def test_upsert_does_not_duplicate(self, tmp_path: Path) -> None:
        """Re-inserting with the same id does not create a second row."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            frag = _make_fragment(id="frag-1", content="original")
            await store.insert(frag, _unit_embedding(0))
            await store.insert(frag, _unit_embedding(0))

            conn = sqlite3.connect(str(db_path))
            count = conn.execute(
                "SELECT count(*) FROM lore_fragments WHERE id='frag-1'"
            ).fetchone()[0]
            assert count == 1
            conn.close()

    async def test_upsert_updates_embedding(self, tmp_path: Path) -> None:
        """Re-inserting updates the embedding in the vec table."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            frag = _make_fragment(id="frag-1", content="content")
            await store.insert(frag, _unit_embedding(0))
            await store.insert(frag, _unit_embedding(1))

            # Search with new embedding should find the fragment
            results = await store.search(_unit_embedding(1), top_k=1)
            assert results[0][0].id == "frag-1"

    async def test_upsert_updates_metadata(self, tmp_path: Path) -> None:
        """Re-inserting updates metadata_json."""
        import json

        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            frag_v1 = _make_fragment(id="frag-1", metadata={"version": 1})
            await store.insert(frag_v1, _unit_embedding(0))

            frag_v2 = _make_fragment(id="frag-1", metadata={"version": 2})
            await store.insert(frag_v2, _unit_embedding(0))

            conn = sqlite3.connect(str(db_path))
            row = conn.execute(
                "SELECT metadata_json FROM lore_fragments WHERE id='frag-1'"
            ).fetchone()
            parsed = json.loads(row[0])
            assert parsed["version"] == 2
            conn.close()


# ===========================================================================
# AC7: Context manager closes the connection
# ===========================================================================


class TestContextManager:
    """AC7: Async context manager properly opens and closes."""

    async def test_context_manager_opens_and_closes(self, tmp_path: Path) -> None:
        """async with LoreStore() opens then closes without error."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            assert store is not None
        # After exiting, DB file should still exist
        assert db_path.exists()

    async def test_explicit_open_close(self, tmp_path: Path) -> None:
        """Manual open() / close() cycle works."""
        db_path = tmp_path / "lore.db"
        store = LoreStore(db_path)
        await store.open()
        await store.close()
        assert db_path.exists()

    async def test_double_close_does_not_raise(self, tmp_path: Path) -> None:
        """Calling close() twice does not raise."""
        db_path = tmp_path / "lore.db"
        store = LoreStore(db_path)
        await store.open()
        await store.close()
        await store.close()  # Should not raise

    async def test_context_manager_returns_self(self, tmp_path: Path) -> None:
        """__aenter__ returns the LoreStore instance."""
        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            assert isinstance(store, LoreStore)


# ===========================================================================
# AC8: DB is created in the specified path
# ===========================================================================


class TestPathHandling:
    """AC8: DB path handling and validation."""

    async def test_db_created_at_specified_path(self, tmp_path: Path) -> None:
        """The DB file is created exactly at the path given."""
        db_path = tmp_path / "custom" / "location" / "lore.db"
        db_path.parent.mkdir(parents=True)
        async with LoreStore(db_path):
            assert db_path.exists()

    async def test_missing_parent_dir_raises(self, tmp_path: Path) -> None:
        """If the parent directory does not exist, opening raises."""
        db_path = tmp_path / "nonexistent" / "subdir" / "lore.db"
        with pytest.raises((FileNotFoundError, OSError)):
            async with LoreStore(db_path):
                pass

    async def test_accepts_pathlib_path(self, tmp_path: Path) -> None:
        """Constructor accepts pathlib.Path objects."""
        db_path = tmp_path / "lore.db"
        store = LoreStore(db_path)
        assert store is not None

    async def test_accepts_string_path(self, tmp_path: Path) -> None:
        """Constructor accepts string paths and converts internally."""
        db_path = str(tmp_path / "lore.db")
        store = LoreStore(db_path)
        assert store is not None


# ===========================================================================
# Rules-driven tests: Python review checklist coverage
# ===========================================================================


class TestAsyncSafety:
    """R9: Verify async operations don't block the event loop."""

    async def test_insert_is_async(self, tmp_path: Path) -> None:
        """insert() is a coroutine, not a blocking call."""
        import asyncio
        import inspect

        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            coro = store.insert(_make_fragment(), _zero_embedding())
            assert inspect.isawaitable(coro)
            await coro

    async def test_search_is_async(self, tmp_path: Path) -> None:
        """search() is a coroutine, not a blocking call."""
        import inspect

        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            coro = store.search(_zero_embedding())
            assert inspect.isawaitable(coro)
            await coro

    async def test_concurrent_searches(self, tmp_path: Path) -> None:
        """Multiple searches can run concurrently without deadlock."""
        import asyncio

        db_path = tmp_path / "lore.db"
        async with LoreStore(db_path) as store:
            frag = _make_fragment()
            await store.insert(frag, _unit_embedding(0))

            # Run 5 concurrent searches — should not deadlock or error
            tasks = [
                store.search(_unit_embedding(0), top_k=1)
                for _ in range(5)
            ]
            results = await asyncio.gather(*tasks)
            assert all(len(r) == 1 for r in results)


class TestTypeAnnotations:
    """R3: Type annotations at module boundaries."""

    def test_init_accepts_path(self) -> None:
        """LoreStore.__init__ has a type-annotated db_path parameter."""
        import inspect

        sig = inspect.signature(LoreStore.__init__)
        param = sig.parameters.get("db_path")
        assert param is not None
        assert param.annotation != inspect.Parameter.empty

    def test_search_has_return_annotation(self) -> None:
        """search() has a return type annotation."""
        import inspect

        sig = inspect.signature(LoreStore.search)
        assert sig.return_annotation != inspect.Signature.empty

    def test_insert_has_return_annotation(self) -> None:
        """insert() has a return type annotation."""
        import inspect

        sig = inspect.signature(LoreStore.insert)
        assert sig.return_annotation != inspect.Signature.empty


class TestResourceCleanup:
    """R7: Ensure no resource leaks."""

    async def test_operations_after_close_raise(self, tmp_path: Path) -> None:
        """Using the store after close raises an appropriate error."""
        db_path = tmp_path / "lore.db"
        store = LoreStore(db_path)
        await store.open()
        await store.close()

        with pytest.raises(Exception):
            await store.insert(_make_fragment(), _zero_embedding())
