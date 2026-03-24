"""Tests for NPC agent context routing — story 19-11.

Bug: _build_agent_context("npc") passes the player character to
format_npc_context() instead of the target NPC.  The IntentRouter also
doesn't identify which NPC the player is addressing.

These tests define the expected behaviour:
  1. IntentRouter (or orchestrator) identifies target NPC from player input
  2. _build_agent_context("npc") receives the correct NPC object
  3. NPC context includes the target NPC's personality, disposition, dialogue history
  4. When no specific NPC is identified, falls back gracefully
  5. Multiple NPCs in scene — correct one selected based on player input
  6. NPC context formatted via format_npc_context(npc) not format_npc_context(player_char)
"""

from __future__ import annotations

from sidequest.agents.intent_router import IntentRoute, IntentRouter, Intent
from sidequest.agents.npc import format_npc_context
from sidequest.game.character import Character
from sidequest.game.npc import NPC
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.state import GameState
from sidequest.orchestrator import Orchestrator


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_npc(name: str, **kwargs) -> NPC:
    """Create an NPC with sensible defaults."""
    defaults = dict(
        role="merchant",
        personality=f"{name}'s personality",
        backstory=f"{name}'s backstory",
        description=f"A notable figure known as {name}",
        disposition=5,
        attitude="neutral",
    )
    defaults.update(kwargs)
    return NPC(name=name, **defaults)


def _make_state_with_npcs(*npc_names: str, player_name: str = "Hero") -> GameState:
    """Build a GameState with a player character and named NPCs."""
    state = GameState(
        characters=[Character(name=player_name, char_class="Fighter", race="Human")],
        location="The Rusty Anchor tavern",
        time_of_day="evening",
    )
    for name in npc_names:
        state.npc_registry.add(_make_npc(name))
    return state


# ---------------------------------------------------------------------------
# 1. IntentRouter identifies target NPC from player input
# ---------------------------------------------------------------------------


class TestIntentRouterNpcIdentification:
    """IntentRoute should carry a target_npc field when dialogue is detected."""

    def test_route_carries_target_npc_field(self, mock_orchestrator_with_prompt_builder):
        """IntentRoute model must have a target_npc attribute."""
        route = IntentRoute(
            intent=Intent.DIALOGUE,
            agents=["npc"],
            confidence=0.8,
            reasoning="Dialogue with Greta",
            target_npc="Greta",
        )
        assert route.target_npc == "Greta"

    def test_target_npc_defaults_to_none(self, mock_orchestrator_with_prompt_builder):
        """When no NPC is identified, target_npc should be None."""
        route = IntentRoute(
            intent=Intent.DIALOGUE,
            agents=["npc"],
            confidence=0.8,
            reasoning="Generic dialogue",
        )
        assert route.target_npc is None

    def test_router_extracts_npc_name_from_input(self, mock_orchestrator_with_prompt_builder):
        """IntentRouter should match NPC names present in game state."""
        state = _make_state_with_npcs("Greta", "Borin")
        router = IntentRouter()
        route = router.classify("I want to talk to Greta", state)
        # Route should identify Greta as the target NPC
        assert route.target_npc == "Greta"

    def test_router_case_insensitive_npc_match(self, mock_orchestrator_with_prompt_builder):
        """NPC name matching should be case-insensitive."""
        state = _make_state_with_npcs("Greta")
        router = IntentRouter()
        route = router.classify("ask greta about the rumours", state)
        assert route.target_npc == "Greta"


# ---------------------------------------------------------------------------
# 2. _build_agent_context("npc") receives the correct NPC object
# ---------------------------------------------------------------------------


class TestBuildAgentContextNpc:
    """_build_agent_context must pass the target NPC, not the player character."""

    def test_npc_context_contains_npc_personality_not_player(self, mock_orchestrator_with_prompt_builder):
        """The NPC context block should contain the NPC's personality, not the player's."""
        state = _make_state_with_npcs("Greta")
        # Give the player character a distinct personality so we can tell them apart
        state.characters[0].personality = "Player personality — brave and bold"

        greta = state.npc_registry.npcs[0]
        greta.personality = "Greta is suspicious and tight-lipped"

        orchestrator = mock_orchestrator_with_prompt_builder
        orchestrator.state = state
        orchestrator.prompt_builder.state = state
        orchestrator.genre_pack = None

        # Simulate a route that targets Greta
        context = orchestrator._build_agent_context("npc", "talk to Greta")

        assert "Greta is suspicious and tight-lipped" in context
        assert "Player personality — brave and bold" not in context

    def test_npc_context_uses_npc_name(self, mock_orchestrator_with_prompt_builder):
        """Context should show the NPC's name, not the player character's."""
        state = _make_state_with_npcs("Borin", player_name="Hero")

        orchestrator = mock_orchestrator_with_prompt_builder
        orchestrator.state = state
        orchestrator.prompt_builder.state = state
        orchestrator.genre_pack = None

        context = orchestrator._build_agent_context("npc", "speak with Borin")
        # The NPC section should feature Borin, not the player "Hero"
        assert "Borin" in context


# ---------------------------------------------------------------------------
# 3. NPC context includes personality, disposition, dialogue history
# ---------------------------------------------------------------------------


