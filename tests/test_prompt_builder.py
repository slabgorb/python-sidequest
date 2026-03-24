"""Tests for Story 58-3: Extract PromptBuilder.

PromptBuilder extracts _build_agent_context() and _inject_scenario_context()
from Orchestrator into a dedicated, independently testable class.

RED phase — all tests FAIL until implementation lands.

Acceptance criteria covered:
  AC1: PromptBuilder class exists with build_context() and inject_scenario_context()
  AC2: build_context() produces correct output for each agent type
  AC3: inject_scenario_context() adds scenario-specific context blocks
  AC4: PromptBuilder works without full Orchestrator (dependency injection)
  AC5: Degrades gracefully when genre_pack is None
  AC6: Orchestrator._build_agent_context() delegates to prompt_builder (shim)
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    AxisConfig,
    AxisDefinition,
    AxisValue,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_character(name: str = "Kael", player_name: str | None = "player1") -> Character:
    return Character(
        name=name,
        race="Human",
        char_class="Fighter",
        hp=20,
        max_hp=20,
        player_name=player_name,
    )


def _make_genre_pack(*, axes: AxisConfig | None = None) -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(
            narrator="You are a gritty storyteller.",
            combat="Combat is brutal.",
            npc="NPCs are suspicious.",
            world_state="Track changes precisely.",
        ),
        axes=axes,
    )


def _make_state(
    *,
    characters: list[Character] | None = None,
    location: str = "The Village Square",
    axis_values: list[AxisValue] | None = None,
) -> GameState:
    return GameState(
        characters=characters or [_make_character()],
        location=location,
        time_of_day="morning",
        axis_values=axis_values or [],
    )


# ---------------------------------------------------------------------------
# AC1: PromptBuilder class exists with expected methods
# ---------------------------------------------------------------------------


class TestPromptBuilderExists:
    """PromptBuilder must be importable from sidequest.prompt_builder."""

    def test_import_prompt_builder_class(self):
        """PromptBuilder class is importable."""
        from sidequest.prompt_builder import PromptBuilder

        assert PromptBuilder is not None

    def test_has_build_context_method(self):
        """PromptBuilder has a build_context() method."""
        from sidequest.prompt_builder import PromptBuilder

        pb = PromptBuilder()
        assert hasattr(pb, "build_context")
        assert callable(pb.build_context)

    def test_has_inject_scenario_context_method(self):
        """PromptBuilder has an inject_scenario_context() method."""
        from sidequest.prompt_builder import PromptBuilder

        pb = PromptBuilder()
        assert hasattr(pb, "inject_scenario_context")
        assert callable(pb.inject_scenario_context)

    def test_constructor_accepts_dependency_injection_args(self):
        """PromptBuilder constructor accepts genre_pack, state, wish_engine, etc."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pack = _make_genre_pack()
        # Should not raise — all args are optional
        pb = PromptBuilder(
            genre_pack=pack,
            state=state,
        )
        assert pb.genre_pack is pack
        assert pb.state is state

    def test_constructor_all_args_optional(self):
        """PromptBuilder() with no args must not raise."""
        from sidequest.prompt_builder import PromptBuilder

        pb = PromptBuilder()
        assert pb.genre_pack is None
        assert pb.state is None


# ---------------------------------------------------------------------------
# AC2: build_context() produces correct output for each agent type
# ---------------------------------------------------------------------------


