"""Tests for EmbeddingLoreRetriever — Story 53-4.

Sentence-transformers embedding + SQLite-vec search retriever.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: EmbeddingLoreRetriever implements LoreRetriever
  AC2: retrieve() builds query from player_input + location
  AC3: retrieve() applies budget cutoff
  AC4: retrieve() always returns ≥1 fragment when results exceed threshold
  AC5: index() embeds content and stores it
  AC6: retrieve() returns LoreFragment list (not tuples)
  AC7: retrieve() returns empty list when no fragments exceed threshold
  AC8: Model is loaded once, not per-call

Rules coverage:
  R3: Type annotations at boundaries
  R2: Mutable default arguments
  R4: Logging coverage on error paths
"""

from __future__ import annotations

import asyncio
import inspect
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest

from sidequest.lore.models import LoreFragment
from sidequest.lore.retriever import LoreRetriever


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_fragment(
    id: str,
    content: str = "test content",
    token_estimate: int = 50,
    source: str = "genre_pack",
) -> LoreFragment:
    """Create a LoreFragment for testing."""
    return LoreFragment(
        id=id,
        source=source,
        content=content,
        token_estimate=token_estimate,
        metadata={},
    )


def _fake_embedding(dim: int = 384) -> list[float]:
    """Return a fixed-length fake embedding vector."""
    return [0.1] * dim


def _mock_model():
    """Create a mock SentenceTransformer model."""
    model = MagicMock()
    model.encode.return_value = np.array(_fake_embedding())
    return model


def _mock_store():
    """Create a mock LoreStore with async methods."""
    store = MagicMock()
    store.search = AsyncMock(return_value=[])
    store.insert = AsyncMock()
    store.close = AsyncMock()
    return store


def _mock_game_state(location: str = "heartland"):
    """Create a mock GameState with a location attribute."""
    state = MagicMock()
    state.location = location
    return state


# ===========================================================================
# AC1: EmbeddingLoreRetriever implements LoreRetriever
# ===========================================================================


class TestAC1_ImplementsLoreRetriever:
    """AC1: EmbeddingLoreRetriever is a subclass of LoreRetriever."""

    def test_import(self):
        """EmbeddingLoreRetriever should be importable."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever  # noqa: F401

    def test_is_subclass_of_lore_retriever(self):
        """EmbeddingLoreRetriever must be a subclass of LoreRetriever ABC."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        assert issubclass(EmbeddingLoreRetriever, LoreRetriever)

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_instantiates_with_store(self, mock_st_class):
        """Can instantiate with a mocked LoreStore."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        store = _mock_store()
        retriever = EmbeddingLoreRetriever(store=store)
        assert isinstance(retriever, LoreRetriever)

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_accepts_top_k_parameter(self, mock_st_class):
        """Constructor accepts top_k parameter."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        retriever = EmbeddingLoreRetriever(store=_mock_store(), top_k=10)
        assert retriever._top_k == 10

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_accepts_threshold_parameter(self, mock_st_class):
        """Constructor accepts threshold parameter."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        retriever = EmbeddingLoreRetriever(store=_mock_store(), threshold=0.5)
        assert retriever._threshold == 0.5

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_default_top_k_is_5(self, mock_st_class):
        """Default top_k should be 5."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        retriever = EmbeddingLoreRetriever(store=_mock_store())
        assert retriever._top_k == 5

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_default_threshold_is_03(self, mock_st_class):
        """Default threshold should be 0.3."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        retriever = EmbeddingLoreRetriever(store=_mock_store())
        assert retriever._threshold == 0.3


# ===========================================================================
# AC2: retrieve() builds query from player_input + location
# ===========================================================================


class TestAC2_QueryConstruction:
    """AC2: retrieve() concatenates player_input and game_state.location."""

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_query_includes_player_input_and_location(self, mock_st_class):
        """Query text should be '{player_input} {location}'."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()
        retriever = EmbeddingLoreRetriever(store=store)

        state = _mock_game_state(location="heartland")
        retriever.retrieve("I look for the tavern", state, "narrator")

        model.encode.assert_called()
        query_arg = model.encode.call_args[0][0]
        assert "I look for the tavern" in query_arg
        assert "heartland" in query_arg

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_query_fallback_when_location_empty(self, mock_st_class):
        """When location is empty, query should be player_input alone."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()
        retriever = EmbeddingLoreRetriever(store=store)

        state = _mock_game_state(location="")
        retriever.retrieve("I look for the tavern", state, "narrator")

        query_arg = model.encode.call_args[0][0]
        assert query_arg.strip() == "I look for the tavern"

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_query_fallback_when_location_none(self, mock_st_class):
        """When location is None, query should be player_input alone."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()
        retriever = EmbeddingLoreRetriever(store=store)

        state = _mock_game_state(location="")
        state.location = None
        retriever.retrieve("search the ruins", state, "narrator")

        query_arg = model.encode.call_args[0][0]
        assert query_arg.strip() == "search the ruins"


