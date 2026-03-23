"""Tests for LoreFragment model and LoreRetriever ABC — Story 53-1.

Establishes the retriever interface contract for RAG-based lore retrieval.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: LoreFragment is a dataclass with all six fields
  AC2: source field enforces the four valid literals
  AC3: LoreRetriever ABC cannot be instantiated directly
  AC4: retrieve() signature matches the ADR exactly
  AC5: index() is async
  AC6: Package is importable from top-level path
"""

from __future__ import annotations

import asyncio
import dataclasses
import inspect
from unittest.mock import MagicMock

import pytest


# ===========================================================================
# AC6: Package is importable from top-level path
# ===========================================================================


class TestPackageImports:
    """AC6: sidequest.lore package is importable."""

    def test_import_lore_fragment(self):
        """LoreFragment should be importable from sidequest.lore.models."""
        from sidequest.lore.models import LoreFragment  # noqa: F401

    def test_import_lore_retriever(self):
        """LoreRetriever should be importable from sidequest.lore.retriever."""
        from sidequest.lore.retriever import LoreRetriever  # noqa: F401

    def test_lore_package_init_exists(self):
        """sidequest.lore package should be importable."""
        import sidequest.lore  # noqa: F401


# ===========================================================================
# AC1: LoreFragment is a dataclass with all six fields
# ===========================================================================


class TestLoreFragmentDataclass:
    """AC1: LoreFragment model with all required fields."""

    def test_is_dataclass(self):
        """LoreFragment must be a dataclass, not Pydantic."""
        from sidequest.lore.models import LoreFragment

        assert dataclasses.is_dataclass(LoreFragment)

    def test_has_exactly_six_fields(self):
        """LoreFragment must have exactly 6 fields: id, source, content, score,
        token_estimate, metadata."""
        from sidequest.lore.models import LoreFragment

        field_names = {f.name for f in dataclasses.fields(LoreFragment)}
        expected = {"id", "source", "content", "score", "token_estimate", "metadata"}
        assert field_names == expected

    def test_create_with_all_fields(self):
        """Can instantiate LoreFragment with all fields explicitly."""
        from sidequest.lore.models import LoreFragment

        frag = LoreFragment(
            id="genre:history:0",
            source="genre_pack",
            content="The realm was forged in fire.",
            score=0.85,
            token_estimate=7,
            metadata={"region": "northlands"},
        )
        assert frag.id == "genre:history:0"
        assert frag.source == "genre_pack"
        assert frag.content == "The realm was forged in fire."
        assert frag.score == 0.85
        assert frag.token_estimate == 7
        assert frag.metadata == {"region": "northlands"}

    def test_score_defaults_to_zero(self):
        """Score should default to 0.0 for static retrieval."""
        from sidequest.lore.models import LoreFragment

        frag = LoreFragment(
            id="test",
            source="genre_pack",
            content="test content",
            token_estimate=2,
            metadata={},
        )
        assert frag.score == 0.0

    def test_metadata_default_not_shared(self):
        """Metadata default must not be a shared mutable dict (Python rule #2:
        mutable default arguments)."""
        from sidequest.lore.models import LoreFragment

        frag1 = LoreFragment(
            id="a", source="genre_pack", content="a", token_estimate=1
        )
        frag2 = LoreFragment(
            id="b", source="genre_pack", content="b", token_estimate=1
        )
        # If metadata has a default, mutating one should not affect the other
        if frag1.metadata is not None:
            frag1.metadata["key"] = "value"
            assert "key" not in (frag2.metadata or {})

    def test_repr_includes_id(self):
        """Repr should include the fragment id for debugging."""
        from sidequest.lore.models import LoreFragment

        frag = LoreFragment(
            id="test:repr",
            source="genre_pack",
            content="content",
            token_estimate=1,
            metadata={},
        )
        assert "test:repr" in repr(frag)

    def test_equality_by_fields(self):
        """Two LoreFragments with identical fields should be equal."""
        from sidequest.lore.models import LoreFragment

        kwargs = dict(
            id="eq:test",
            source="genre_pack",
            content="same",
            score=0.5,
            token_estimate=1,
            metadata={},
        )
        assert LoreFragment(**kwargs) == LoreFragment(**kwargs)

    def test_inequality_different_id(self):
        """LoreFragments with different ids are not equal."""
        from sidequest.lore.models import LoreFragment

        base = dict(
            source="genre_pack", content="same", score=0.5, token_estimate=1, metadata={}
        )
        assert LoreFragment(id="a", **base) != LoreFragment(id="b", **base)


# ===========================================================================
# AC2: source field enforces the four valid literals
# ===========================================================================