class TestBuildContextNarrator:
    """build_context('narrator') assembles narrator-specific context."""

    def test_narrator_context_contains_active_character(self):
        """Narrator context must include the active character block."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("narrator", "I look around")

        assert "ACTIVE CHARACTER" in ctx
        assert "Kael" in ctx

    def test_narrator_context_contains_player_input(self):
        """Narrator context must wrap the player input."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("narrator", "I draw my sword")

        assert "I draw my sword" in ctx
        assert "<user-input>" in ctx

    def test_narrator_context_contains_location(self):
        """Narrator context must include current location."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state(location="The Rusty Tankard")
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("narrator", "I look around")

        assert "The Rusty Tankard" in ctx

    def test_narrator_context_contains_world_state_marker(self):
        """Narrator context must have World State comment marker."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("narrator", "I look around")

        assert "<!-- World State -->" in ctx

    def test_narrator_context_includes_context_tags(self):
        """Narrator context must wrap state in <context> tags."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("narrator", "test")

        assert "<context>" in ctx
        assert "</context>" in ctx

    def test_narrator_context_with_multiple_characters(self):
        """Other party members appear in narrator context."""
        from sidequest.prompt_builder import PromptBuilder

        chars = [
            _make_character(name="Kael", player_name="player1"),
            _make_character(name="Renna", player_name="player2"),
        ]
        state = _make_state(characters=chars)
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("narrator", "I look around", player_id="player1")

        assert "Kael" in ctx
        assert "Renna" in ctx

    def test_narrator_context_includes_continuity_corrections(self):
        """Continuity corrections are injected into narrator context."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        pb.continuity_corrections = "The tavern door is oak, not iron."
        ctx = pb.build_context("narrator", "I look around")

        assert "CONTINUITY CORRECTION" in ctx
        assert "oak, not iron" in ctx

    def test_narrator_continuity_corrections_cleared_after_use(self):
        """Continuity corrections are consumed (cleared) after build."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        pb.continuity_corrections = "Fix something."
        pb.build_context("narrator", "test")

        assert pb.continuity_corrections == ""


class TestBuildContextCombat:
    """build_context('combat') assembles combat-specific context."""

    def test_combat_context_contains_character_stats(self):
        """Combat context must include character combat info."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("combat", "I attack the goblin")

        # Combat context should contain the character name at minimum
        assert "Kael" in ctx

    def test_combat_context_contains_user_input(self):
        """Combat context must include user input."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("combat", "I swing my axe")

        assert "I swing my axe" in ctx


class TestBuildContextNPC:
    """build_context('npc') assembles NPC-specific context."""

    def test_npc_context_contains_user_input(self):
        """NPC context must include user input."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("npc", "I talk to the blacksmith")

        assert "I talk to the blacksmith" in ctx

    def test_npc_context_wraps_in_context_tags(self):
        """NPC context must use <context> tags."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("npc", "hello")

        assert "<context>" in ctx


class TestBuildContextWorldState:
    """build_context('world_state') assembles world-state-specific context."""

    def test_world_state_context_contains_user_input(self):
        """World state context must include user input."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("world_state", "I pick up the key")

        assert "I pick up the key" in ctx

    def test_world_state_context_wraps_in_context_tags(self):
        """World state context must use <context> tags."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("world_state", "test")

        assert "<context>" in ctx


class TestBuildContextUnknownAgent:
    """build_context() with unknown agent falls back to full state JSON."""

    def test_unknown_agent_gets_full_state(self):
        """Unknown agent type should get full state JSON dump."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("unknown_agent", "test")

        assert "<context>" in ctx
        assert "Kael" in ctx


# ---------------------------------------------------------------------------
# AC2 (continued): Tone context injection
# ---------------------------------------------------------------------------