# ===========================================================================
# AC3: retrieve() applies budget cutoff
# ===========================================================================


class TestAC3_BudgetCutoff:
    """AC3: retrieve() accumulates token_estimate and stops at budget_tokens."""

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_budget_limits_returned_fragments(self, mock_st_class):
        """With 5 fragments of 60 tokens each and budget=200, only 3 should return."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()

        # Store returns 5 fragments, each 60 tokens, in descending similarity
        fragments = [_make_fragment(f"frag-{i}", token_estimate=60) for i in range(5)]
        store.search = AsyncMock(
            return_value=[(f, 0.9 - i * 0.05) for i, f in enumerate(fragments)]
        )

        retriever = EmbeddingLoreRetriever(store=store)
        results = retriever.retrieve("test", _mock_game_state(), "narrator", budget_tokens=200)

        # 3 * 60 = 180 <= 200; 4 * 60 = 240 > 200
        assert len(results) == 3

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_budget_exactly_met(self, mock_st_class):
        """When budget is exactly met, include all fitting fragments."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()

        fragments = [_make_fragment(f"frag-{i}", token_estimate=50) for i in range(4)]
        store.search = AsyncMock(
            return_value=[(f, 0.9 - i * 0.05) for i, f in enumerate(fragments)]
        )

        retriever = EmbeddingLoreRetriever(store=store)
        results = retriever.retrieve("test", _mock_game_state(), "narrator", budget_tokens=200)

        # 4 * 50 = 200 <= 200 — all 4 should fit
        assert len(results) == 4

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_budget_with_varying_token_estimates(self, mock_st_class):
        """Budget enforcement with varying fragment sizes."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()

        # Fragments: 80, 70, 60, 50, 40 tokens
        fragments = [
            _make_fragment("f0", token_estimate=80),
            _make_fragment("f1", token_estimate=70),
            _make_fragment("f2", token_estimate=60),
            _make_fragment("f3", token_estimate=50),
            _make_fragment("f4", token_estimate=40),
        ]
        store.search = AsyncMock(
            return_value=[(f, 0.95 - i * 0.05) for i, f in enumerate(fragments)]
        )

        retriever = EmbeddingLoreRetriever(store=store)
        results = retriever.retrieve("test", _mock_game_state(), "narrator", budget_tokens=200)

        # 80 + 70 = 150 <= 200; 80 + 70 + 60 = 210 > 200
        assert len(results) == 2


# ===========================================================================
# AC4: retrieve() always returns ≥1 fragment when results exceed threshold
# ===========================================================================


class TestAC4_AtLeastOneFragment:
    """AC4: Even if the first fragment exceeds budget, still return it."""

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_single_oversized_fragment_still_returned(self, mock_st_class):
        """A single fragment with token_estimate=500, budget=50, must still be returned."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()

        oversized = _make_fragment("oversized", token_estimate=500)
        store.search = AsyncMock(return_value=[(oversized, 0.8)])

        retriever = EmbeddingLoreRetriever(store=store)
        results = retriever.retrieve("test", _mock_game_state(), "narrator", budget_tokens=50)

        assert len(results) == 1
        assert results[0].id == "oversized"

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_oversized_first_plus_normal_truncated(self, mock_st_class):
        """First fragment exceeds budget but is included; second is not."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()

        frag1 = _make_fragment("big", token_estimate=300)
        frag2 = _make_fragment("small", token_estimate=50)
        store.search = AsyncMock(return_value=[(frag1, 0.9), (frag2, 0.8)])

        retriever = EmbeddingLoreRetriever(store=store)
        results = retriever.retrieve("test", _mock_game_state(), "narrator", budget_tokens=100)

        # First fragment exceeds budget but is returned; second is not
        assert len(results) == 1
        assert results[0].id == "big"


# ===========================================================================
# AC5: index() embeds content and stores it
# ===========================================================================


class TestAC5_Index:
    """AC5: index() calls model.encode() on content and store.insert()."""

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_index_calls_encode_with_content(self, mock_st_class):
        """index() should embed the fragment content."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()
        retriever = EmbeddingLoreRetriever(store=store)

        fragment = _make_fragment("idx-1", content="The great war ended in darkness.")

        asyncio.get_event_loop().run_until_complete(retriever.index(fragment))

        model.encode.assert_called_once_with("The great war ended in darkness.")

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_index_calls_store_insert(self, mock_st_class):
        """index() should call store.insert() with the fragment and embedding."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        fake_vec = np.array(_fake_embedding())
        model.encode.return_value = fake_vec
        mock_st_class.return_value = model
        store = _mock_store()
        retriever = EmbeddingLoreRetriever(store=store)

        fragment = _make_fragment("idx-2", content="The sundering split the land.")

        asyncio.get_event_loop().run_until_complete(retriever.index(fragment))

        store.insert.assert_awaited_once()
        call_args = store.insert.call_args
        assert call_args[0][0] is fragment
        assert call_args[0][1] == fake_vec.tolist()

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_index_is_async(self, mock_st_class):
        """index() must be an async method."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        assert inspect.iscoroutinefunction(EmbeddingLoreRetriever.index)