class TestLoreFragmentSourceValidation:
    """AC2: source field restricts to genre_pack, lore_established, npc, quest."""

    @pytest.mark.parametrize(
        "valid_source",
        ["genre_pack", "lore_established", "npc", "quest"],
    )
    def test_valid_sources_accepted(self, valid_source: str):
        """All four valid source values should be accepted."""
        from sidequest.lore.models import LoreFragment

        frag = LoreFragment(
            id="test",
            source=valid_source,
            content="content",
            token_estimate=1,
            metadata={},
        )
        assert frag.source == valid_source

    def test_invalid_source_rejected(self):
        """An invalid source value should raise TypeError or ValueError."""
        from sidequest.lore.models import LoreFragment

        with pytest.raises((TypeError, ValueError)):
            LoreFragment(
                id="test",
                source="invalid_source",
                content="content",
                token_estimate=1,
                metadata={},
            )

    def test_empty_source_rejected(self):
        """Empty string source should be rejected."""
        from sidequest.lore.models import LoreFragment

        with pytest.raises((TypeError, ValueError)):
            LoreFragment(
                id="test",
                source="",
                content="content",
                token_estimate=1,
                metadata={},
            )

    def test_numeric_source_rejected(self):
        """Numeric source value should be rejected."""
        from sidequest.lore.models import LoreFragment

        with pytest.raises((TypeError, ValueError)):
            LoreFragment(
                id="test",
                source=42,
                content="content",
                token_estimate=1,
                metadata={},
            )


# ===========================================================================
# AC3: LoreRetriever ABC cannot be instantiated directly
# ===========================================================================


class TestLoreRetrieverABC:
    """AC3: LoreRetriever is abstract and enforces subclass contracts."""

    def test_cannot_instantiate_directly(self):
        """LoreRetriever() should raise TypeError — it's abstract."""
        from sidequest.lore.retriever import LoreRetriever

        with pytest.raises(TypeError, match="[Cc]an't instantiate"):
            LoreRetriever()

    def test_subclass_missing_retrieve_raises(self):
        """A subclass that omits retrieve() cannot be instantiated."""
        from sidequest.lore.retriever import LoreRetriever

        class IncompleteRetriever(LoreRetriever):
            async def index(self, fragment):
                pass

        with pytest.raises(TypeError):
            IncompleteRetriever()

    def test_subclass_missing_index_raises(self):
        """A subclass that omits index() cannot be instantiated."""
        from sidequest.lore.retriever import LoreRetriever

        class IncompleteRetriever(LoreRetriever):
            def retrieve(self, player_input, game_state, agent_name, budget_tokens=200):
                return []

        with pytest.raises(TypeError):
            IncompleteRetriever()

    def test_subclass_missing_both_raises(self):
        """A subclass that omits both abstract methods cannot be instantiated."""
        from sidequest.lore.retriever import LoreRetriever

        class EmptyRetriever(LoreRetriever):
            pass

        with pytest.raises(TypeError):
            EmptyRetriever()

    def test_complete_subclass_instantiates(self):
        """A subclass implementing all abstract methods can be instantiated."""
        from sidequest.lore.retriever import LoreRetriever

        class ConcreteRetriever(LoreRetriever):
            def retrieve(self, player_input, game_state, agent_name, budget_tokens=200):
                return []

            async def index(self, fragment):
                pass

        retriever = ConcreteRetriever()
        assert isinstance(retriever, LoreRetriever)


# ===========================================================================
# AC4: retrieve() signature matches the ADR exactly
# ===========================================================================


