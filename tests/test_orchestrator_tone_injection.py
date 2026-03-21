"""Tests for orchestrator tone context injection.

Story 26-4: Orchestrator tone injection
TDD RED — all tests should fail until implementation exists.

The orchestrator's _build_agent_context() currently does NOT call format_tone_context().
This story wires format_tone_context() into _build_agent_context() so that agent prompts
include a [TONE] block derived from current axis values, prepended before <context>.

Acceptance criteria:
  AC1: format_tone_context is imported in orchestrator module
  AC2: Tone context block appears in narrator agent context
  AC3: Tone context block appears in combat agent context
  AC4: Tone context block appears in NPC agent context
  AC5: Graceful degradation when genre pack has no axes config
  AC6: Graceful degradation when state has no axis values
  AC7: No duplicate [TONE] blocks in the same prompt
  AC8: [TONE] block appears before <context> block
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


def _make_axis_config() -> AxisConfig:
    """Create a test axis configuration with one gravity axis."""
    return AxisConfig(
        definitions=[
            AxisDefinition(
                id="gravity",
                name="Gravity",
                description="How serious vs. whimsical the world feels",
                poles=["serious", "whimsical"],
                default=0.5,
            ),
        ],
        modifiers={
            "gravity": {
                "serious": "NPCs speak with gravitas. Descriptions emphasize danger and consequence.",
                "whimsical": "NPCs might make puns. Descriptions include quirky details.",
            },
        },
        presets=[],
    )


def _make_pack(axes: AxisConfig | None = None) -> GenrePack:
    """Build a minimal GenrePack with optional axes config."""
    return GenrePack(
        meta=PackMeta(name="test_pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        axes=axes,
    )


def _make_character() -> Character:
    return Character(
        name="Kael",
        race="Human",
        char_class="Fighter",
        hp=20,
        max_hp=20,
    )


def _make_state(
    axis_values: list[AxisValue] | None = None,
) -> GameState:
    return GameState(
        characters=[_make_character()],
        location="The Village square",
        time_of_day="morning",
        axis_values=axis_values or [],
    )


def _make_orchestrator(state=None, pack=None):
    from sidequest.orchestrator import Orchestrator

    return Orchestrator(
        state=state or _make_state(),
        genre_pack=pack,
    )


# ---------------------------------------------------------------------------
# AC1: format_tone_context is imported in orchestrator module
# ---------------------------------------------------------------------------


class TestToneContextImport:
    """format_tone_context must be importable from orchestrator module."""

    def test_orchestrator_imports_format_tone_context(self):
        """orchestrator.py must import format_tone_context from genre.axes."""
        import sidequest.orchestrator as orch_module

        assert hasattr(orch_module, "format_tone_context"), (
            "format_tone_context is not imported in orchestrator module"
        )

    def test_imported_function_is_callable(self):
        """The imported symbol must be the actual function."""
        from sidequest.orchestrator import format_tone_context

        assert callable(format_tone_context)

    def test_imported_function_matches_axes_original(self):
        """The orchestrator's import must be the same function object as genre.axes's."""
        from sidequest.orchestrator import format_tone_context as orch_fn
        from sidequest.genre.axes import format_tone_context as axes_fn

        assert orch_fn is axes_fn


# ---------------------------------------------------------------------------
# AC2: Tone context block appears in narrator agent context
# ---------------------------------------------------------------------------


class TestNarratorToneInjection:
    """_build_agent_context("narrator") must include [TONE] block."""

    def test_narrator_context_contains_tone_marker(self):
        """Narrator context contains [TONE] when axes and values are present."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("narrator", "I look around")

        assert "[TONE]" in ctx

    def test_narrator_context_contains_tone_boundary_markers(self):
        """Narrator context must contain START/END tone comment markers."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("narrator", "I look around")

        assert "<!-- START: tone -->" in ctx
        assert "<!-- END: tone -->" in ctx

    def test_narrator_tone_includes_modifier_text(self):
        """Narrator tone block includes the serious modifier text at value 0.2."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("narrator", "I look around")

        assert "gravitas" in ctx.lower()


# ---------------------------------------------------------------------------
# AC3: Tone context block appears in combat agent context
# ---------------------------------------------------------------------------


class TestCombatToneInjection:
    """_build_agent_context("combat") must include [TONE] block."""

    def test_combat_context_contains_tone_marker(self):
        """Combat context contains [TONE] when axes and values are present."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.8)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("combat", "I attack the goblin")

        assert "[TONE]" in ctx

    def test_combat_tone_includes_whimsical_modifier(self):
        """Combat tone block includes whimsical modifier text at value 0.8."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.8)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("combat", "I attack the goblin")

        assert "puns" in ctx.lower() or "quirky" in ctx.lower()


