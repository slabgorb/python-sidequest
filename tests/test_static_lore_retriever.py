"""Tests for StaticLoreRetriever — Story 53-2.

Wrap current static lore behavior as drop-in default for LoreRetriever ABC.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: StaticLoreRetriever implements LoreRetriever interface
  AC2: retrieve() returns all fragments regardless of input
  AC3: Fragment count matches non-empty lore fields
  AC4: Fragment source is 'genre_pack' for all static fragments
  AC5: Fragment score is 1.0 for all static fragments
  AC6: index() appends to the fragment list
  AC7: Fragment content matches the original lore field text
  AC8: Zero-fragment retriever works (edge case with empty lore)
"""

from unittest.mock import MagicMock

import pytest

from sidequest.genre.models import Faction, Lore
from sidequest.lore.models import LoreFragment
from sidequest.lore.retriever import LoreRetriever


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def full_lore() -> Lore:
    """Lore with all fields populated, including two factions."""
    return Lore(
        world_name="Ashenvale",
        history="Three generations ago, the Ember War scorched the eastern forests.",
        cosmology="Twin moons govern the tides of magic.",
        geography="A volcanic ridge divides the realm north and south.",
        factions=[
            Faction(
                name="Iron Concord",
                description="An alliance of blacksmiths and war engineers.",
                disposition="hostile",
            ),
            Faction(
                name="Silver Dawn",
                description="Healers dedicated to restoring the blighted lands.",
                disposition="friendly",
            ),
        ],
    )


@pytest.fixture
def partial_lore() -> Lore:
    """Lore with empty cosmology — should produce 4 fragments, not 5."""
    return Lore(
        world_name="Dusthollow",
        history="Some history here.",
        cosmology="",
        geography="Flat desert expanses.",
        factions=[
            Faction(
                name="Sand Walkers",
                description="Nomadic traders of the dunes.",
            ),
            Faction(
                name="Oasis Guard",
                description="Defenders of the last water source.",
            ),
        ],
    )


@pytest.fixture
def empty_lore() -> Lore:
    """Lore with no content — edge case."""
    return Lore(world_name="Empty World")


@pytest.fixture
def mock_game_state() -> MagicMock:
    return MagicMock()


# ---------------------------------------------------------------------------
# AC1: StaticLoreRetriever implements LoreRetriever interface
# ---------------------------------------------------------------------------


class TestAC1Interface:
    def test_is_subclass_of_lore_retriever(self) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        assert issubclass(StaticLoreRetriever, LoreRetriever)

    def test_instantiation_does_not_raise(self, full_lore: Lore) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        assert retriever is not None

    def test_has_retrieve_method(self, full_lore: Lore) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        assert callable(getattr(retriever, "retrieve", None))

    def test_has_index_method(self, full_lore: Lore) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        assert callable(getattr(retriever, "index", None))


# ---------------------------------------------------------------------------
# AC2: retrieve() returns all fragments regardless of input
# ---------------------------------------------------------------------------


