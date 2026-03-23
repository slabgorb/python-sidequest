"""Tests for 53-7: Wire LoreRetriever into GamePromptComposer lore section.

Replace static _get_lore() with retriever-based lore injection.

TDD RED — all tests must FAIL until implementation exists.

Acceptance criteria:
  AC1: Composer accepts LoreRetriever in constructor
  AC2: Composer calls retrieve() when building lore section
  AC3: StaticLoreRetriever is used as default when no retriever provided (backward compat)
  AC4: Fragments from retriever are formatted into prompt output
  AC5: Context (player input, agent name) is passed to retrieve()
  AC6: Lore-disabled agents skip retriever call entirely
  AC7: Empty retriever result produces empty lore section
"""

from __future__ import annotations

from unittest.mock import MagicMock, call, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    Faction,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.lore.models import LoreFragment
from sidequest.lore.retriever import LoreRetriever
from sidequest.prompt_composer import GamePromptComposer, SectionCategory, SectionZone


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def minimal_lore() -> Lore:
    return Lore(
        world_name="Testworld",
        history="Ancient empires rose and fell.",
        geography="Rolling hills and dark forests.",
        factions=[
            Faction(name="The Silver Guard", description="Protectors of the realm", disposition="friendly"),
        ],
    )


@pytest.fixture()
def genre_pack(minimal_lore: Lore) -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test genre pack"),
        lore=minimal_lore,
        rules=RulesConfig(),
        prompts=PromptExtensions(
            narrator="You are a gritty storyteller.",
            combat="Combat is brutal.",
            npc="NPCs are suspicious.",
            world_state="Track changes.",
        ),
    )


@pytest.fixture()
def game_state() -> GameState:
    gs = GameState()
    gs.location = "The Rusty Tavern"
    gs.time_of_day = "evening"
    gs.characters = [
        Character(name="TestHero", character_class="warrior"),
    ]
    return gs


@pytest.fixture()
def sample_fragments() -> list[LoreFragment]:
    return [
        LoreFragment(
            id="rag:history-chunk-1",
            source="genre_pack",
            content="The Ember War scorched the eastern forests three generations ago.",
            token_estimate=15,
            score=0.92,
        ),
        LoreFragment(
            id="rag:faction-silver-guard",
            source="genre_pack",
            content="The Silver Guard protects the realm's borders.",
            token_estimate=10,
            score=0.85,
        ),
    ]


class FakeRetriever(LoreRetriever):
    """Test double that returns preconfigured fragments and records calls."""

    def __init__(self, fragments: list[LoreFragment]) -> None:
        self._fragments = fragments
        self.retrieve_calls: list[dict] = []

    def retrieve(
        self,
        player_input: str,
        game_state,
        agent_name: str,
        budget_tokens: int = 200,
    ) -> list[LoreFragment]:
        self.retrieve_calls.append({
            "player_input": player_input,
            "game_state": game_state,
            "agent_name": agent_name,
            "budget_tokens": budget_tokens,
        })
        return list(self._fragments)

    async def index(self, fragment: LoreFragment) -> type(None):
        pass


# ---------------------------------------------------------------------------
# AC1: Composer accepts LoreRetriever in constructor
# ---------------------------------------------------------------------------


class TestAC1ConstructorAcceptsRetriever:
    def test_constructor_accepts_lore_retriever_kwarg(
        self, genre_pack: GenrePack, sample_fragments: list[LoreFragment],
    ) -> None:
        """GamePromptComposer(..., lore_retriever=retriever) should not raise."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        assert composer is not None

    def test_constructor_stores_retriever(
        self, genre_pack: GenrePack, sample_fragments: list[LoreFragment],
    ) -> None:
        """The retriever should be accessible (stored internally)."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        # Implementation should store it — we verify indirectly via retrieve call in AC2
        assert hasattr(composer, "_lore_retriever")

    def test_constructor_works_without_retriever(
        self, genre_pack: GenrePack,
    ) -> None:
        """Backward compat: no lore_retriever arg still works."""
        composer = GamePromptComposer(genre_pack=genre_pack)
        assert composer is not None


# ---------------------------------------------------------------------------
# AC2: Composer calls retrieve() when building lore section
# ---------------------------------------------------------------------------


