"""Tests for 7-6: Intent router wiring into Orchestrator.

Replaces keyword matching with LLM-based routing via IntentRouter.

Acceptance criteria:
  AC1: Orchestrator uses IntentRouter instead of keyword matching
  AC2: IntentRouter classifies intents: combat, dialogue, exploration, examine
  AC3: Fallback to narrator agent when intent is unclear
  AC4: Intent routing is configurable per genre pack
"""

from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.agents.intent_router import (
    Intent,
    IntentRoute,
    IntentRouter,
)
from sidequest.game.state import GameState
from sidequest.game.character import Character
from sidequest.orchestrator import Orchestrator


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def game_state() -> GameState:
    return GameState(
        characters=[
            Character(name="Elara", char_class="Cleric", race="Half-Elf", level=3),
        ],
        location="A dimly lit tavern",
        time_of_day="evening",
    )


@pytest.fixture
def genre_pack():
    """Minimal genre pack for testing."""
    from sidequest.genre.models import (
        GenrePack,
        PackMeta,
        Lore,
        RulesConfig,
        PromptExtensions,
    )

    return GenrePack(
        meta=PackMeta(name="test", version="0.1.0", description="Test pack"),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
    )


def _make_orchestrator(game_state, genre_pack=None) -> Orchestrator:
    """Build an Orchestrator without launching real agents."""
    if genre_pack is None:
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )

        genre_pack = GenrePack(
            meta=PackMeta(name="test", version="0.1.0", description="Test pack"),
            lore=Lore(world_name="Testland"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
        )
    return Orchestrator(state=game_state, genre_pack=genre_pack)


# ---------------------------------------------------------------------------
# AC1: Orchestrator uses IntentRouter instead of keyword matching
# ---------------------------------------------------------------------------


class TestOrchestratorUsesIntentRouter:
    """AC1: Orchestrator._route() delegates to IntentRouter.classify()."""

    def test_orchestrator_has_intent_router_attribute(self, game_state):
        """Orchestrator should hold an IntentRouter instance."""
        orch = _make_orchestrator(game_state)
        assert hasattr(orch, "intent_router"), (
            "Orchestrator must have an 'intent_router' attribute"
        )
        assert isinstance(orch.intent_router, IntentRouter)

    def test_route_returns_intent_route_not_string(self, game_state):
        """_route() should return an IntentRoute, not a bare agent name string."""
        orch = _make_orchestrator(game_state)
        with patch.object(orch.intent_router, "classify") as mock_classify:
            mock_classify.return_value = IntentRoute(
                intent=Intent.COMBAT,
                agents=["combat"],
                confidence=0.9,
                reasoning="test",
            )
            result = orch._route("I attack the goblin")
            assert isinstance(result, IntentRoute), (
                "_route() must return IntentRoute, not a string"
            )

    def test_route_calls_classify_with_player_input(self, game_state):
        """_route() must pass player input to IntentRouter.classify()."""
        orch = _make_orchestrator(game_state)
        with patch.object(orch.intent_router, "classify") as mock_classify:
            mock_classify.return_value = IntentRoute(
                intent=Intent.EXPLORATION,
                agents=["narrator"],
                confidence=0.8,
                reasoning="test",
            )
            orch._route("I search the room")
            mock_classify.assert_called_once()
            call_args = mock_classify.call_args
            assert call_args[0][0] == "I search the room"

    def test_route_passes_game_state_to_classify(self, game_state):
        """_route() must pass current game state to the router."""
        orch = _make_orchestrator(game_state)
        with patch.object(orch.intent_router, "classify") as mock_classify:
            mock_classify.return_value = IntentRoute(
                intent=Intent.EXPLORATION,
                agents=["narrator"],
                confidence=0.8,
                reasoning="test",
            )
            orch._route("I look around")
            call_args = mock_classify.call_args
            assert call_args[0][1] is orch.state

    def test_handle_player_input_uses_intent_route_primary_agent(self, game_state):
        """handle_player_input() should route to IntentRoute.primary_agent."""
        orch = _make_orchestrator(game_state)
        route = IntentRoute(
            intent=Intent.DIALOGUE,
            agents=["npc"],
            confidence=0.85,
            reasoning="conversation",
        )
        with patch.object(orch.intent_router, "classify", return_value=route):
            # Mock the agent session send to avoid real CLI calls
            orch.sessions["npc"].send = AsyncMock(return_value="The barkeep smiles.")
            orch.sessions["world_state"].send = AsyncMock(return_value="{}")
            _result = asyncio.run(orch.handle_player_input("I talk to the barkeep"))
            orch.sessions["npc"].send.assert_called_once()

    def test_no_keyword_matching_remains(self, game_state):
        """The old keyword-matching logic should be removed from _route()."""
        import inspect

        orch = _make_orchestrator(game_state)
        source = inspect.getsource(orch._route)
        # Old keyword lists should not appear in the method
        assert "attack" not in source.lower() or "classify" in source.lower(), (
            "_route() should use IntentRouter, not keyword matching"
        )
        assert "fight" not in source.lower() or "classify" in source.lower(), (
            "_route() should not contain keyword 'fight'"
        )


# ---------------------------------------------------------------------------
# AC2: IntentRouter classifies intents: combat, dialogue, exploration, examine
# ---------------------------------------------------------------------------


class TestExamineIntent:
    """AC2: 'examine' must be a recognized intent category."""

    def test_examine_intent_exists(self):
        """Intent enum must include EXAMINE."""
        assert hasattr(Intent, "EXAMINE"), (
            "Intent enum must have an EXAMINE member"
        )
        assert Intent.EXAMINE.value == "examine"

    def test_examine_routes_to_appropriate_agent(self):
        """Examine intent should route to an agent (narrator or world_state)."""
        from sidequest.agents.intent_router import DEFAULT_AGENT_FOR_INTENT

        assert Intent.EXAMINE in DEFAULT_AGENT_FOR_INTENT, (
            "EXAMINE must have a default agent mapping"
        )
        # Examine is about inspecting things — narrator describes, world_state knows facts
        assert DEFAULT_AGENT_FOR_INTENT[Intent.EXAMINE] in {"narrator", "world_state"}

    def test_classify_examine_input(self, game_state):
        """Router should classify 'examine' style input correctly."""
        router = IntentRouter()
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = json.dumps({
                "intent": "examine",
                "agents": ["narrator"],
                "confidence": 0.85,
                "reasoning": "Player wants to inspect something",
            })
            route = router.classify("I examine the strange artifact on the pedestal", game_state)
            assert route.intent == Intent.EXAMINE

    def test_all_required_intents_present(self):
        """AC2 requires combat, dialogue, exploration, examine at minimum."""
        required = {"combat", "dialogue", "exploration", "examine"}
        actual = {i.value for i in Intent}
        assert required.issubset(actual), (
            f"Missing required intents: {required - actual}"
        )


# ---------------------------------------------------------------------------
# AC3: Fallback to narrator agent when intent is unclear
# ---------------------------------------------------------------------------


class TestFallbackToNarrator:
    """AC3: Unclear intent routes to narrator agent."""

    def test_low_confidence_falls_back_to_narrator(self, game_state):
        """When confidence is below threshold, route to narrator."""
        orch = _make_orchestrator(game_state)
        low_confidence_route = IntentRoute(
            intent=Intent.COMBAT,
            agents=["combat"],
            confidence=0.2,
            reasoning="very unclear",
        )
        with patch.object(orch.intent_router, "classify", return_value=low_confidence_route):
            route = orch._route("hmm maybe something")
            # Low confidence should override to narrator fallback
            assert route.primary_agent == "narrator", (
                "Low-confidence routes must fall back to narrator"
            )

    def test_malformed_llm_output_falls_back_to_narrator(self, game_state):
        """When LLM returns garbage, orchestrator routes to narrator."""
        orch = _make_orchestrator(game_state)
        with patch.object(orch.intent_router, "_call_llm", return_value="not json"):
            route = orch._route("asdfghjkl")
            assert route.primary_agent == "narrator"

    def test_fallback_route_has_narrator_as_primary(self):
        """The fallback route itself must use narrator."""
        from sidequest.agents.intent_router import _fallback_route

        fallback = _fallback_route()
        assert fallback.primary_agent == "narrator"

    def test_handle_player_input_uses_narrator_on_fallback(self, game_state):
        """End-to-end: unclear input → narrator agent gets the message."""
        orch = _make_orchestrator(game_state)
        fallback_route = IntentRoute(
            intent=Intent.EXPLORATION,
            agents=["narrator"],
            confidence=0.3,
            reasoning="Fallback",
        )
        with patch.object(orch.intent_router, "classify", return_value=fallback_route):
            orch.sessions["narrator"].send = AsyncMock(return_value="You stand confused.")
            orch.sessions["world_state"].send = AsyncMock(return_value="{}")
            _result = asyncio.run(orch.handle_player_input("zzzzz"))
            orch.sessions["narrator"].send.assert_called_once()


# ---------------------------------------------------------------------------
# AC4: Intent routing is configurable per genre pack
# ---------------------------------------------------------------------------


class TestGenrePackRoutingConfig:
    """AC4: Genre packs can configure intent routing behavior."""

    def test_genre_pack_has_intent_routing_field(self):
        """GenrePack model should have an intent_routing config section."""
        from sidequest.genre.models import GenrePack

        # Check the model fields include intent routing
        field_names = set(GenrePack.model_fields.keys())
        assert "intent_routing" in field_names, (
            "GenrePack must have an 'intent_routing' field for routing config"
        )

    def test_intent_routing_config_has_agent_overrides(self):
        """Intent routing config should allow overriding which agent handles each intent."""
        from sidequest.genre.models import IntentRoutingConfig

        config = IntentRoutingConfig(
            agent_overrides={"combat": "narrator"}
        )
        assert config.agent_overrides["combat"] == "narrator"

    def test_intent_routing_config_has_confidence_threshold(self):
        """Config should allow setting the fallback confidence threshold."""
        from sidequest.genre.models import IntentRoutingConfig

        config = IntentRoutingConfig(confidence_threshold=0.5)
        assert config.confidence_threshold == 0.5

    def test_intent_routing_config_has_disabled_intents(self):
        """Config should allow disabling certain intents for a genre."""
        from sidequest.genre.models import IntentRoutingConfig

        config = IntentRoutingConfig(disabled_intents=["combat"])
        assert "combat" in config.disabled_intents

    def test_orchestrator_applies_genre_agent_overrides(self, game_state, genre_pack):
        """Orchestrator should use genre pack's agent overrides when routing."""
        from sidequest.genre.models import IntentRoutingConfig

        genre_pack.intent_routing = IntentRoutingConfig(
            agent_overrides={"combat": "narrator"}
        )
        orch = _make_orchestrator(game_state, genre_pack=genre_pack)

        combat_route = IntentRoute(
            intent=Intent.COMBAT,
            agents=["combat"],
            confidence=0.9,
            reasoning="fighting",
        )
        with patch.object(orch.intent_router, "classify", return_value=combat_route):
            route = orch._route("I attack")
            # Genre override should redirect combat → narrator
            assert route.primary_agent == "narrator", (
                "Genre pack agent_overrides should redirect combat to narrator"
            )

    def test_orchestrator_applies_confidence_threshold(self, game_state, genre_pack):
        """Orchestrator should use genre pack's confidence threshold for fallback."""
        from sidequest.genre.models import IntentRoutingConfig

        genre_pack.intent_routing = IntentRoutingConfig(confidence_threshold=0.7)
        orch = _make_orchestrator(game_state, genre_pack=genre_pack)

        low_route = IntentRoute(
            intent=Intent.COMBAT,
            agents=["combat"],
            confidence=0.5,
            reasoning="uncertain",
        )
        with patch.object(orch.intent_router, "classify", return_value=low_route):
            route = orch._route("maybe attack?")
            # 0.5 < 0.7 threshold → should fall back to narrator
            assert route.primary_agent == "narrator"

    def test_orchestrator_respects_disabled_intents(self, game_state, genre_pack):
        """Disabled intents should fall back to narrator."""
        from sidequest.genre.models import IntentRoutingConfig

        genre_pack.intent_routing = IntentRoutingConfig(disabled_intents=["combat"])
        orch = _make_orchestrator(game_state, genre_pack=genre_pack)

        combat_route = IntentRoute(
            intent=Intent.COMBAT,
            agents=["combat"],
            confidence=0.95,
            reasoning="fight",
        )
        with patch.object(orch.intent_router, "classify", return_value=combat_route):
            route = orch._route("I attack the goblin")
            # Combat is disabled → should fall back to narrator
            assert route.primary_agent == "narrator"

    def test_default_config_when_no_genre_pack(self, game_state):
        """Without a genre pack, routing uses defaults (no overrides)."""
        orch = _make_orchestrator(game_state, genre_pack=None)
        combat_route = IntentRoute(
            intent=Intent.COMBAT,
            agents=["combat"],
            confidence=0.9,
            reasoning="clear combat",
        )
        with patch.object(orch.intent_router, "classify", return_value=combat_route):
            route = orch._route("I attack")
            assert route.primary_agent == "combat"

    def test_default_config_when_genre_pack_has_no_routing(self, game_state, genre_pack):
        """Genre pack without intent_routing section uses defaults."""
        # genre_pack fixture has no intent_routing set
        orch = _make_orchestrator(game_state, genre_pack=genre_pack)
        assert hasattr(orch, "intent_router")