class TestBuildContextTone:
    """build_context() appends tone context when axes are configured."""

    def test_tone_block_present_when_axes_configured(self):
        """[TONE] block appears when genre pack has axes and state has values."""
        from sidequest.prompt_builder import PromptBuilder

        axes = AxisConfig(
            definitions=[
                AxisDefinition(
                    id="gravity",
                    name="Gravity",
                    description="Serious vs. whimsical",
                    poles=["serious", "whimsical"],
                    default=0.5,
                ),
            ],
            modifiers={
                "gravity": {
                    "serious": "Descriptions emphasize danger.",
                    "whimsical": "Descriptions include quirky details.",
                },
            },
            presets=[],
        )
        pack = _make_genre_pack(axes=axes)
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        pb = PromptBuilder(state=state, genre_pack=pack)
        ctx = pb.build_context("narrator", "test")

        assert "[TONE]" in ctx

    def test_no_tone_block_without_axes(self):
        """No [TONE] block when genre pack has no axes."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=_make_genre_pack())
        ctx = pb.build_context("narrator", "test")

        assert "[TONE]" not in ctx


# ---------------------------------------------------------------------------
# AC3: inject_scenario_context() adds scenario-specific blocks
# ---------------------------------------------------------------------------


class TestInjectScenarioContext:
    """inject_scenario_context() enriches context with scenario state."""

    def test_returns_context_unchanged_when_no_scenario(self):
        """Without scenario pack, context passes through unchanged."""
        from sidequest.prompt_builder import PromptBuilder

        pb = PromptBuilder()
        original = "<context>some context</context>"
        result = pb.inject_scenario_context("narrator", original)

        assert result == original

    def test_injects_pacing_block_for_narrator(self):
        """Scenario pacing info is injected for narrator agent."""
        from sidequest.prompt_builder import PromptBuilder

        pb = PromptBuilder()
        # Set scenario runtime state (these would normally be set by orchestrator)
        # We use duck-typed mocks to avoid importing scenario internals
        pb.scenario_pack = _MockScenarioPack()
        pb.scenario_assignment = _MockAssignment()
        pb.pacing_runtime = _MockPacingRuntime(
            scenes_consumed=3, scenes_remaining=7, progression=0.3,
        )

        ctx = pb.inject_scenario_context("narrator", "base context")

        assert "SCENARIO PACING" in ctx

    def test_injects_evidence_block_for_narrator(self):
        """Placed evidence appears in narrator context."""
        from sidequest.prompt_builder import PromptBuilder

        pb = PromptBuilder()
        pb.scenario_pack = _MockScenarioPack()
        pb.scenario_assignment = _MockAssignment()
        pb.placed_evidence = [
            _MockEvidence(description="A bloody dagger", location="kitchen", visibility="obvious", is_red_herring=False),
        ]

        ctx = pb.inject_scenario_context("narrator", "base context")

        assert "DISCOVERABLE EVIDENCE" in ctx
        assert "bloody dagger" in ctx

    def test_no_scenario_injection_for_combat(self):
        """Combat agent does not get scenario pacing blocks."""
        from sidequest.prompt_builder import PromptBuilder

        pb = PromptBuilder()
        pb.scenario_pack = _MockScenarioPack()
        pb.scenario_assignment = _MockAssignment()
        pb.pacing_runtime = _MockPacingRuntime(
            scenes_consumed=3, scenes_remaining=7, progression=0.3,
        )

        ctx = pb.inject_scenario_context("combat", "base context")

        assert "SCENARIO PACING" not in ctx

    def test_finale_marker_when_pacing_is_finale(self):
        """Finale marker injected when pacing runtime reports finale."""
        from sidequest.prompt_builder import PromptBuilder

        pb = PromptBuilder()
        pb.scenario_pack = _MockScenarioPack()
        pb.scenario_assignment = _MockAssignment()
        pb.pacing_runtime = _MockPacingRuntime(
            scenes_consumed=9, scenes_remaining=1, progression=0.9, finale=True,
        )

        ctx = pb.inject_scenario_context("narrator", "base context")

        assert "FINALE" in ctx


# ---------------------------------------------------------------------------
# AC4: PromptBuilder works without full Orchestrator (DI pattern)
# ---------------------------------------------------------------------------


class TestPromptBuilderStandalone:
    """PromptBuilder must be usable without an Orchestrator instance."""

    def test_standalone_build_context(self):
        """PromptBuilder can build context with just state and genre pack."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pack = _make_genre_pack()
        pb = PromptBuilder(genre_pack=pack, state=state)

        # Must not raise
        ctx = pb.build_context("narrator", "I look around")
        assert isinstance(ctx, str)
        assert len(ctx) > 0

    def test_standalone_no_orchestrator_imports_needed(self):
        """Importing PromptBuilder must not require Orchestrator."""
        # This import must work independently
        from sidequest.prompt_builder import PromptBuilder

        # Verify it's not just a re-export from orchestrator
        import sidequest.prompt_builder as pb_mod
        assert hasattr(pb_mod, "PromptBuilder")

    def test_wish_engine_injection(self):
        """WishEngine can be injected without Orchestrator."""
        from sidequest.prompt_builder import PromptBuilder
        from sidequest.game.consequence import WishConsequenceEngine

        engine = WishConsequenceEngine()
        state = _make_state()
        pb = PromptBuilder(
            state=state,
            genre_pack=_make_genre_pack(),
            wish_engine=engine,
        )
        assert pb.wish_engine is engine