# ===========================================================================
# AC6: retrieve() returns LoreFragment list (not tuples)
# ===========================================================================


class TestAC6_ReturnsFragmentList:
    """AC6: retrieve() returns list[LoreFragment], not list[tuple]."""

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_returns_list_of_lore_fragments(self, mock_st_class):
        """Each element in the result must be a LoreFragment, not a tuple."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()

        frag = _make_fragment("ac6-1", token_estimate=30)
        store.search = AsyncMock(return_value=[(frag, 0.9)])

        retriever = EmbeddingLoreRetriever(store=store)
        results = retriever.retrieve("test", _mock_game_state(), "narrator", budget_tokens=200)

        assert isinstance(results, list)
        assert len(results) == 1
        assert isinstance(results[0], LoreFragment)
        # Must NOT be a tuple
        assert not isinstance(results[0], tuple)

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_scores_not_in_results(self, mock_st_class):
        """Similarity scores from store.search() should be stripped."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()

        frags = [_make_fragment(f"ac6-{i}", token_estimate=30) for i in range(3)]
        store.search = AsyncMock(
            return_value=[(f, 0.9 - i * 0.1) for i, f in enumerate(frags)]
        )

        retriever = EmbeddingLoreRetriever(store=store)
        results = retriever.retrieve("test", _mock_game_state(), "narrator", budget_tokens=500)

        for result in results:
            assert isinstance(result, LoreFragment)


# ===========================================================================
# AC7: retrieve() returns empty list when no fragments exceed threshold
# ===========================================================================


class TestAC7_EmptyResults:
    """AC7: Empty list when store returns no matches."""

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_empty_list_when_no_results(self, mock_st_class):
        """When store.search() returns [], retrieve() should return []."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()
        store.search = AsyncMock(return_value=[])

        retriever = EmbeddingLoreRetriever(store=store)
        results = retriever.retrieve("test", _mock_game_state(), "narrator")

        assert results == []

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_empty_list_type(self, mock_st_class):
        """Empty result should be a list, not None."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()
        store.search = AsyncMock(return_value=[])

        retriever = EmbeddingLoreRetriever(store=store)
        results = retriever.retrieve("test", _mock_game_state(), "narrator")

        assert isinstance(results, list)


# ===========================================================================
# AC8: Model is loaded once, not per-call
# ===========================================================================