class TestAC2RetrieveAll:
    def test_returns_all_five_fragments(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("anything", mock_game_state, "narrator")
        assert len(fragments) == 5

    def test_ignores_player_input(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        result_a = retriever.retrieve(
            "completely unrelated query", mock_game_state, "narrator"
        )
        result_b = retriever.retrieve("another query", mock_game_state, "narrator")
        assert len(result_a) == len(result_b) == 5

    def test_ignores_tiny_budget(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        """Static retriever never truncates — even budget_tokens=1 returns everything."""
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve(
            "query", mock_game_state, "narrator", budget_tokens=1
        )
        assert len(fragments) == 5

    def test_ignores_agent_name(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        result_narrator = retriever.retrieve("q", mock_game_state, "narrator")
        result_combat = retriever.retrieve("q", mock_game_state, "combat")
        assert len(result_narrator) == len(result_combat)

    def test_returns_list_of_lore_fragments(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        assert isinstance(fragments, list)
        for frag in fragments:
            assert isinstance(frag, LoreFragment)


# ---------------------------------------------------------------------------
# AC3: Fragment count matches non-empty lore fields
# ---------------------------------------------------------------------------


class TestAC3FragmentCount:
    def test_full_lore_produces_five_fragments(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        """history + cosmology + geography + 2 factions = 5."""
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        assert len(fragments) == 5

    def test_empty_cosmology_excluded(
        self, partial_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        """history + geography + 2 factions = 4 (empty cosmology excluded)."""
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(partial_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        assert len(fragments) == 4

    def test_only_factions_lore(self, mock_game_state: MagicMock) -> None:
        """No text fields, just factions."""
        lore = Lore(
            world_name="FactionWorld",
            factions=[
                Faction(name="Alpha", description="First faction."),
            ],
        )
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        assert len(fragments) == 1

    def test_only_text_fields_no_factions(
        self, mock_game_state: MagicMock
    ) -> None:
        """Text fields but no factions."""
        lore = Lore(
            world_name="TextOnly",
            history="Some history.",
            geography="Some geography.",
        )
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        assert len(fragments) == 2


# ---------------------------------------------------------------------------
# AC4: Fragment source is 'genre_pack' for all static fragments
# ---------------------------------------------------------------------------


class TestAC4Source:
    def test_all_fragments_have_genre_pack_source(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        for frag in fragments:
            assert frag.source == "genre_pack", (
                f"Fragment {frag.id!r} has source {frag.source!r}, expected 'genre_pack'"
            )


# ---------------------------------------------------------------------------
# AC5: Fragment score is 1.0 for all static fragments
# ---------------------------------------------------------------------------


class TestAC5Score:
    def test_all_fragments_score_one(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        for frag in fragments:
            assert frag.score == 1.0, (
                f"Fragment {frag.id!r} has score {frag.score}, expected 1.0"
            )


# ---------------------------------------------------------------------------
# AC6: index() appends to the fragment list
# ---------------------------------------------------------------------------


class TestAC6Index:
    @pytest.mark.asyncio
    async def test_index_appends_fragment(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        before_count = len(retriever.retrieve("q", mock_game_state, "narrator"))

        new_fragment = LoreFragment(
            id="lore_established:custom_fact",
            source="lore_established",
            content="The old bridge was destroyed by a dragon.",
            token_estimate=10,
            score=1.0,
        )
        await retriever.index(new_fragment)

        after = retriever.retrieve("q", mock_game_state, "narrator")
        assert len(after) == before_count + 1

    @pytest.mark.asyncio
    async def test_indexed_fragment_appears_in_retrieve(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        new_fragment = LoreFragment(
            id="lore_established:river_name",
            source="lore_established",
            content="The river is called Silverrun.",
            token_estimate=8,
            score=1.0,
        )
        await retriever.index(new_fragment)

        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        ids = [f.id for f in fragments]
        assert "lore_established:river_name" in ids

    @pytest.mark.asyncio
    async def test_multiple_index_calls_accumulate(
        self, empty_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(empty_lore)
        for i in range(3):
            frag = LoreFragment(
                id=f"lore_established:fact_{i}",
                source="lore_established",
                content=f"Fact number {i}.",
                token_estimate=5,
                score=1.0,
            )
            await retriever.index(frag)

        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        assert len(fragments) == 3


# ---------------------------------------------------------------------------
# AC7: Fragment content matches original lore field text
# ---------------------------------------------------------------------------


class TestAC7ContentFidelity:
    def test_history_content_preserved(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        history_frags = [f for f in fragments if f.id == "static:history"]
        assert len(history_frags) == 1
        assert history_frags[0].content == full_lore.history

    def test_cosmology_content_preserved(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        cosmo_frags = [f for f in fragments if f.id == "static:cosmology"]
        assert len(cosmo_frags) == 1
        assert cosmo_frags[0].content == full_lore.cosmology

    def test_geography_content_preserved(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        geo_frags = [f for f in fragments if f.id == "static:geography"]
        assert len(geo_frags) == 1
        assert geo_frags[0].content == full_lore.geography

    def test_faction_content_preserved(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        iron_frags = [f for f in fragments if f.id == "static:faction:iron-concord"]
        assert len(iron_frags) == 1
        assert iron_frags[0].content == "An alliance of blacksmiths and war engineers."

    def test_content_not_truncated_or_reformatted(
        self, mock_game_state: MagicMock
    ) -> None:
        """Content must be exactly what was in the Lore model — no trimming, wrapping, or headers."""
        long_history = "A" * 5000
        lore = Lore(world_name="Verbose", history=long_history)

        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        history_frag = [f for f in fragments if f.id == "static:history"][0]
        assert history_frag.content == long_history


# ---------------------------------------------------------------------------
# AC8: Zero-fragment retriever works (edge case)
# ---------------------------------------------------------------------------


class TestAC8EmptyLore:
    def test_empty_lore_returns_empty_list(
        self, empty_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(empty_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        assert fragments == []

    def test_empty_lore_no_error(
        self, empty_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(empty_lore)
        # Should not raise
        retriever.retrieve("q", mock_game_state, "narrator")


# ---------------------------------------------------------------------------
# Fragment ID convention
# ---------------------------------------------------------------------------


class TestFragmentIdConvention:
    def test_history_id(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        ids = {f.id for f in fragments}
        assert "static:history" in ids

    def test_cosmology_id(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        ids = {f.id for f in fragments}
        assert "static:cosmology" in ids

    def test_geography_id(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        ids = {f.id for f in fragments}
        assert "static:geography" in ids

    def test_faction_id_format(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        ids = {f.id for f in fragments}
        assert "static:faction:iron-concord" in ids
        assert "static:faction:silver-dawn" in ids


# ---------------------------------------------------------------------------
# Token estimate heuristic
# ---------------------------------------------------------------------------


class TestTokenEstimate:
    def test_token_estimate_uses_word_count_heuristic(
        self, mock_game_state: MagicMock
    ) -> None:
        """Token estimate = len(content.split()) * 4 // 3."""
        content = "Three generations ago the Ember War scorched the eastern forests"
        expected = len(content.split()) * 4 // 3
        lore = Lore(world_name="Test", history=content)

        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        history_frag = [f for f in fragments if f.id == "static:history"][0]
        assert history_frag.token_estimate == expected

    def test_token_estimate_positive_for_nonempty(
        self, full_lore: Lore, mock_game_state: MagicMock
    ) -> None:
        from sidequest.lore.static_retriever import StaticLoreRetriever

        retriever = StaticLoreRetriever(full_lore)
        fragments = retriever.retrieve("q", mock_game_state, "narrator")
        for frag in fragments:
            assert frag.token_estimate > 0, (
                f"Fragment {frag.id!r} has non-positive token_estimate"
            )