class TestRetrieveSignature:
    """AC4: retrieve() has the exact signature from the ADR."""

    def _make_concrete(self):
        from sidequest.lore.retriever import LoreRetriever

        class Impl(LoreRetriever):
            def retrieve(self, player_input, game_state, agent_name, budget_tokens=200):
                return []

            async def index(self, fragment):
                pass

        return Impl()

    def test_retrieve_returns_list(self):
        """retrieve() should return a list."""
        impl = self._make_concrete()
        mock_state = MagicMock()
        result = impl.retrieve("hello", mock_state, "narrator")
        assert isinstance(result, list)

    def test_retrieve_budget_tokens_default_200(self):
        """budget_tokens parameter should default to 200."""
        from sidequest.lore.retriever import LoreRetriever

        sig = inspect.signature(LoreRetriever.retrieve)
        budget_param = sig.parameters["budget_tokens"]
        assert budget_param.default == 200

    def test_retrieve_has_correct_parameters(self):
        """retrieve() must have: self, player_input, game_state, agent_name, budget_tokens."""
        from sidequest.lore.retriever import LoreRetriever

        sig = inspect.signature(LoreRetriever.retrieve)
        param_names = list(sig.parameters.keys())
        assert param_names == ["self", "player_input", "game_state", "agent_name", "budget_tokens"]

    def test_retrieve_is_not_async(self):
        """retrieve() must be synchronous (not a coroutine)."""
        from sidequest.lore.retriever import LoreRetriever

        assert not inspect.iscoroutinefunction(LoreRetriever.retrieve)

    def test_retrieve_returns_lore_fragments(self):
        """retrieve() return type annotation should be list[LoreFragment]."""
        from sidequest.lore.retriever import LoreRetriever

        hints = inspect.get_annotations(LoreRetriever.retrieve, eval_str=True)
        assert "return" in hints
        # The return annotation should reference list[LoreFragment]
        ret = hints["return"]
        assert hasattr(ret, "__origin__") and ret.__origin__ is list

    def test_retrieve_player_input_typed_as_str(self):
        """player_input parameter should be typed as str."""
        from sidequest.lore.retriever import LoreRetriever

        hints = inspect.get_annotations(LoreRetriever.retrieve, eval_str=True)
        assert hints.get("player_input") is str

    def test_retrieve_agent_name_typed_as_str(self):
        """agent_name parameter should be typed as str."""
        from sidequest.lore.retriever import LoreRetriever

        hints = inspect.get_annotations(LoreRetriever.retrieve, eval_str=True)
        assert hints.get("agent_name") is str

    def test_retrieve_budget_tokens_typed_as_int(self):
        """budget_tokens parameter should be typed as int."""
        from sidequest.lore.retriever import LoreRetriever

        hints = inspect.get_annotations(LoreRetriever.retrieve, eval_str=True)
        assert hints.get("budget_tokens") is int


# ===========================================================================
# AC5: index() is async
# ===========================================================================


class TestIndexAsync:
    """AC5: index() is an async method."""

    def test_index_is_coroutine_function(self):
        """index() must be an async method (coroutine function)."""
        from sidequest.lore.retriever import LoreRetriever

        assert inspect.iscoroutinefunction(LoreRetriever.index)

    def test_index_accepts_fragment_parameter(self):
        """index() signature must accept a fragment parameter."""
        from sidequest.lore.retriever import LoreRetriever

        sig = inspect.signature(LoreRetriever.index)
        assert "fragment" in sig.parameters

    def test_index_fragment_typed_as_lore_fragment(self):
        """index() fragment parameter should be typed as LoreFragment."""
        from sidequest.lore.retriever import LoreRetriever

        hints = inspect.get_annotations(LoreRetriever.index, eval_str=True)
        from sidequest.lore.models import LoreFragment

        assert hints.get("fragment") is LoreFragment

    def test_index_returns_none(self):
        """index() should return None (async def index -> None)."""
        from sidequest.lore.retriever import LoreRetriever

        hints = inspect.get_annotations(LoreRetriever.index, eval_str=True)
        assert hints.get("return") is type(None)

    def test_index_can_be_awaited(self):
        """A concrete index() implementation should be awaitable."""
        from sidequest.lore.retriever import LoreRetriever
        from sidequest.lore.models import LoreFragment

        class Impl(LoreRetriever):
            def __init__(self):
                self.indexed = []

            def retrieve(self, player_input, game_state, agent_name, budget_tokens=200):
                return []

            async def index(self, fragment):
                self.indexed.append(fragment)

        impl = Impl()
        frag = LoreFragment(
            id="test",
            source="genre_pack",
            content="test",
            token_estimate=1,
            metadata={},
        )
        asyncio.get_event_loop().run_until_complete(impl.index(frag))
        assert len(impl.indexed) == 1
        assert impl.indexed[0] is frag


# ===========================================================================
# ABC contract: close() and __del__
# ===========================================================================


class TestCloseAndDel:
    """LoreRetriever must define close() and __del__ for resource cleanup."""

    def test_close_is_abstract_or_defined(self):
        """close() should exist on LoreRetriever."""
        from sidequest.lore.retriever import LoreRetriever

        assert hasattr(LoreRetriever, "close")

    def test_del_calls_close(self):
        """__del__() should call close() for resource cleanup."""
        from sidequest.lore.retriever import LoreRetriever

        class Impl(LoreRetriever):
            def __init__(self):
                self.closed = False

            def retrieve(self, player_input, game_state, agent_name, budget_tokens=200):
                return []

            async def index(self, fragment):
                pass

            def close(self):
                self.closed = True

        impl = Impl()
        impl.__del__()
        assert impl.closed

    def test_del_exists_on_base_class(self):
        """LoreRetriever should have __del__ defined."""
        from sidequest.lore.retriever import LoreRetriever

        assert hasattr(LoreRetriever, "__del__")


