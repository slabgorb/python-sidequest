"""Tests for the LLM-based intent router.

Story E1-6: LLM-based intent router
TDD RED phase — all tests should fail until the router is implemented.

Acceptance criteria:
  AC1: IntentRoute model captures routing decision (primary agent, optional
       secondary agents, intent label, confidence, art trigger)
  AC2: IntentRouter.classify() returns an IntentRoute from player input + game state
  AC3: Router correctly classifies combat, dialogue, exploration, inventory,
       and world-query intents
  AC4: Router supports multi-agent routing (e.g., combat + narrator for dramatic fights)
  AC5: Router determines when to trigger art generation
  AC6: IntentRouter integrates with the Orchestrator (replaces keyword _route)
  AC7: Router handles ambiguous/edge-case input gracefully
"""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from sidequest.agents.intent_router import (
    IntentRoute,
    IntentRouter,
    Intent,
)
from sidequest.game.state import GameState
from sidequest.game.character import Character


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
def router() -> IntentRouter:
    return IntentRouter()


def _mock_llm_response(intent: str, agents: list[str], **extra) -> str:
    """Build a fake LLM JSON response for mocking."""
    payload = {
        "intent": intent,
        "agents": agents,
        "confidence": extra.get("confidence", 0.9),
        "reasoning": extra.get("reasoning", "test"),
        "trigger_art": extra.get("trigger_art", False),
    }
    return json.dumps(payload)


# ---------------------------------------------------------------------------
# AC1: IntentRoute model
# ---------------------------------------------------------------------------


class TestIntentRouteModel:
    """AC1: IntentRoute captures the full routing decision."""

    def test_create_basic_route(self):
        route = IntentRoute(
            intent=Intent.COMBAT,
            agents=["combat"],
            confidence=0.95,
            reasoning="Player wants to attack",
        )
        assert route.intent == Intent.COMBAT
        assert route.agents == ["combat"]
        assert route.confidence == 0.95
        assert route.reasoning == "Player wants to attack"

    def test_default_trigger_art_is_false(self):
        route = IntentRoute(
            intent=Intent.EXPLORATION,
            agents=["narrator"],
            confidence=0.8,
            reasoning="Moving around",
        )
        assert route.trigger_art is False

    def test_trigger_art_can_be_true(self):
        route = IntentRoute(
            intent=Intent.EXPLORATION,
            agents=["narrator"],
            confidence=0.85,
            reasoning="Entering a dramatic new area",
            trigger_art=True,
        )
        assert route.trigger_art is True

    def test_multi_agent_route(self):
        route = IntentRoute(
            intent=Intent.COMBAT,
            agents=["combat", "narrator"],
            confidence=0.9,
            reasoning="Dramatic fight scene",
        )
        assert len(route.agents) == 2
        assert "combat" in route.agents
        assert "narrator" in route.agents

    def test_primary_agent_property(self):
        """The first agent in the list is the primary handler."""
        route = IntentRoute(
            intent=Intent.DIALOGUE,
            agents=["npc", "narrator"],
            confidence=0.88,
            reasoning="Complex conversation",
        )
        assert route.primary_agent == "npc"

    def test_confidence_must_be_between_0_and_1(self):
        with pytest.raises(ValueError):
            IntentRoute(
                intent=Intent.COMBAT,
                agents=["combat"],
                confidence=1.5,
                reasoning="Invalid confidence",
            )

    def test_agents_must_not_be_empty(self):
        with pytest.raises(ValueError):
            IntentRoute(
                intent=Intent.COMBAT,
                agents=[],
                confidence=0.9,
                reasoning="No agents",
            )

    def test_agents_must_be_valid_names(self):
        """Only known agent names are accepted."""
        with pytest.raises(ValueError):
            IntentRoute(
                intent=Intent.COMBAT,
                agents=["nonexistent_agent"],
                confidence=0.9,
                reasoning="Bad agent name",
            )


# ---------------------------------------------------------------------------
# AC1 (continued): Intent enum
# ---------------------------------------------------------------------------


class TestIntentEnum:
    """AC1: Intent enum covers all game action categories."""

    def test_combat_intent_exists(self):
        assert Intent.COMBAT.value == "combat"

    def test_dialogue_intent_exists(self):
        assert Intent.DIALOGUE.value == "dialogue"

    def test_exploration_intent_exists(self):
        assert Intent.EXPLORATION.value == "exploration"

    def test_inventory_intent_exists(self):
        assert Intent.INVENTORY.value == "inventory"

    def test_world_query_intent_exists(self):
        assert Intent.WORLD_QUERY.value == "world_query"

    def test_meta_intent_exists(self):
        """Meta covers out-of-game actions like checking stats or asking rules."""
        assert Intent.META.value == "meta"


# ---------------------------------------------------------------------------
# AC2: IntentRouter.classify() basic contract
# ---------------------------------------------------------------------------