class TestNpcContextContent:
    """NPC context sent to the agent must include NPC-specific rich data."""

    def test_includes_personality(self, mock_orchestrator_with_prompt_builder):
        npc = _make_npc("Greta", personality="Wary and calculating")
        ctx = format_npc_context(npc)
        assert "Wary and calculating" in ctx

    def test_includes_disposition(self, mock_orchestrator_with_prompt_builder):
        """Disposition or attitude should be present in context."""
        npc = _make_npc("Greta", disposition=15, attitude="friendly")
        ctx = format_npc_context(npc)
        # Either numeric disposition or attitude string should appear
        assert "friendly" in ctx.lower() or "15" in ctx

    def test_includes_dialogue_history_from_narrative_state(self, mock_orchestrator_with_prompt_builder):
        """NPC's narrative state (situation, goals) should appear."""
        npc = _make_npc(
            "Greta",
            narrative_state=NarrativeState(
                situation="Hiding stolen goods under the bar",
                emotional_state="Anxious",
                goals=["Avoid suspicion", "Sell the goods tonight"],
            ),
        )
        ctx = format_npc_context(npc)
        assert "Hiding stolen goods" in ctx
        assert "Anxious" in ctx
        assert "Avoid suspicion" in ctx

    def test_includes_relationships(self, mock_orchestrator_with_prompt_builder):
        npc = _make_npc(
            "Greta",
            relationships=[
                Relationship(target="Borin", description="Owes him money"),
            ],
        )
        ctx = format_npc_context(npc)
        assert "Borin" in ctx
        assert "Owes him money" in ctx


# ---------------------------------------------------------------------------
# 4. Graceful fallback when NPC is not identified
# ---------------------------------------------------------------------------


class TestNpcContextFallback:
    """When no specific NPC can be identified, the system should fall back."""

    def test_fallback_uses_full_state_not_player_char(self, mock_orchestrator_with_prompt_builder):
        """When no NPC is identified, fall back to state.to_json(), not player char context."""
        state = _make_state_with_npcs("Greta", "Borin", player_name="Hero")
        state.characters[0].personality = "Player personality — brave and bold"

        orchestrator = mock_orchestrator_with_prompt_builder
        orchestrator.state = state
        orchestrator.prompt_builder.state = state
        orchestrator.genre_pack = None

        # Ambiguous input — no NPC name mentioned
        context = orchestrator._build_agent_context("npc", "I greet the stranger")

        # Should NOT contain format_npc_context(player_char) output
        # Instead should fall back to state.to_json() or equivalent
        assert "Player personality — brave and bold" not in context or "npc_registry" in context

    def test_fallback_route_target_npc_is_none(self, mock_orchestrator_with_prompt_builder):
        """A fallback route should have target_npc=None."""
        state = _make_state_with_npcs("Greta")
        router = IntentRouter()
        # Input that doesn't name any NPC
        route = router.classify("look around the room", state)
        assert route.target_npc is None


# ---------------------------------------------------------------------------
# 5. Multiple NPCs — correct one selected
# ---------------------------------------------------------------------------


class TestMultipleNpcSelection:
    """With multiple NPCs in scene, the correct one is selected by name."""

    def test_selects_correct_npc_among_many(self, mock_orchestrator_with_prompt_builder):
        """When Borin and Greta are present, 'talk to Borin' targets Borin."""
        state = _make_state_with_npcs("Greta", "Borin")
        state.npc_registry.npcs[0].personality = "Greta: suspicious"
        state.npc_registry.npcs[1].personality = "Borin: jovial"

        orchestrator = mock_orchestrator_with_prompt_builder
        orchestrator.state = state
        orchestrator.prompt_builder.state = state
        orchestrator.genre_pack = None

        context = orchestrator._build_agent_context("npc", "talk to Borin")
        assert "Borin: jovial" in context
        # Greta's context should NOT be the primary NPC block
        assert "Greta: suspicious" not in context or "npc_registry" in context

    def test_selects_npc_by_partial_reference(self, mock_orchestrator_with_prompt_builder):
        """Player mentions an NPC by partial name or role reference."""
        state = _make_state_with_npcs("Greta", "Borin")
        router = IntentRouter()
        # "the merchant" — Greta's role is merchant
        state.npc_registry.npcs[0].role = "barkeep"
        state.npc_registry.npcs[1].role = "merchant"
        route = router.classify("ask the merchant about prices", state)
        # Should identify Borin (the merchant)
        assert route.target_npc == "Borin"


# ---------------------------------------------------------------------------
# 6. format_npc_context(npc) not format_npc_context(player_char)
# ---------------------------------------------------------------------------


class TestContextFormattingUsesNpc:
    """The orchestrator must call format_npc_context with an NPC, not player char."""

    def test_npc_context_has_npc_marker(self, mock_orchestrator_with_prompt_builder):
        """format_npc_context output starts with the NPC comment marker."""
        npc = _make_npc("Greta")
        ctx = format_npc_context(npc)
        assert "<!-- START: npc -->" in ctx

    def test_player_char_not_used_as_npc_context(self, mock_orchestrator_with_prompt_builder):
        """End-to-end: _build_agent_context("npc") must not format player char as NPC."""
        state = _make_state_with_npcs("Greta", player_name="Hero")
        hero = state.characters[0]
        hero.personality = "Heroic and fearless"
        hero.description = "A tall warrior with a scar"

        greta = state.npc_registry.npcs[0]
        greta.personality = "Cunning tavern owner"
        greta.description = "A stout woman with sharp eyes"

        orchestrator = mock_orchestrator_with_prompt_builder
        orchestrator.state = state
        orchestrator.prompt_builder.state = state
        orchestrator.genre_pack = None

        context = orchestrator._build_agent_context("npc", "talk to Greta")

        # Must contain NPC data
        assert "Cunning tavern owner" in context
        assert "stout woman" in context

        # Must NOT contain player character data formatted as the NPC block
        assert "Heroic and fearless" not in context
        assert "tall warrior with a scar" not in context