# ===========================================================================
# Edge cases and paranoia
# ===========================================================================


class TestLoreFragmentEdgeCases:
    """Paranoid edge cases for LoreFragment."""

    def test_empty_content_allowed(self):
        """Empty string content should be constructable (might be a placeholder)."""
        from sidequest.lore.models import LoreFragment

        frag = LoreFragment(
            id="empty",
            source="genre_pack",
            content="",
            token_estimate=0,
            metadata={},
        )
        assert frag.content == ""

    def test_large_token_estimate(self):
        """Token estimate can be large without error."""
        from sidequest.lore.models import LoreFragment

        frag = LoreFragment(
            id="big",
            source="genre_pack",
            content="a" * 10000,
            token_estimate=5000,
            metadata={},
        )
        assert frag.token_estimate == 5000

    def test_score_boundary_zero(self):
        """Score of exactly 0.0 is valid."""
        from sidequest.lore.models import LoreFragment

        frag = LoreFragment(
            id="zero",
            source="genre_pack",
            content="c",
            score=0.0,
            token_estimate=1,
            metadata={},
        )
        assert frag.score == 0.0

    def test_score_boundary_one(self):
        """Score of exactly 1.0 is valid."""
        from sidequest.lore.models import LoreFragment

        frag = LoreFragment(
            id="one",
            source="genre_pack",
            content="c",
            score=1.0,
            token_estimate=1,
            metadata={},
        )
        assert frag.score == 1.0

    def test_metadata_with_nested_dict(self):
        """Metadata can hold nested structures."""
        from sidequest.lore.models import LoreFragment

        meta = {"tags": ["history", "war"], "refs": {"npc": "tavern_keeper"}}
        frag = LoreFragment(
            id="nested",
            source="genre_pack",
            content="c",
            token_estimate=1,
            metadata=meta,
        )
        assert frag.metadata["tags"] == ["history", "war"]
        assert frag.metadata["refs"]["npc"] == "tavern_keeper"

    def test_all_source_types_in_different_fragments(self):
        """Each valid source type can coexist in different fragments."""
        from sidequest.lore.models import LoreFragment

        sources = ["genre_pack", "lore_established", "npc", "quest"]
        fragments = [
            LoreFragment(
                id=f"frag:{s}",
                source=s,
                content=f"Content from {s}",
                token_estimate=3,
                metadata={},
            )
            for s in sources
        ]
        assert len(fragments) == 4
        for frag, expected_source in zip(fragments, sources):
            assert frag.source == expected_source


# ===========================================================================
# Python review checklist: type annotations (rule #3)
# ===========================================================================


class TestTypeAnnotations:
    """Python review rule #3: public interfaces must have type annotations."""

    def test_lore_fragment_fields_have_type_annotations(self):
        """All LoreFragment fields should have type annotations."""
        from sidequest.lore.models import LoreFragment

        for field in dataclasses.fields(LoreFragment):
            assert field.type is not dataclasses.MISSING, (
                f"Field {field.name} missing type annotation"
            )

    def test_retrieve_has_return_annotation(self):
        """retrieve() must have a return type annotation."""
        from sidequest.lore.retriever import LoreRetriever

        hints = inspect.get_annotations(LoreRetriever.retrieve, eval_str=True)
        assert "return" in hints

    def test_index_has_return_annotation(self):
        """index() must have a return type annotation."""
        from sidequest.lore.retriever import LoreRetriever

        hints = inspect.get_annotations(LoreRetriever.index, eval_str=True)
        assert "return" in hints


# ===========================================================================
# Python review checklist: import hygiene (rule #10)
# ===========================================================================


class TestImportHygiene:
    """Python review rule #10: TYPE_CHECKING guard for GameState import."""

    def test_game_state_not_runtime_imported_in_retriever(self):
        """GameState should be behind TYPE_CHECKING guard in retriever.py
        to avoid circular imports."""
        import importlib
        import sys

        # Ensure sidequest.lore.retriever is loaded
        importlib.import_module("sidequest.lore.retriever")

        # GameState should NOT be in sidequest.lore.retriever's namespace
        # at runtime (only available during type checking)
        retriever_mod = sys.modules["sidequest.lore.retriever"]
        module_dict = vars(retriever_mod)
        # GameState should not be directly importable at runtime from this module
        assert "GameState" not in module_dict or module_dict.get("TYPE_CHECKING", False)
