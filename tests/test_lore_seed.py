"""Tests for lore.seed — genre pack lore extraction and database seeding."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.lore.models import LoreFragment
from sidequest.lore.seed import collect_genre_pack_lore, seed_lore_db
from sidequest.lore.store import EMBEDDING_DIM

GENRE_PACK_DIR = Path("genre_packs/elemental_harmony")


class TestCollectGenrePackLore:
    """Test fragment collection from the elemental_harmony genre pack."""

    def test_collects_expected_fragment_count(self):
        """Should collect approximately 197 fragments from elemental_harmony."""
        fragments = collect_genre_pack_lore(GENRE_PACK_DIR)
        # Story target is ~197; actual count depends on genre pack content
        assert len(fragments) >= 190, f"Expected ~197 fragments, got {len(fragments)}"
        assert len(fragments) <= 210, f"Too many fragments: {len(fragments)}"

    def test_all_fragments_are_lore_fragments(self):
        fragments = collect_genre_pack_lore(GENRE_PACK_DIR)
        for f in fragments:
            assert isinstance(f, LoreFragment)

    def test_fragment_ids_are_unique(self):
        fragments = collect_genre_pack_lore(GENRE_PACK_DIR)
        ids = [f.id for f in fragments]
        assert len(ids) == len(set(ids)), "Fragment IDs must be unique"

    def test_fragment_sources_are_valid(self):
        fragments = collect_genre_pack_lore(GENRE_PACK_DIR)
        for f in fragments:
            assert f.source in ("genre_pack", "lore_established"), f"Invalid source: {f.source}"

    def test_all_fragments_have_content(self):
        fragments = collect_genre_pack_lore(GENRE_PACK_DIR)
        for f in fragments:
            assert f.content.strip(), f"Fragment {f.id} has empty content"

    def test_all_fragments_have_token_estimates(self):
        fragments = collect_genre_pack_lore(GENRE_PACK_DIR)
        for f in fragments:
            assert f.token_estimate >= 1, f"Fragment {f.id} has bad token estimate"

    def test_contains_genre_pack_lore(self):
        fragments = collect_genre_pack_lore(GENRE_PACK_DIR)
        sources = {f.source for f in fragments}
        assert "genre_pack" in sources

    def test_contains_lore_established(self):
        """Chapter lore entries should be sourced as lore_established."""
        fragments = collect_genre_pack_lore(GENRE_PACK_DIR)
        sources = {f.source for f in fragments}
        assert "lore_established" in sources

    def test_includes_both_worlds(self):
        fragments = collect_genre_pack_lore(GENRE_PACK_DIR)
        worlds = {f.metadata.get("world") for f in fragments if f.metadata.get("world")}
        assert "burning_peace" in worlds
        assert "shattered_accord" in worlds

    def test_includes_all_content_types(self):
        fragments = collect_genre_pack_lore(GENRE_PACK_DIR)
        fields = {f.metadata.get("field") for f in fragments}
        expected = {
            "history", "cosmology", "geography", "faction",
            "legend", "faction_grudge", "lost_art", "monument", "terrain_scar",
            "region", "route", "archetype", "landmark",
            "chapter_lore", "npc", "point_of_interest",
        }
        for field in expected:
            assert field in fields, f"Missing field type: {field}"

    def test_empty_directory_returns_empty(self, tmp_path):
        fragments = collect_genre_pack_lore(tmp_path)
        assert fragments == []


class TestSeedLoreDb:
    """Test the full seeding pipeline with mock embeddings."""

    @pytest.fixture
    def mock_sentence_transformer(self):
        """Mock SentenceTransformer to avoid downloading the model in tests."""
        import numpy as np

        mock_model = MagicMock()
        # Return random 384-dim embeddings
        mock_model.encode = MagicMock(
            side_effect=lambda texts, **kwargs: np.random.rand(len(texts), EMBEDDING_DIM).astype(np.float32)
        )
        return mock_model

    def test_seed_creates_db_and_stores_fragments(self, tmp_path, mock_sentence_transformer):
        db_path = tmp_path / "lore.db"

        with patch("sidequest.lore.seed.SentenceTransformer", return_value=mock_sentence_transformer, create=True):
            # Patch the import inside seed_lore_db
            import sidequest.lore.seed as seed_module
            original_fn = seed_module.seed_lore_db

            async def patched_seed(genre_pack_dir, db_path, model_name="test"):
                # Import and patch sentence_transformers
                import importlib
                st_mock = MagicMock()
                st_mock.SentenceTransformer = MagicMock(return_value=mock_sentence_transformer)
                import sys
                sys.modules["sentence_transformers"] = st_mock
                try:
                    return await original_fn(genre_pack_dir, db_path, model_name)
                finally:
                    del sys.modules["sentence_transformers"]

            count = asyncio.run(patched_seed(GENRE_PACK_DIR, db_path))

        assert count >= 190
        assert db_path.exists()

    def test_seed_validates_retrieval(self, tmp_path, mock_sentence_transformer):
        """After seeding, fragments should be retrievable from the store."""
        import numpy as np

        db_path = tmp_path / "lore.db"

        # Seed with mock embeddings
        import sys
        st_mock = MagicMock()
        st_mock.SentenceTransformer = MagicMock(return_value=mock_sentence_transformer)
        sys.modules["sentence_transformers"] = st_mock
        try:
            count = asyncio.run(seed_lore_db(GENRE_PACK_DIR, db_path))
        finally:
            del sys.modules["sentence_transformers"]

        assert count >= 190

        # Verify fragments are in the store
        from sidequest.lore.store import LoreStore

        async def verify():
            async with LoreStore(db_path) as store:
                # Search with a random embedding — should return results
                query_emb = np.random.rand(EMBEDDING_DIM).tolist()
                results = await store.search(query_emb, top_k=10, threshold=0.0)
                return results

        results = asyncio.run(verify())
        assert len(results) > 0, "Seeded store should return search results"