class TestAC2RetrieverCalled:
    def test_compose_calls_retrieve(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """compose_system_prompt must call retriever.retrieve() for lore."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        composer.compose_system_prompt("narrator", game_state)
        assert len(retriever.retrieve_calls) >= 1

    def test_retrieve_called_once_per_compose(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """Each compose should call retrieve exactly once."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        composer.compose_system_prompt("narrator", game_state)
        assert len(retriever.retrieve_calls) == 1

    def test_retrieve_not_called_when_lore_disabled(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """When lore is disabled for an agent, retriever should not be called."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(
            genre_pack=genre_pack,
            lore_retriever=retriever,
            lore_config={"narrator": False},
        )
        composer.compose_system_prompt("narrator", game_state)
        assert len(retriever.retrieve_calls) == 0


# ---------------------------------------------------------------------------
# AC3: StaticLoreRetriever is default when no retriever provided
# ---------------------------------------------------------------------------


class TestAC3StaticDefault:
    def test_default_retriever_is_static(
        self, genre_pack: GenrePack,
    ) -> None:
        """When no lore_retriever is passed, _lore_retriever should be StaticLoreRetriever."""
        from sidequest.lore.static_retriever import StaticLoreRetriever

        composer = GamePromptComposer(genre_pack=genre_pack)
        assert isinstance(composer._lore_retriever, StaticLoreRetriever)

    def test_default_retriever_produces_lore_content(
        self, genre_pack: GenrePack, game_state: GameState,
    ) -> None:
        """With default retriever, lore section should still contain genre pack lore."""
        composer = GamePromptComposer(genre_pack=genre_pack)
        prompt = composer.compose_system_prompt("narrator", game_state)
        # The static retriever should produce content from the genre pack
        assert "Ancient empires rose and fell" in prompt

    def test_no_genre_pack_no_retriever_no_crash(self, game_state: GameState) -> None:
        """No genre pack, no retriever — lore section should be empty, no crash."""
        composer = GamePromptComposer(genre_pack=None)
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert prompt  # Should produce *some* prompt, just with empty lore


# ---------------------------------------------------------------------------
# AC4: Fragments from retriever are formatted into prompt output
# ---------------------------------------------------------------------------


class TestAC4FragmentFormatting:
    def test_fragment_content_appears_in_prompt(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """Each fragment's content must appear in the composed prompt."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        prompt = composer.compose_system_prompt("narrator", game_state)
        for frag in sample_fragments:
            assert frag.content in prompt, (
                f"Fragment {frag.id!r} content not found in prompt"
            )

    def test_lore_section_uses_retriever_not_static(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
    ) -> None:
        """When a custom retriever is provided, the old static format_lore_context should NOT be used."""
        custom_fragment = LoreFragment(
            id="custom:test",
            source="genre_pack",
            content="UNIQUE_CUSTOM_LORE_MARKER_XYZ",
            token_estimate=5,
            score=0.99,
        )
        retriever = FakeRetriever([custom_fragment])
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "UNIQUE_CUSTOM_LORE_MARKER_XYZ" in prompt

    def test_lore_section_in_valley_zone(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """Lore section should remain in VALLEY zone (background reference)."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.get_sections("narrator", category=SectionCategory.GENRE)
        lore_sections = [s for s in sections if s.name == "lore"]
        assert len(lore_sections) == 1
        assert lore_sections[0].zone == SectionZone.VALLEY

    def test_multiple_fragments_joined(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """Multiple fragments should all appear in the lore section content."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.get_sections("narrator", category=SectionCategory.GENRE)
        lore_sections = [s for s in sections if s.name == "lore"]
        assert len(lore_sections) == 1
        content = lore_sections[0].content
        for frag in sample_fragments:
            assert frag.content in content


# ---------------------------------------------------------------------------
# AC5: Context (player input, agent name) is passed to retrieve()
# ---------------------------------------------------------------------------


class TestAC5ContextPassing:
    def test_agent_name_passed_to_retrieve(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """The agent_name arg to compose_system_prompt should reach retrieve()."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        composer.compose_system_prompt("narrator", game_state)
        assert retriever.retrieve_calls[0]["agent_name"] == "narrator"

    def test_game_state_passed_to_retrieve(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """The game_state should be forwarded to retrieve()."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        composer.compose_system_prompt("narrator", game_state)
        assert retriever.retrieve_calls[0]["game_state"] is game_state

    def test_different_agents_get_correct_name(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """Each agent type should pass its own name to retrieve."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        for agent in ("narrator", "combat", "npc", "world_state"):
            retriever.retrieve_calls.clear()
            composer.compose_system_prompt(agent, game_state)
            assert retriever.retrieve_calls[0]["agent_name"] == agent

    def test_player_input_passed_to_retrieve(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """compose_system_prompt should accept player_input and pass it to retrieve()."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        composer.compose_system_prompt("narrator", game_state, player_input="I search the ruins")
        assert retriever.retrieve_calls[0]["player_input"] == "I search the ruins"

    def test_default_player_input_is_empty(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """When no player_input is provided, it should default to empty string."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        composer.compose_system_prompt("narrator", game_state)
        assert retriever.retrieve_calls[0]["player_input"] == ""


# ---------------------------------------------------------------------------
# AC6: Lore-disabled agents skip retriever entirely
# ---------------------------------------------------------------------------


class TestAC6LoreDisabled:
    def test_lore_disabled_produces_empty_lore_section(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
        sample_fragments: list[LoreFragment],
    ) -> None:
        """When lore is disabled for an agent, the lore section content should be empty."""
        retriever = FakeRetriever(sample_fragments)
        composer = GamePromptComposer(
            genre_pack=genre_pack,
            lore_retriever=retriever,
            lore_config={"combat": False},
        )
        composer.compose_system_prompt("combat", game_state)
        sections = composer.get_sections("combat", category=SectionCategory.GENRE)
        lore_sections = [s for s in sections if s.name == "lore"]
        assert len(lore_sections) == 1
        assert lore_sections[0].content == ""


# ---------------------------------------------------------------------------
# AC7: Empty retriever result produces empty lore section
# ---------------------------------------------------------------------------


class TestAC7EmptyRetrieval:
    def test_empty_fragments_produce_empty_lore(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
    ) -> None:
        """If retriever returns no fragments, lore section should be empty."""
        retriever = FakeRetriever([])
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.get_sections("narrator", category=SectionCategory.GENRE)
        lore_sections = [s for s in sections if s.name == "lore"]
        assert len(lore_sections) == 1
        assert lore_sections[0].content == ""

    def test_empty_fragments_no_old_static_lore_leakage(
        self,
        genre_pack: GenrePack,
        game_state: GameState,
    ) -> None:
        """With empty retriever, the old static lore (history, geography) must NOT appear."""
        retriever = FakeRetriever([])
        composer = GamePromptComposer(genre_pack=genre_pack, lore_retriever=retriever)
        prompt = composer.compose_system_prompt("narrator", game_state)
        # These are from the genre pack's static lore — should NOT appear
        assert "Ancient empires rose and fell" not in prompt