# ---------------------------------------------------------------------------
# AC4: Tone context block appears in NPC agent context
# ---------------------------------------------------------------------------


class TestNpcToneInjection:
    """_build_agent_context("npc") must include [TONE] block."""

    def test_npc_context_contains_tone_marker(self):
        """NPC context contains [TONE] when axes and values are present."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.5)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("npc", "I talk to the merchant")

        assert "[TONE]" in ctx

    def test_npc_tone_includes_axis_name(self):
        """NPC tone block includes the axis name header."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.5)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("npc", "I talk to the merchant")

        assert "Gravity" in ctx


# ---------------------------------------------------------------------------
# AC5: Graceful degradation — no axes config
# ---------------------------------------------------------------------------


class TestGracefulDegradationNoAxes:
    """System continues normally when genre pack has no axes config."""

    def test_no_tone_block_when_axes_is_none(self):
        """No [TONE] block when genre_pack.axes is None."""
        pack = _make_pack(axes=None)
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("narrator", "I look around")

        assert "[TONE]" not in ctx

    def test_context_still_valid_without_axes(self):
        """Context still has <context> and <user-input> blocks without axes."""
        pack = _make_pack(axes=None)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("narrator", "I look around")

        assert "<context>" in ctx
        assert "<user-input>" in ctx

    def test_no_tone_block_when_no_genre_pack(self):
        """No [TONE] block when genre_pack is None entirely."""
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        orch = _make_orchestrator(state=state, pack=None)
        ctx = orch._build_agent_context("narrator", "I look around")

        assert "[TONE]" not in ctx


# ---------------------------------------------------------------------------
# AC6: Graceful degradation — no axis values in state
# ---------------------------------------------------------------------------


class TestGracefulDegradationNoAxisValues:
    """System continues normally when state has no axis values."""

    def test_no_tone_block_when_axis_values_empty(self):
        """No [TONE] block when state.axis_values is empty list."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("narrator", "I look around")

        assert "[TONE]" not in ctx

    def test_context_still_valid_without_axis_values(self):
        """Context still has <context> and <user-input> blocks without axis values."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("narrator", "I look around")

        assert "<context>" in ctx
        assert "<user-input>" in ctx


# ---------------------------------------------------------------------------
# AC7: No duplicate [TONE] blocks
# ---------------------------------------------------------------------------


class TestNoDuplicateToneBlocks:
    """Tone block appears exactly once, not duplicated."""

    def test_tone_block_appears_exactly_once_narrator(self):
        """[TONE] section appears exactly once in narrator context."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("narrator", "I look around")

        assert ctx.count("[TONE]") == 1

    def test_tone_start_marker_appears_exactly_once(self):
        """<!-- START: tone --> appears exactly once."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("narrator", "I look around")

        assert ctx.count("<!-- START: tone -->") == 1


# ---------------------------------------------------------------------------
# AC8: [TONE] block appears before <context> block
# ---------------------------------------------------------------------------


class TestToneBlockOrdering:
    """[TONE] block must come before <context> in the prompt."""

    def test_tone_block_precedes_context_block(self):
        """[TONE] marker appears before <context> in the output string."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("narrator", "I look around")

        tone_pos = ctx.index("[TONE]")
        context_pos = ctx.index("<context>")
        assert tone_pos < context_pos, (
            f"[TONE] at {tone_pos} must appear before <context> at {context_pos}"
        )

    def test_tone_end_marker_before_context(self):
        """<!-- END: tone --> appears before <context>."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("narrator", "I look around")

        end_pos = ctx.index("<!-- END: tone -->")
        context_pos = ctx.index("<context>")
        assert end_pos < context_pos


# ---------------------------------------------------------------------------
# Integration: Multiple agents all receive tone
# ---------------------------------------------------------------------------


class TestToneContextAllAgents:
    """All agents that receive context should get the tone block."""

    def test_world_state_context_contains_tone(self):
        """world_state agent also receives [TONE] block."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "[TONE]" in ctx

    def test_all_agents_receive_identical_tone_block(self):
        """The [TONE] block content is the same for all agents."""
        pack = _make_pack(axes=_make_axis_config())
        state = _make_state(axis_values=[AxisValue(axis_id="gravity", value=0.2)])
        orch = _make_orchestrator(state=state, pack=pack)

        tone_blocks = {}
        for agent in ["narrator", "combat", "npc", "world_state"]:
            ctx = orch._build_agent_context(agent, "test input")
            start = ctx.index("<!-- START: tone -->")
            end = ctx.index("<!-- END: tone -->") + len("<!-- END: tone -->")
            tone_blocks[agent] = ctx[start:end]

        # All should be identical
        values = list(tone_blocks.values())
        for block in values[1:]:
            assert block == values[0]
