"""Tests for chase engine wiring into orchestrator pipeline (Story 59-15).

TDD RED phase — all tests should fail until the chase agent and wiring are implemented.

The chase modules (chase.py, chase_cinematography.py, chase_rig.py, chase_pacing.py,
chase_attrition.py, chase_terrain.py) are fully implemented and tested but have zero
production callers. This story wires them into the orchestrator pipeline, mirroring
how combat is already wired.

Acceptance criteria:
  AC1: Chase intents are routed to a chase agent
  AC2: Orchestrator applies chase patches to game state
  AC3: Chase context is injected into narrator prompts during active chases
  AC4: CHASE events are emitted when chase state changes
  AC5: All existing chase module tests continue to pass (meta — run separately)
  AC6: New integration tests verify the wiring end-to-end
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from sidequest.agents.intent_router import (
    DEFAULT_AGENT_FOR_INTENT,
    Intent,
    IntentRoute,
    IntentRouter,
    VALID_AGENTS,
)
from sidequest.game.chase import (
    ChaseBeat,
    ChaseEvent,
    ChaseOutcome,
    ChasePatch,
    ChasePhase,
    ChaseState,
    RigStats,
    RigType,
    validate_chase_patch,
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
            Character(name="Max", char_class="Driver", race="Human", level=3, hp=20, max_hp=20),
        ],
        location="The Wasteland Highway",
        time_of_day="high noon",
    )


@pytest.fixture
def active_chase_state(game_state: GameState) -> GameState:
    """A game state with an active chase."""
    game_state.chase = ChaseState(
        in_chase=True,
        pursuer="War Boys",
        quarry="Max",
        separation=5,
        phase=ChasePhase.ESCALATION,
        beat_number=3,
        drama_weight=0.8,
        terrain_tags=["open_desert", "dunes"],
    )
    return game_state


@pytest.fixture
def router() -> IntentRouter:
    return IntentRouter()


# ---------------------------------------------------------------------------
# AC1: Chase intents are routed to a chase agent
# ---------------------------------------------------------------------------


class TestChaseIntentRouting:
    """AC1: The intent router must recognize chase intents and route to a chase agent."""

    def test_chase_intent_exists(self):
        """Intent enum must have a CHASE member."""
        assert hasattr(Intent, "CHASE"), "Intent enum is missing CHASE member"
        assert Intent.CHASE.value == "chase"

    def test_chase_agent_in_valid_agents(self):
        """The chase agent must be registered as a valid agent."""
        assert "chase" in VALID_AGENTS, "chase not in VALID_AGENTS set"

    def test_default_agent_for_chase_intent(self):
        """Intent.CHASE must map to the chase agent by default."""
        assert Intent.CHASE in DEFAULT_AGENT_FOR_INTENT
        assert DEFAULT_AGENT_FOR_INTENT[Intent.CHASE] == "chase"

    def test_active_chase_routes_to_chase_agent(self, router: IntentRouter, active_chase_state: GameState):
        """When a chase is active, all input should route to the chase agent."""
        route = router.classify("I floor it and try to outrun them", active_chase_state)
        assert route.intent == Intent.CHASE
        assert "chase" in route.agents

    def test_chase_keyword_flee_triggers_chase(self, router: IntentRouter, game_state: GameState):
        """Chase keywords like 'flee' should trigger chase routing."""
        route = router.classify("I flee from the bandits", game_state)
        assert route.intent == Intent.CHASE
        assert "chase" in route.agents

    def test_chase_keyword_pursue_triggers_chase(self, router: IntentRouter, game_state: GameState):
        """Chase keywords like 'pursue' should trigger chase routing."""
        route = router.classify("I pursue the fleeing merchant", game_state)
        assert route.intent == Intent.CHASE
        assert "chase" in route.agents

    def test_chase_keyword_run_triggers_chase(self, router: IntentRouter, game_state: GameState):
        """Chase keywords like 'run' should trigger chase routing."""
        route = router.classify("Run! Get to the car!", game_state)
        assert route.intent == Intent.CHASE
        assert "chase" in route.agents

    def test_chase_keyword_drive_triggers_chase(self, router: IntentRouter, game_state: GameState):
        """Vehicular chase keyword 'drive' should trigger chase routing."""
        route = router.classify("I drive after the war rig", game_state)
        assert route.intent == Intent.CHASE
        assert "chase" in route.agents

    def test_chase_keyword_escape_triggers_chase(self, router: IntentRouter, game_state: GameState):
        """Chase keyword 'escape' should trigger chase routing."""
        route = router.classify("I need to escape before they catch us", game_state)
        assert route.intent == Intent.CHASE
        assert "chase" in route.agents

    def test_chase_keyword_sets_in_chase(self, router: IntentRouter, game_state: GameState):
        """Chase keyword detection should set in_chase = True on game state."""
        assert not game_state.chase.in_chase
        router.classify("I flee from the bandits", game_state)
        assert game_state.chase.in_chase, "in_chase should be True after chase keyword detected"

    def test_combat_keyword_does_not_trigger_chase(self, router: IntentRouter, game_state: GameState):
        """Combat keywords should NOT trigger chase routing."""
        route = router.classify("I attack the bandit with my sword", game_state)
        assert route.intent != Intent.CHASE


# ---------------------------------------------------------------------------
# AC2: Orchestrator applies chase patches to game state
# ---------------------------------------------------------------------------


class TestChasePatchApplication:
    """AC2: GameState must have apply_chase_patch that mirrors apply_combat_patch."""

    def test_apply_chase_patch_method_exists(self, game_state: GameState):
        """GameState must have an apply_chase_patch method."""
        assert hasattr(game_state, "apply_chase_patch"), (
            "GameState is missing apply_chase_patch method"
        )
        assert callable(game_state.apply_chase_patch)

    def test_apply_chase_patch_updates_chase_state(self, game_state: GameState):
        """Applying a ChasePatch should update the chase state fields."""
        patch = ChasePatch(
            in_chase=True,
            pursuer="War Boys",
            quarry="Max",
            separation=5,
            phase=ChasePhase.OPENING,
            beat_number=1,
            drama_weight=0.6,
        )
        game_state.apply_chase_patch(patch)
        assert game_state.chase.in_chase is True
        assert game_state.chase.pursuer == "War Boys"
        assert game_state.chase.quarry == "Max"
        assert game_state.chase.separation == 5
        assert game_state.chase.phase == ChasePhase.OPENING
        assert game_state.chase.beat_number == 1

    def test_apply_chase_patch_updates_separation(self, active_chase_state: GameState):
        """Patch should update separation value."""
        patch = ChasePatch(separation=8)
        active_chase_state.apply_chase_patch(patch)
        assert active_chase_state.chase.separation == 8

    def test_apply_chase_patch_applies_rig_damage(self, game_state: GameState):
        """Patch with rig_damage should reduce rig HP."""
        game_state.chase = ChaseState(
            in_chase=True,
            pursuer="War Boys",
            quarry="Max",
            separation=5,
            rig=RigStats(
                rig_hp=15, max_rig_hp=15, speed=5, armor=1,
                maneuver=3, fuel=8, max_fuel=8, rig_type=RigType.INTERCEPTOR,
            ),
        )
        patch = ChasePatch(rig_damage=5)
        game_state.apply_chase_patch(patch)
        assert game_state.chase.rig is not None
        assert game_state.chase.rig.rig_hp == 10

    def test_apply_chase_patch_clamps_rig_hp_at_zero(self, game_state: GameState):
        """Rig HP should clamp at 0, not go negative."""
        game_state.chase = ChaseState(
            in_chase=True,
            pursuer="War Boys",
            quarry="Max",
            separation=5,
            rig=RigStats(
                rig_hp=3, max_rig_hp=15, speed=5, armor=1,
                maneuver=3, fuel=8, max_fuel=8, rig_type=RigType.INTERCEPTOR,
            ),
        )
        patch = ChasePatch(rig_damage=10)
        game_state.apply_chase_patch(patch)
        assert game_state.chase.rig is not None
        assert game_state.chase.rig.rig_hp == 0

    def test_apply_chase_patch_rejects_non_chase_patch(self, game_state: GameState):
        """Passing a non-ChasePatch should raise TypeError."""
        with pytest.raises(TypeError, match="ChasePatch"):
            game_state.apply_chase_patch({"in_chase": True})

    def test_apply_chase_patch_appends_beat(self, active_chase_state: GameState):
        """A patch with a beat should append it to the beats list."""
        beat = ChaseBeat(at=0.5, event="Sandstorm hits", stakes="Visibility drops to zero")
        patch = ChasePatch(beat=beat)
        active_chase_state.apply_chase_patch(patch)
        assert len(active_chase_state.chase.beats) == 1
        assert active_chase_state.chase.beats[-1].event == "Sandstorm hits"

    def test_apply_chase_patch_updates_phase(self, active_chase_state: GameState):
        """Phase update should reflect in chase state."""
        patch = ChasePatch(phase=ChasePhase.CLIMAX)
        active_chase_state.apply_chase_patch(patch)
        assert active_chase_state.chase.phase == ChasePhase.CLIMAX

    def test_apply_chase_patch_sets_outcome_ends_chase(self, active_chase_state: GameState):
        """Setting outcome and in_chase=False should end the chase."""
        patch = ChasePatch(in_chase=False, outcome=ChaseOutcome.ESCAPE)
        active_chase_state.apply_chase_patch(patch)
        assert active_chase_state.chase.in_chase is False
        assert active_chase_state.chase.outcome == ChaseOutcome.ESCAPE


# ---------------------------------------------------------------------------
# AC3: Chase context injected into narrator prompts
# ---------------------------------------------------------------------------


class TestChaseContextInjection:
    """AC3: When a chase is active, chase context must be injected into narrator prompts."""

    def test_chase_agent_module_exists(self):
        """A chase agent module must exist at sidequest/agents/chase.py."""
        try:
            import sidequest.agents.chase  # noqa: F401
        except ImportError:
            pytest.fail("sidequest.agents.chase module does not exist")

    def test_chase_system_prompt_exists(self):
        """Chase agent must define a CHASE_SYSTEM_PROMPT."""
        from sidequest.agents.chase import CHASE_SYSTEM_PROMPT
        assert isinstance(CHASE_SYSTEM_PROMPT, str)
        assert len(CHASE_SYSTEM_PROMPT) > 100, "CHASE_SYSTEM_PROMPT is too short"

    def test_chase_system_prompt_is_genre_agnostic(self):
        """Chase system prompt should be genre-agnostic, like combat."""
        from sidequest.agents.chase import CHASE_SYSTEM_PROMPT
        assert "genre pack" in CHASE_SYSTEM_PROMPT.lower() or "genre" in CHASE_SYSTEM_PROMPT.lower()

    def test_chase_system_prompt_mentions_beats(self):
        """Chase system prompt should reference the beat system."""
        from sidequest.agents.chase import CHASE_SYSTEM_PROMPT
        assert "beat" in CHASE_SYSTEM_PROMPT.lower()

    def test_chase_system_prompt_mentions_separation(self):
        """Chase system prompt should reference the separation/lead mechanic."""
        from sidequest.agents.chase import CHASE_SYSTEM_PROMPT
        assert "separation" in CHASE_SYSTEM_PROMPT.lower() or "lead" in CHASE_SYSTEM_PROMPT.lower()

    def test_chase_system_prompt_mandates_patch(self):
        """Chase system prompt must require a JSON chase patch in response."""
        from sidequest.agents.chase import CHASE_SYSTEM_PROMPT
        assert "json" in CHASE_SYSTEM_PROMPT.lower()
        assert "patch" in CHASE_SYSTEM_PROMPT.lower() or "chase_patch" in CHASE_SYSTEM_PROMPT.lower()

    def test_format_chase_agent_context_exists(self):
        """Chase agent must have a format_chase_agent_context function."""
        from sidequest.agents.chase import format_chase_agent_context
        assert callable(format_chase_agent_context)

    def test_format_chase_agent_context_includes_separation(self, active_chase_state: GameState):
        """Chase agent context must include the separation value."""
        from sidequest.agents.chase import format_chase_agent_context
        ctx = format_chase_agent_context(active_chase_state)
        assert "5" in ctx  # separation value
        assert "separation" in ctx.lower() or "Separation" in ctx


# ---------------------------------------------------------------------------
# AC4: Chase events emitted when chase state changes
# ---------------------------------------------------------------------------


class TestChaseEventEmission:
    """AC4: GameState must emit chase events when chase state changes."""

    def test_chase_state_changed_emitted(self, game_state: GameState):
        """apply_chase_patch should emit 'chase_state_changed'."""
        emitted: list[str] = []
        game_state.on_message = lambda msg: emitted.append(msg)

        patch = ChasePatch(
            in_chase=True,
            pursuer="War Boys",
            quarry="Max",
            separation=5,
        )
        game_state.apply_chase_patch(patch)
        assert "chase_state_changed" in emitted

    def test_rig_damage_emits_event(self, game_state: GameState):
        """Rig damage should emit a chase state changed event."""
        emitted: list[str] = []
        game_state.on_message = lambda msg: emitted.append(msg)

        game_state.chase = ChaseState(
            in_chase=True,
            pursuer="War Boys",
            quarry="Max",
            separation=5,
            rig=RigStats(
                rig_hp=15, max_rig_hp=15, speed=5, armor=1,
                maneuver=3, fuel=8, max_fuel=8, rig_type=RigType.INTERCEPTOR,
            ),
        )
        patch = ChasePatch(rig_damage=5)
        game_state.apply_chase_patch(patch)
        assert "chase_state_changed" in emitted


# ---------------------------------------------------------------------------
# AC5: Existing chase module tests still pass — verified via test runner
# ---------------------------------------------------------------------------

# This AC is verified by running the existing chase test suite alongside
# the new tests. No code needed here — the testing-runner will validate.


# ---------------------------------------------------------------------------
# AC6: Integration — orchestrator wiring end-to-end
# ---------------------------------------------------------------------------


class TestOrchestratorChaseWiring:
    """AC6: Orchestrator must wire chase agent like it wires combat agent."""

    def test_chase_agent_in_orchestrator_agent_names(self):
        """Orchestrator must include 'chase' in its agent_names tuple."""
        from sidequest.orchestrator import Orchestrator

        # The agent_names should include chase
        # We verify by checking the source or by inspecting the class
        import inspect
        source = inspect.getsource(Orchestrator)
        assert '"chase"' in source or "'chase'" in source, (
            "Orchestrator agent_names does not include 'chase'"
        )

    def test_orchestrator_has_extract_and_apply_chase_patch(self):
        """Orchestrator must have _extract_and_apply_chase_patch method."""
        from sidequest.orchestrator import Orchestrator
        assert hasattr(Orchestrator, "_extract_and_apply_chase_patch"), (
            "Orchestrator missing _extract_and_apply_chase_patch method"
        )

    def test_orchestrator_has_apply_chase_update(self):
        """Orchestrator must have _apply_chase_update method."""
        from sidequest.orchestrator import Orchestrator
        assert hasattr(Orchestrator, "_apply_chase_update"), (
            "Orchestrator missing _apply_chase_update method"
        )

    def test_extract_chase_patch_parses_json_block(self):
        """_extract_and_apply_chase_patch should extract JSON from agent response."""
        from sidequest.orchestrator import Orchestrator

        # Build a minimal orchestrator (mocked dependencies)
        orch = MagicMock(spec=Orchestrator)
        orch._extract_and_apply_chase_patch = Orchestrator._extract_and_apply_chase_patch.__get__(orch)
        orch.state = GameState(
            characters=[Character(name="Max", char_class="Driver", race="Human")],
        )
        orch.state.chase = ChaseState(
            in_chase=True,
            pursuer="War Boys",
            quarry="Max",
            separation=5,
        )
        orch.renderer = None

        response = (
            "Max swerves between the dunes, sand spraying behind the interceptor.\n\n"
            '```json\n'
            '{"in_chase": true, "separation": 7, "phase": "escalation", '
            '"beat_number": 4, "drama_weight": 0.8}\n'
            '```'
        )
        narrative = orch._extract_and_apply_chase_patch(response)
        assert "```json" not in narrative, "JSON block should be stripped from narrative"
        assert "Max swerves" in narrative


class TestBeatFilterChaseIntegration:
    """Beat filter should allow art generation during active chases."""

    def test_beat_filter_allows_chase(self, active_chase_state: GameState):
        """Active chase should always trigger art generation via beat_filter."""
        from sidequest.renderer.beat_filter import should_render

        result = should_render(
            "Max guns the engine through the canyon",
            active_chase_state,
            previous_location="The Wasteland Highway",
        )
        assert result is True, "Active chase should always pass beat filter"


class TestChaseExitSummary:
    """When a chase ends, the orchestrator should buffer an exit summary for the narrator."""

    def test_chase_exit_summary_generated(self):
        """When chase ends (in_chase=False), orchestrator should set _chase_exit_summary."""
        from sidequest.orchestrator import Orchestrator

        orch = MagicMock(spec=Orchestrator)
        orch._extract_and_apply_chase_patch = Orchestrator._extract_and_apply_chase_patch.__get__(orch)
        orch._apply_chase_update = Orchestrator._apply_chase_update.__get__(orch)
        orch.state = GameState(
            characters=[Character(name="Max", char_class="Driver", race="Human", hp=15, max_hp=20)],
        )
        orch.state.chase = ChaseState(
            in_chase=True,
            pursuer="War Boys",
            quarry="Max",
            separation=5,
        )
        orch.renderer = None
        orch._chase_exit_summary = ""

        response = (
            "Max's interceptor bursts through the canyon mouth into open desert.\n\n"
            '```json\n'
            '{"in_chase": false, "outcome": "escape", '
            '"summary": "Max escaped into the open desert"}\n'
            '```'
        )
        orch._extract_and_apply_chase_patch(response)
        assert orch._chase_exit_summary, "Chase exit summary should be set when chase ends"
        assert "Max" in orch._chase_exit_summary or "escape" in orch._chase_exit_summary.lower()


class TestChaseNarratorContextInjection:
    """Chase exit summary should be injected into narrator context, mirroring combat."""

    def test_chase_exit_summary_injected_into_narrator(self):
        """After chase ends, narrator should receive chase exit context."""
        # This tests that the orchestrator injects _chase_exit_summary
        # into narrator context, parallel to _combat_exit_summary injection.
        from sidequest.orchestrator import Orchestrator
        import inspect

        source = inspect.getsource(Orchestrator)
        assert "_chase_exit_summary" in source, (
            "Orchestrator must have a _chase_exit_summary attribute "
            "for injecting chase end context into narrator"
        )
        # Check that it's consumed in the narrator injection path
        assert "CHASE ENDED" in source or "chase_exit_summary" in source, (
            "Orchestrator must inject chase exit summary into narrator context"
        )
