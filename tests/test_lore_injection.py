"""Tests for Lore Injection — Story 7-9.

Pass genre lore and factions into agent context.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Genre lore injected into narrator agent context
  AC2: Faction info available to NPC agent for dialogue
  AC3: Location descriptions available to all agents
  AC4: Lore injection is configurable (can be disabled per agent)
"""

from unittest.mock import MagicMock

import pytest

from sidequest.genre.models import (
    Faction,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.orchestrator import Orchestrator


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_lore(
    *,
    world_name: str = "The Shattered Reach",
    history: str = "A kingdom torn apart by civil war three generations ago.",
    factions: list[Faction] | None = None,
    cosmology: str = "The Pale Fire cult teaches magic is dying embers.",
    geography: str = "A broad river valley hemmed by mountains and marshland.",
) -> Lore:
    if factions is None:
        factions = [
            Faction(
                name="The Merchant Consortium",
                description="Wealthy traders who brokered the Iron Accord.",
                disposition="wary",
            ),
            Faction(
                name="The Order of the Ashen Veil",
                description="Religious zealots who hunt magic users.",
                disposition="hostile",
            ),
        ]
    return Lore(
        world_name=world_name,
        history=history,
        factions=factions,
        cosmology=cosmology,
        geography=geography,
    )


def _make_genre_pack(
    lore: Lore | None = None,
    **pack_kwargs,
) -> GenrePack:
    """Build a minimal GenrePack with rich lore for testing."""
    return GenrePack(
        meta=PackMeta(
            name="Test Genre",
            version="1.0.0",
            description="A test genre pack for lore injection",
        ),
        lore=lore or _make_lore(),
        rules=RulesConfig(),
        prompts=PromptExtensions(
            narrator="Narrate with dark irony.",
            combat="Combat is brutal and short.",
            npc="NPCs speak in clipped sentences.",
            world_state="Track weather and morale.",
        ),
        **pack_kwargs,
    )


def _mock_game_state():
    state = MagicMock()
    state.to_json.return_value = "{}"

    # Build a mock character with concrete values for format_character_context
    char = MagicMock()
    char.name = "Test Hero"
    char.race = "Human"
    char.char_class = "Fighter"
    char.level = 1
    char.description = ""
    char.backstory = ""
    char.personality = ""
    char.player_name = ""
    char.hp = 10
    char.max_hp = 10
    char.ac = 10
    char.known_abilities = []
    char.relationships = []
    char.statuses = []
    char.hooks = []

    # narrative_state needs concrete falsy values for format_narrative_state
    char.narrative_state.situation = ""
    char.narrative_state.emotional_state = ""
    char.narrative_state.goals = []

    # inventory needs concrete values for format_item_context
    char.inventory.gold = 0
    char.inventory.items = []
    char.inventory.equipped = []
    char.inventory.unstructured = []

    # progression needs concrete values
    char.progression.affinities = []
    char.progression.milestones = []
    char.progression.milestone_count = 0

    state.characters = [char]
    state.npc_registry.npcs = []
    state.narrative_log = []
    state.combat.in_combat = False
    state.quest_log = {}
    state.wishes = []
    state.active_tropes = []
    state.axis_values = {}
    state.location = ""
    state.atmosphere = ""
    state.time_of_day = ""
    state.current_region = ""
    state.discovered_regions = set()
    state.agent_sessions = {}
    return state


# ===========================================================================
# AC1: Genre lore injected into narrator agent context
# ===========================================================================


class TestNarratorLoreInjection:
    """AC1: Narrator agent receives genre lore in its system prompt."""

    def test_narrator_prompt_contains_world_name(self):
        """The narrator should know the world's name."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["narrator"].system_prompt
        assert "The Shattered Reach" in prompt

    def test_narrator_prompt_contains_history(self):
        """The narrator should have the world's history for storytelling context."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["narrator"].system_prompt
        assert "civil war" in prompt.lower()

    def test_narrator_prompt_contains_cosmology(self):
        """The narrator should know the world's cosmology for tone and themes."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["narrator"].system_prompt
        assert "Pale Fire" in prompt

    def test_narrator_lore_in_dedicated_section(self):
        """Lore should appear in a dedicated section, separate from genre context."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["narrator"].system_prompt
        assert '<section name="lore"' in prompt

    def test_narrator_lore_after_genre_context(self):
        """Lore section should come after genre_tone section."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["narrator"].system_prompt
        genre_pos = prompt.index('<section name="genre_tone"')
        lore_pos = prompt.index('<section name="lore"')
        assert lore_pos > genre_pos


# ===========================================================================
# AC2: Faction info available to NPC agent for dialogue
# ===========================================================================


class TestNpcFactionInjection:
    """AC2: NPC agent receives faction info for dialogue context."""

    def test_npc_prompt_contains_faction_names(self):
        """NPC agent should know faction names for dialogue."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["npc"].system_prompt
        assert "The Merchant Consortium" in prompt
        assert "The Order of the Ashen Veil" in prompt

    def test_npc_prompt_contains_faction_descriptions(self):
        """NPC agent should have faction descriptions for roleplaying."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["npc"].system_prompt
        assert "Iron Accord" in prompt
        assert "hunt magic users" in prompt

    def test_npc_prompt_contains_faction_dispositions(self):
        """NPC agent should know factions' dispositions for dialogue tone."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["npc"].system_prompt
        assert "wary" in prompt.lower()
        assert "hostile" in prompt.lower()

    def test_npc_factions_in_dedicated_section(self):
        """Faction info should appear under a [FACTIONS] header in NPC prompt."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["npc"].system_prompt
        assert "[FACTIONS]" in prompt

    def test_npc_with_no_factions_omits_section(self):
        """If lore has no factions, NPC prompt should not have a [FACTIONS] header."""
        lore = _make_lore(factions=[])
        pack = _make_genre_pack(lore=lore)
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["npc"].system_prompt
        assert "[FACTIONS]" not in prompt

    def test_npc_prompt_contains_world_name(self):
        """NPC agent should know the world name for grounding dialogue."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["npc"].system_prompt
        assert "The Shattered Reach" in prompt


# ===========================================================================
# AC3: Location descriptions available to all agents
# ===========================================================================


class TestGeographyInjectionAllAgents:
    """AC3: Geography/location descriptions injected into all agent contexts."""

    @pytest.fixture(params=["narrator", "combat", "npc", "world_state"])
    def agent_name(self, request):
        return request.param

    def test_agent_prompt_contains_geography(self, agent_name):
        """Every agent should have geography context for location awareness."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions[agent_name].system_prompt
        assert "river valley" in prompt.lower()

    def test_agent_prompt_contains_world_name(self, agent_name):
        """Every agent should know the world name."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions[agent_name].system_prompt
        assert "The Shattered Reach" in prompt

    def test_empty_geography_omits_section(self, agent_name):
        """If geography is empty, no geography section should appear."""
        lore = _make_lore(geography="")
        pack = _make_genre_pack(lore=lore)
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions[agent_name].system_prompt
        assert "[GEOGRAPHY]" not in prompt


class TestGeographyCombatSpecific:
    """AC3: Combat agent uses geography for tactical context."""

    def test_combat_prompt_has_geography(self):
        """Combat agent should have terrain info for tactical decisions."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["combat"].system_prompt
        assert "mountains" in prompt.lower() or "river valley" in prompt.lower()

    def test_world_state_prompt_has_geography(self):
        """World state agent needs geography for location tracking."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["world_state"].system_prompt
        assert "river valley" in prompt.lower()


# ===========================================================================
# AC4: Lore injection is configurable (can be disabled per agent)
# ===========================================================================


class TestLoreInjectionConfig:
    """AC4: Lore injection can be disabled per agent."""

    def test_disable_lore_for_combat_agent(self):
        """Disabling lore for combat should remove lore from its prompt."""
        pack = _make_genre_pack()
        orch = Orchestrator(
            state=_mock_game_state(),
            genre_pack=pack,
            lore_config={"combat": False},
        )
        prompt = orch.sessions["combat"].system_prompt
        assert "[LORE]" not in prompt
        assert "The Shattered Reach" not in prompt

    def test_disable_lore_for_combat_keeps_narrator_lore(self):
        """Disabling lore for one agent doesn't affect others."""
        pack = _make_genre_pack()
        orch = Orchestrator(
            state=_mock_game_state(),
            genre_pack=pack,
            lore_config={"combat": False},
        )
        narrator_prompt = orch.sessions["narrator"].system_prompt
        assert '<section name="lore"' in narrator_prompt
        assert "The Shattered Reach" in narrator_prompt

    def test_disable_lore_for_all_agents(self):
        """Setting all agents to False removes lore from all prompts."""
        pack = _make_genre_pack()
        config = {
            "narrator": False,
            "combat": False,
            "npc": False,
            "world_state": False,
        }
        orch = Orchestrator(
            state=_mock_game_state(),
            genre_pack=pack,
            lore_config=config,
        )
        for name in ("narrator", "combat", "npc", "world_state"):
            prompt = orch.sessions[name].system_prompt
            assert "[LORE]" not in prompt, f"{name} still has [LORE] when disabled"

    def test_default_config_enables_all_agents(self):
        """Without lore_config, all agents get lore injected."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        for name in ("narrator", "combat", "npc", "world_state"):
            prompt = orch.sessions[name].system_prompt
            assert "The Shattered Reach" in prompt, (
                f"{name} missing lore with default config"
            )

    def test_lore_config_none_enables_all(self):
        """Passing lore_config=None is same as default (all enabled)."""
        pack = _make_genre_pack()
        orch = Orchestrator(
            state=_mock_game_state(),
            genre_pack=pack,
            lore_config=None,
        )
        for name in ("narrator", "combat", "npc", "world_state"):
            prompt = orch.sessions[name].system_prompt
            assert "The Shattered Reach" in prompt

    def test_partial_config_only_affects_specified_agents(self):
        """Only agents explicitly set to False are affected."""
        pack = _make_genre_pack()
        orch = Orchestrator(
            state=_mock_game_state(),
            genre_pack=pack,
            lore_config={"npc": False},
        )
        # NPC should lack lore
        npc_prompt = orch.sessions["npc"].system_prompt
        assert "[LORE]" not in npc_prompt

        # Others should still have it
        narrator_prompt = orch.sessions["narrator"].system_prompt
        assert "The Shattered Reach" in narrator_prompt


# ===========================================================================
# Lore formatting — unit tests for the formatting function
# ===========================================================================


class TestFormatLoreContext:
    """Unit tests for the lore formatting function."""

    def test_format_lore_exists(self):
        """A format_lore_context function should exist."""
        from sidequest.genre.lore import format_lore_context  # noqa: F401

    def test_format_includes_world_name(self):
        """Formatted lore includes the world name."""
        from sidequest.genre.lore import format_lore_context

        lore = _make_lore()
        result = format_lore_context(lore)
        assert "The Shattered Reach" in result

    def test_format_includes_history(self):
        """Formatted lore includes history."""
        from sidequest.genre.lore import format_lore_context

        lore = _make_lore()
        result = format_lore_context(lore)
        assert "civil war" in result.lower()

    def test_format_includes_cosmology(self):
        """Formatted lore includes cosmology."""
        from sidequest.genre.lore import format_lore_context

        lore = _make_lore()
        result = format_lore_context(lore)
        assert "Pale Fire" in result

    def test_format_includes_geography(self):
        """Formatted lore includes geography."""
        from sidequest.genre.lore import format_lore_context

        lore = _make_lore()
        result = format_lore_context(lore)
        assert "river valley" in result.lower()

    def test_format_omits_empty_sections(self):
        """Empty fields are not included in formatted output."""
        from sidequest.genre.lore import format_lore_context

        lore = Lore(world_name="Testland")
        result = format_lore_context(lore)
        assert "Testland" in result
        assert "History" not in result
        assert "Cosmology" not in result
        assert "Geography" not in result

    def test_format_with_header(self):
        """Formatted output uses a [LORE] header."""
        from sidequest.genre.lore import format_lore_context

        lore = _make_lore()
        result = format_lore_context(lore)
        assert result.startswith("[LORE]")


class TestFormatFactionsContext:
    """Unit tests for faction formatting."""

    def test_format_factions_exists(self):
        """A format_factions_context function should exist."""
        from sidequest.genre.lore import format_factions_context  # noqa: F401

    def test_format_factions_includes_names(self):
        """Faction names appear in formatted output."""
        from sidequest.genre.lore import format_factions_context

        factions = _make_lore().factions
        result = format_factions_context(factions)
        assert "The Merchant Consortium" in result
        assert "The Order of the Ashen Veil" in result

    def test_format_factions_includes_descriptions(self):
        """Faction descriptions appear in formatted output."""
        from sidequest.genre.lore import format_factions_context

        factions = _make_lore().factions
        result = format_factions_context(factions)
        assert "Iron Accord" in result

    def test_format_factions_includes_dispositions(self):
        """Faction dispositions appear in formatted output."""
        from sidequest.genre.lore import format_factions_context

        factions = _make_lore().factions
        result = format_factions_context(factions)
        assert "wary" in result.lower()
        assert "hostile" in result.lower()

    def test_format_factions_header(self):
        """Faction output uses a [FACTIONS] header."""
        from sidequest.genre.lore import format_factions_context

        factions = _make_lore().factions
        result = format_factions_context(factions)
        assert result.startswith("[FACTIONS]")

    def test_format_empty_factions_returns_empty(self):
        """Empty faction list returns empty string."""
        from sidequest.genre.lore import format_factions_context

        result = format_factions_context([])
        assert result == ""


# ===========================================================================
# Edge cases
# ===========================================================================


class TestLoreInjectionEdgeCases:
    """Paranoid edge cases — the Igor family tradition demands thoroughness."""

    def test_no_genre_pack_no_lore(self):
        """Without a genre pack, no sessions exist (lazy genre binding)."""
        orch = Orchestrator(state=_mock_game_state())
        # Story 58-2: sessions are deferred until bind_genre()
        assert len(orch.sessions) == 0
        # Composer exists but has no genre, so no lore
        assert orch.composer._genre_pack is None

    def test_genre_pack_with_minimal_lore(self):
        """A lore with only world_name produces an empty lore section (no fragments)."""
        lore = Lore(world_name="Barren Lands")
        pack = _make_genre_pack(lore=lore)
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["narrator"].system_prompt
        # With only world_name and no history/cosmology/geography,
        # the static retriever returns no fragments so the lore section is empty
        assert '<section name="lore"' in prompt

    def test_lore_does_not_duplicate_genre_context(self):
        """Lore section is separate from genre context — no duplication."""
        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["narrator"].system_prompt
        # Should have exactly one genre_tone section and one lore section
        assert prompt.count('<section name="genre_tone"') == 1
        assert prompt.count('<section name="lore"') == 1

    def test_lore_with_special_characters_preserved(self):
        """Lore with special characters (em dashes, quotes) preserved verbatim."""
        lore = _make_lore(
            history="The king said — 'No more!' — and the realm shattered."
        )
        pack = _make_genre_pack(lore=lore)
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["narrator"].system_prompt
        assert "— 'No more!' —" in prompt

    def test_many_factions_all_present_in_npc_prompt(self):
        """All factions appear even when there are many."""
        factions = [
            Faction(
                name=f"Faction {i}",
                description=f"Description {i}",
                disposition="neutral",
            )
            for i in range(10)
        ]
        lore = _make_lore(factions=factions)
        pack = _make_genre_pack(lore=lore)
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["npc"].system_prompt
        for i in range(10):
            assert f"Faction {i}" in prompt

    def test_base_prompt_preserved_with_lore(self):
        """Base system prompts are not damaged by lore injection."""

        pack = _make_genre_pack()
        orch = Orchestrator(state=_mock_game_state(), genre_pack=pack)
        prompt = orch.sessions["narrator"].system_prompt
        assert "You are the NARRATOR agent" in prompt