class TestIntentRouterClassify:
    """AC2: Router takes player input + state and returns IntentRoute."""

    def test_classify_returns_intent_route(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response(
                "combat", ["combat"], confidence=0.95
            )
            result = router.classify("I attack the goblin", game_state)
            assert isinstance(result, IntentRoute)

    def test_classify_passes_player_input_to_llm(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("exploration", ["narrator"])
            router.classify("I look around the room", game_state)
            call_args = mock_llm.call_args[0][0]
            assert "I look around the room" in call_args

    def test_classify_passes_game_state_context_to_llm(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("exploration", ["narrator"])
            router.classify("I look around", game_state)
            call_args = mock_llm.call_args[0][0]
            assert "tavern" in call_args.lower()

    def test_classify_passes_character_info_to_llm(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("exploration", ["narrator"])
            router.classify("I look around", game_state)
            call_args = mock_llm.call_args[0][0]
            assert "Elara" in call_args

    def test_classify_includes_system_prompt(self, router):
        """Router builds a classification prompt with instructions."""
        prompt = router.build_classification_prompt("test input", GameState())
        assert "intent" in prompt.lower()
        assert "json" in prompt.lower()


# ---------------------------------------------------------------------------
# AC3: Correct intent classification
# ---------------------------------------------------------------------------


class TestIntentClassification:
    """AC3: Router maps natural language to the right intent."""

    def test_combat_attack(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("combat", ["combat"])
            route = router.classify("I swing my sword at the bandit", game_state)
            assert route.intent == Intent.COMBAT

    def test_combat_spell(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("combat", ["combat"])
            route = router.classify(
                "I cast fireball at the group of enemies", game_state
            )
            assert route.intent == Intent.COMBAT

    def test_dialogue_talk(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("dialogue", ["npc"])
            route = router.classify("I ask the bartender about the rumors", game_state)
            assert route.intent == Intent.DIALOGUE

    def test_dialogue_persuade(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("dialogue", ["npc"])
            route = router.classify(
                "I try to convince the guard to let us pass", game_state
            )
            assert route.intent == Intent.DIALOGUE

    def test_exploration_move(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("exploration", ["narrator"])
            route = router.classify("I walk toward the ancient ruins", game_state)
            assert route.intent == Intent.EXPLORATION

    def test_exploration_investigate(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("exploration", ["narrator"])
            route = router.classify(
                "I examine the strange runes on the wall", game_state
            )
            assert route.intent == Intent.EXPLORATION

    def test_inventory_check(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("inventory", ["world_state"])
            route = router.classify("What do I have in my bag?", game_state)
            assert route.intent == Intent.INVENTORY

    def test_inventory_use_item(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("inventory", ["world_state"])
            route = router.classify("I drink the healing potion", game_state)
            assert route.intent == Intent.INVENTORY

    def test_world_query(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("world_query", ["world_state"])
            route = router.classify("Where am I right now?", game_state)
            assert route.intent == Intent.WORLD_QUERY

    def test_meta_rules_question(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("meta", ["narrator"])
            route = router.classify("How does grappling work?", game_state)
            assert route.intent == Intent.META


# ---------------------------------------------------------------------------
# AC4: Multi-agent routing
# ---------------------------------------------------------------------------


class TestMultiAgentRouting:
    """AC4: Router can assign multiple agents to collaborate."""

    def test_dramatic_combat_routes_to_combat_and_narrator(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("combat", ["combat", "narrator"])
            route = router.classify(
                "I leap from the balcony and plunge my blade into the dragon's back",
                game_state,
            )
            assert "combat" in route.agents
            assert "narrator" in route.agents

    def test_dialogue_with_world_state_update(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response(
                "dialogue", ["npc", "world_state"]
            )
            route = router.classify(
                "I negotiate a trade deal with the merchant — offering my gems for passage",
                game_state,
            )
            assert "npc" in route.agents
            assert "world_state" in route.agents

    def test_primary_agent_is_first_in_list(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("combat", ["combat", "narrator"])
            route = router.classify("I attack while shouting a battle cry", game_state)
            assert route.primary_agent == "combat"


# ---------------------------------------------------------------------------
# AC5: Art trigger
# ---------------------------------------------------------------------------


class TestArtTrigger:
    """AC5: Router decides when to trigger art generation."""

    def test_entering_new_area_triggers_art(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response(
                "exploration", ["narrator"], trigger_art=True
            )
            route = router.classify(
                "I push open the heavy doors and step into the grand cathedral",
                game_state,
            )
            assert route.trigger_art is True

    def test_routine_action_does_not_trigger_art(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response(
                "dialogue", ["npc"], trigger_art=False
            )
            route = router.classify("I ask the barkeep for another ale", game_state)
            assert route.trigger_art is False

    def test_dramatic_combat_triggers_art(self, router, game_state):
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response(
                "combat", ["combat", "narrator"], trigger_art=True
            )
            route = router.classify(
                "I challenge the warlord to single combat in front of the army",
                game_state,
            )
            assert route.trigger_art is True


# ---------------------------------------------------------------------------
# AC6: Orchestrator integration
# ---------------------------------------------------------------------------


class TestOrchestratorIntegration:
    """AC6: IntentRouter replaces the keyword-based _route in Orchestrator."""

    def test_router_agent_mapping_matches_orchestrator_sessions(self):
        """All agent names the router can return must exist in the orchestrator."""
        from sidequest.agents.intent_router import VALID_AGENTS

        orchestrator_agents = {"narrator", "combat", "npc", "world_state", "chase"}
        assert VALID_AGENTS == orchestrator_agents

    def test_intent_to_agent_default_mapping(self):
        """Each intent has a sensible default primary agent."""
        from sidequest.agents.intent_router import DEFAULT_AGENT_FOR_INTENT

        assert DEFAULT_AGENT_FOR_INTENT[Intent.COMBAT] == "combat"
        assert DEFAULT_AGENT_FOR_INTENT[Intent.DIALOGUE] == "npc"
        assert DEFAULT_AGENT_FOR_INTENT[Intent.EXPLORATION] == "narrator"
        assert DEFAULT_AGENT_FOR_INTENT[Intent.INVENTORY] == "world_state"
        assert DEFAULT_AGENT_FOR_INTENT[Intent.WORLD_QUERY] == "world_state"
        assert DEFAULT_AGENT_FOR_INTENT[Intent.META] == "narrator"


# ---------------------------------------------------------------------------
# AC7: Edge cases and error handling
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """AC7: Router handles ambiguous and malformed input gracefully."""

    def test_empty_input_returns_exploration_default(self, router, game_state):
        """Empty input defaults to exploration/narrator."""
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response("exploration", ["narrator"])
            route = router.classify("", game_state)
            assert route.intent == Intent.EXPLORATION

    def test_gibberish_input_returns_route(self, router, game_state):
        """Gibberish shouldn't crash — returns a low-confidence route."""
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = _mock_llm_response(
                "exploration", ["narrator"], confidence=0.3
            )
            route = router.classify("asdfghjkl", game_state)
            assert isinstance(route, IntentRoute)
            assert route.confidence < 0.5

    def test_malformed_llm_json_falls_back(self, router, game_state):
        """If the LLM returns garbage, router falls back to narrator/exploration."""
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = "this is not valid json at all"
            route = router.classify("I do something", game_state)
            assert route.intent == Intent.EXPLORATION
            assert route.primary_agent == "narrator"

    def test_llm_missing_fields_falls_back(self, router, game_state):
        """LLM returns JSON but missing required fields."""
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = json.dumps({"intent": "combat"})
            route = router.classify("I attack", game_state)
            # Should still produce a valid route, filling in defaults
            assert isinstance(route, IntentRoute)

    def test_llm_returns_unknown_intent_falls_back(self, router, game_state):
        """LLM returns an intent name we don't recognize."""
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = json.dumps(
                {
                    "intent": "unknown_thing",
                    "agents": ["narrator"],
                    "confidence": 0.5,
                    "reasoning": "confused",
                }
            )
            route = router.classify("something weird", game_state)
            assert route.intent == Intent.EXPLORATION
            assert route.primary_agent == "narrator"

    def test_llm_returns_invalid_agent_falls_back(self, router, game_state):
        """LLM references an agent that doesn't exist."""
        with patch.object(router, "_call_llm") as mock_llm:
            mock_llm.return_value = json.dumps(
                {
                    "intent": "combat",
                    "agents": ["nonexistent"],
                    "confidence": 0.9,
                    "reasoning": "bad agent",
                }
            )
            route = router.classify("I attack", game_state)
            # Should fall back to the default agent for the intent
            assert route.primary_agent in {"combat", "narrator", "npc", "world_state"}


# ---------------------------------------------------------------------------
# Classification prompt structure
# ---------------------------------------------------------------------------


class TestClassificationPrompt:
    """The classification prompt sent to the LLM is well-structured."""

    def test_prompt_lists_available_intents(self, router):
        prompt = router.build_classification_prompt("test", GameState())
        for intent in Intent:
            assert intent.value in prompt

    def test_prompt_lists_available_agents(self, router):
        prompt = router.build_classification_prompt("test", GameState())
        for agent in ("narrator", "combat", "npc", "world_state"):
            assert agent in prompt

    def test_prompt_requests_json_format(self, router):
        prompt = router.build_classification_prompt("test", GameState())
        assert "json" in prompt.lower()

    def test_prompt_includes_location(self, router):
        state = GameState(location="The Whispering Woods")
        prompt = router.build_classification_prompt("test", state)
        assert "Whispering Woods" in prompt

    def test_prompt_includes_player_input(self, router):
        prompt = router.build_classification_prompt(
            "I search the chest for traps", GameState()
        )
        assert "I search the chest for traps" in prompt