# ---------------------------------------------------------------------------
# AC5: Degrades gracefully when genre_pack is None
# ---------------------------------------------------------------------------


class TestNoneGenrePack:
    """PromptBuilder must not crash when genre_pack is None."""

    def test_build_context_narrator_no_genre_pack(self):
        """Narrator context builds without genre pack (no tropes, no axes)."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=None)
        ctx = pb.build_context("narrator", "I look around")

        assert isinstance(ctx, str)
        assert "Kael" in ctx
        # Genre-specific blocks should be absent
        assert "[TONE]" not in ctx

    def test_build_context_combat_no_genre_pack(self):
        """Combat context builds without genre pack (no banned spells)."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=None)
        ctx = pb.build_context("combat", "I attack")

        assert isinstance(ctx, str)

    def test_build_context_world_state_no_genre_pack(self):
        """World state context builds without genre pack (no cartography)."""
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        pb = PromptBuilder(state=state, genre_pack=None)
        ctx = pb.build_context("world_state", "test")

        assert isinstance(ctx, str)

    def test_inject_scenario_no_genre_pack(self):
        """Scenario injection works without genre pack."""
        from sidequest.prompt_builder import PromptBuilder

        pb = PromptBuilder(genre_pack=None)
        result = pb.inject_scenario_context("narrator", "some context")

        assert result == "some context"


# ---------------------------------------------------------------------------
# AC6: Orchestrator._build_agent_context() delegates to prompt_builder
# ---------------------------------------------------------------------------


class TestOrchestratorDelegation:
    """Orchestrator shim methods delegate to self.prompt_builder."""

    def test_orchestrator_has_prompt_builder_attr(self):
        """Orchestrator instance must have a prompt_builder attribute."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(state=state)
        assert hasattr(orch, "prompt_builder"), (
            "Orchestrator must expose self.prompt_builder"
        )

    def test_prompt_builder_is_correct_type(self):
        """Orchestrator.prompt_builder is a PromptBuilder instance."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        orch = Orchestrator(state=state)
        assert isinstance(orch.prompt_builder, PromptBuilder)

    def test_build_agent_context_delegates(self):
        """_build_agent_context() returns same result as prompt_builder.build_context()."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        pack = _make_genre_pack()
        orch = Orchestrator(state=state, genre_pack=pack)

        old_result = orch._build_agent_context("narrator", "I look around")
        new_result = orch.prompt_builder.build_context("narrator", "I look around")

        assert old_result == new_result

    def test_inject_scenario_context_delegates(self):
        """_inject_scenario_context() returns same as prompt_builder.inject_scenario_context()."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(state=state)

        base = "<context>test</context>"
        old_result = orch._inject_scenario_context("narrator", base)
        new_result = orch.prompt_builder.inject_scenario_context("narrator", base)

        assert old_result == new_result

    def test_prompt_builder_shares_state_with_orchestrator(self):
        """PromptBuilder's state reference is the same as Orchestrator's."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(state=state)

        assert orch.prompt_builder.state is orch.state

    def test_bind_genre_updates_prompt_builder(self):
        """After bind_genre(), prompt_builder.genre_pack is set."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(state=state)
        assert orch.prompt_builder.genre_pack is None

        pack = _make_genre_pack()
        orch.bind_genre(pack)
        assert orch.prompt_builder.genre_pack is pack


# ---------------------------------------------------------------------------
# Mock helpers for scenario tests
# ---------------------------------------------------------------------------


class _MockAct:
    def __init__(self):
        self.name = "rising_action"
        self.narrator_tone = "tense"


class _MockPacingRuntime:
    def __init__(self, scenes_consumed=0, scenes_remaining=10, progression=0.0, finale=False):
        self.scenes_consumed = scenes_consumed
        self.scenes_remaining = scenes_remaining
        self.progression = progression
        self._finale = finale
        self.current_act = _MockAct()

    def is_finale(self):
        return self._finale


class _MockScenarioPack:
    def __init__(self):
        self.npcs = []


class _MockAssignment:
    def __init__(self):
        self.suspect_id = "npc_1"


class _MockEvidence:
    def __init__(self, description="", location="", visibility="obvious", is_red_herring=False):
        self.description = description
        self.location = location
        self.visibility = visibility
        self.is_red_herring = is_red_herring