class TestAC8_ModelLoadedOnce:
    """AC8: SentenceTransformer is loaded in __init__, not per retrieve/index call."""

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer")
    def test_model_loaded_once_across_retrieves(self, mock_st_class):
        """SentenceTransformer constructor should be called exactly once, even after
        multiple retrieve() calls."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()
        store.search = AsyncMock(return_value=[])

        retriever = EmbeddingLoreRetriever(store=store)

        # Call retrieve 3 times
        for _ in range(3):
            retriever.retrieve("test", _mock_game_state(), "narrator")

        mock_st_class.assert_called_once()

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer")
    def test_model_loaded_once_across_index_calls(self, mock_st_class):
        """SentenceTransformer constructor should be called once even with multiple index() calls."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()

        retriever = EmbeddingLoreRetriever(store=store)

        for i in range(3):
            frag = _make_fragment(f"idx-{i}")
            asyncio.get_event_loop().run_until_complete(retriever.index(frag))

        mock_st_class.assert_called_once()

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer")
    def test_model_constructor_called_with_correct_model_name(self, mock_st_class):
        """SentenceTransformer should be initialized with 'all-MiniLM-L6-v2'."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model

        EmbeddingLoreRetriever(store=_mock_store())

        mock_st_class.assert_called_once_with("all-MiniLM-L6-v2")


# ===========================================================================
# Edge cases and paranoia
# ===========================================================================


class TestEdgeCases:
    """Paranoid edge case testing."""

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_retrieve_passes_top_k_to_store(self, mock_st_class):
        """retrieve() should forward top_k to store.search()."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()
        store.search = AsyncMock(return_value=[])

        retriever = EmbeddingLoreRetriever(store=store, top_k=7)
        retriever.retrieve("test", _mock_game_state(), "narrator")

        call_kwargs = store.search.call_args
        # top_k should be passed through
        assert call_kwargs[1].get("top_k", call_kwargs[0][1] if len(call_kwargs[0]) > 1 else None) == 7

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_retrieve_passes_threshold_to_store(self, mock_st_class):
        """retrieve() should forward threshold to store.search()."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()
        store.search = AsyncMock(return_value=[])

        retriever = EmbeddingLoreRetriever(store=store, threshold=0.5)
        retriever.retrieve("test", _mock_game_state(), "narrator")

        call_kwargs = store.search.call_args
        assert call_kwargs[1].get("threshold", call_kwargs[0][2] if len(call_kwargs[0]) > 2 else None) == 0.5

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_retrieve_is_synchronous(self, mock_st_class):
        """retrieve() must NOT be a coroutine function (it's sync per ABC)."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        assert not inspect.iscoroutinefunction(EmbeddingLoreRetriever.retrieve)

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_close_delegates_to_store(self, mock_st_class):
        """close() should delegate to store.close()."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()

        retriever = EmbeddingLoreRetriever(store=store)
        retriever.close()

        store.close.assert_called_once()

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_results_ordered_by_similarity(self, mock_st_class):
        """Results should be in descending similarity order (highest first)."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()

        frags = [_make_fragment(f"ord-{i}", token_estimate=30) for i in range(3)]
        # Store returns in descending order already
        store.search = AsyncMock(
            return_value=[(frags[0], 0.95), (frags[1], 0.8), (frags[2], 0.6)]
        )

        retriever = EmbeddingLoreRetriever(store=store)
        results = retriever.retrieve("test", _mock_game_state(), "narrator", budget_tokens=500)

        assert [r.id for r in results] == ["ord-0", "ord-1", "ord-2"]

    @patch("sidequest.lore.embedding_retriever.SentenceTransformer", return_value=_mock_model())
    def test_embedding_converted_to_list(self, mock_st_class):
        """The numpy embedding should be converted to a Python list for store.search()."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        model = _mock_model()
        mock_st_class.return_value = model
        store = _mock_store()
        store.search = AsyncMock(return_value=[])

        retriever = EmbeddingLoreRetriever(store=store)
        retriever.retrieve("test", _mock_game_state(), "narrator")

        embedding_arg = store.search.call_args[0][0]
        assert isinstance(embedding_arg, list)


# ===========================================================================
# Type annotations (Python review rule #3)
# ===========================================================================


class TestTypeAnnotations:
    """Python review rule #3: public interfaces must have type annotations."""

    def test_retrieve_has_return_annotation(self):
        """retrieve() must have a return type annotation."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        hints = inspect.get_annotations(EmbeddingLoreRetriever.retrieve, eval_str=True)
        assert "return" in hints

    def test_index_has_return_annotation(self):
        """index() must have a return type annotation."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        hints = inspect.get_annotations(EmbeddingLoreRetriever.index, eval_str=True)
        assert "return" in hints

    def test_init_has_type_annotations(self):
        """__init__() must have type annotations for parameters."""
        from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever

        hints = inspect.get_annotations(EmbeddingLoreRetriever.__init__, eval_str=True)
        assert "store" in hints
