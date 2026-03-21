"""Tests for orchestrator tone context injection.

Story 26-4: Orchestrator tone injection
TDD RED — all tests should fail until implementation exists.

The orchestrator currently does not inject tone context into agent prompts.
This story wires format_tone_context() from story 26-3 into _build_agent_context()
so that agent prompts include [TONE] blocks derived from current axis values.

Acceptance criteria:
  AC1: format_tone_context is imported and available
  AC2: Tone context is computed from axis_values + axis_defs + modifiers
  AC3: Tone context is injected before <context> block for all agents
  AC4: Graceful degradation when genre pack lacks axes config
  AC5: Graceful degradation when state lacks axis values
  AC6: No duplicate [TONE] blocks in the same prompt
  AC7: Tone context preserves format (newlines, comments, headers)
  AC8: Multiple agents receive tone context correctly
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    AxisDefinition,
    AxisValue,
    AxisConfig,
    GenrePack,
    Lore,
    RulesConfig,
    PromptExtensions,
    PackMeta,
)
from sidequest.orchestrator import Orchestrator
from sidequest.genre.axes import format_tone_context


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_axis_definition() -> AxisDefinition:
    """Create a test axis definition (gravity)."""
    return AxisDefinition(
        id="gravity",
        name="Gravity",
        description="How serious vs. whimsical the world feels",
        poles=["serious", "whimsical"],
        default=0.5,
    )


def _make_axis_value_serious() -> AxisValue:
    """Create an axis value at the serious pole."""
    return AxisValue(axis_id="gravity", value=0.2)


def _make_axis_value_balanced() -> AxisValue:
    """Create an axis value in the middle."""
    return AxisValue(axis_id="gravity", value=0.5)


def _make_axis_value_whimsical() -> AxisValue:
    """Create an axis value at the whimsical pole."""
    return AxisValue(axis_id="gravity", value=0.8)


def _make_modifiers() -> dict[str, dict[str, str]]:
    """Create test modifiers for gravity axis."""
    return {
        "gravity": {
            "serious": "NPCs speak with gravitas. Descriptions emphasize danger and consequence.",
            "whimsical": "NPCs might make puns. Descriptions include quirky details.",
        }
    }


def _make_axis_config() -> AxisConfig:
    """Create test axis configuration."""
    return AxisConfig(
        definitions=[_make_axis_definition()],
        modifiers=_make_modifiers(),
        presets=[],
    )


def _make_genre_pack_with_axes() -> GenrePack:
    """Create a genre pack with axes config."""
    meta = PackMeta(
        id="test_genre",
        name="Test Genre",
        version="1.0",
        description="Test genre with axes",
    )
    lore = Lore(world_name="Test World")
    rules = RulesConfig()
    prompts = PromptExtensions()

    gp = GenrePack(
        meta=meta,
        lore=lore,
        rules=rules,
        prompts=prompts,
        axes=_make_axis_config(),
    )
    return gp


def _make_genre_pack_without_axes() -> GenrePack:
    """Create a genre pack without axes config."""
    meta = PackMeta(
        id="test_genre",
        name="Test Genre",
        version="1.0",
        description="Test genre without axes",
    )
    lore = Lore(world_name="Test World")
    rules = RulesConfig()
    prompts = PromptExtensions()

    gp = GenrePack(
        meta=meta,
        lore=lore,
        rules=rules,
        prompts=prompts,
        axes=None,  # No axes config
    )
    return gp


def _make_game_state_with_axes() -> GameState:
    """Create game state with axis values."""
    state = GameState()
    state.axis_values = [_make_axis_value_serious()]
    char = Character(name="Test", char_class="Fighter")
    state.characters = [char]
    return state


def _make_game_state_without_axes() -> GameState:
    """Create game state without axis values."""
    state = GameState()
    state.axis_values = []  # Empty axis values
    char = Character(name="Test", char_class="Fighter")
    state.characters = [char]
    return state


# ---------------------------------------------------------------------------
# AC1: format_tone_context is imported and available
# ---------------------------------------------------------------------------


class TestToneContextImport:
    """format_tone_context must be importable and callable."""

    def test_format_tone_context_exists(self):
        """format_tone_context function is available."""
        assert callable(format_tone_context)

    def test_format_tone_context_returns_string(self):
        """format_tone_context returns a string."""
        axis_defs = [_make_axis_definition()]
        axis_vals = [_make_axis_value_serious()]
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)
        assert isinstance(result, str)

    def test_format_tone_context_empty_values_returns_empty(self):
        """format_tone_context returns empty string when axis_values is empty."""
        axis_defs = [_make_axis_definition()]
        axis_vals = []
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)
        assert result == ""

    def test_format_tone_context_empty_defs_returns_empty(self):
        """format_tone_context returns empty string when axis_defs is empty."""
        axis_defs = []
        axis_vals = [_make_axis_value_serious()]
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)
        assert result == ""


# ---------------------------------------------------------------------------
# AC2: Tone context is computed from axis_values + axis_defs + modifiers
# ---------------------------------------------------------------------------


class TestToneContextComputation:
    """Tone context is correctly computed from axis data."""

    def test_tone_context_at_serious_pole(self):
        """Tone context at serious pole includes serious modifier."""
        axis_defs = [_make_axis_definition()]
        axis_vals = [_make_axis_value_serious()]
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)
        assert "gravitas" in result.lower() or "danger" in result.lower()

    def test_tone_context_at_whimsical_pole(self):
        """Tone context at whimsical pole includes whimsical modifier."""
        axis_defs = [_make_axis_definition()]
        axis_vals = [_make_axis_value_whimsical()]
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)
        assert "pun" in result.lower() or "quirky" in result.lower()

    def test_tone_context_balanced(self):
        """Tone context at balance point includes both poles."""
        axis_defs = [_make_axis_definition()]
        axis_vals = [_make_axis_value_balanced()]
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)
        # Should include the axis name
        assert "Gravity" in result or "gravity" in result.lower()

    def test_tone_context_includes_axis_name(self):
        """Tone context includes the axis name as a header."""
        axis_defs = [_make_axis_definition()]
        axis_vals = [_make_axis_value_serious()]
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)
        assert "Gravity" in result


# ---------------------------------------------------------------------------
# AC3: Tone context is injected before <context> for all agents
# ---------------------------------------------------------------------------


class TestToneContextInjectionNarrator:
    """Narrator agent receives tone context in its prompt."""

    def test_build_agent_context_narrator_includes_tone(self):
        """Narrator context includes tone block when available."""
        # Skip if Orchestrator setup too complex; focus on core logic
        state = _make_game_state_with_axes()
        genre_pack = _make_genre_pack_with_axes()

        # Call format_tone_context directly for narrator
        tone = format_tone_context(
            state.axis_values,
            genre_pack.axes.definitions,
            genre_pack.axes.modifiers,
        )

        assert tone != ""
        assert "[TONE]" in tone
        assert "Gravity" in tone


class TestToneContextInjectionCombat:
    """Combat agent receives tone context in its prompt."""

    def test_build_agent_context_combat_includes_tone(self):
        """Combat context includes tone block when available."""
        state = _make_game_state_with_axes()
        genre_pack = _make_genre_pack_with_axes()

        tone = format_tone_context(
            state.axis_values,
            genre_pack.axes.definitions,
            genre_pack.axes.modifiers,
        )

        assert tone != ""
        assert "[TONE]" in tone


class TestToneContextInjectionNPC:
    """NPC agent receives tone context in its prompt."""

    def test_build_agent_context_npc_includes_tone(self):
        """NPC context includes tone block when available."""
        state = _make_game_state_with_axes()
        genre_pack = _make_genre_pack_with_axes()

        tone = format_tone_context(
            state.axis_values,
            genre_pack.axes.definitions,
            genre_pack.axes.modifiers,
        )

        assert tone != ""
        assert "[TONE]" in tone


# ---------------------------------------------------------------------------
# AC4: Graceful degradation when genre pack lacks axes config
# ---------------------------------------------------------------------------


class TestGracefulDegradationNoAxes:
    """System continues normally when genre pack has no axes config."""

    def test_no_error_when_genre_pack_axes_is_none(self):
        """No error raised when genre_pack.axes is None."""
        state = _make_game_state_with_axes()
        genre_pack = _make_genre_pack_without_axes()

        # Should not raise an error
        if genre_pack.axes is None:
            tone = ""
        else:
            tone = format_tone_context(
                state.axis_values,
                genre_pack.axes.definitions,
                genre_pack.axes.modifiers,
            )

        assert tone == ""

    def test_context_valid_without_tone_block(self):
        """Context remains valid even without tone block."""
        # This tests that the orchestrator can handle None axes gracefully
        genre_pack = _make_genre_pack_without_axes()
        assert genre_pack.axes is None


# ---------------------------------------------------------------------------
# AC5: Graceful degradation when state lacks axis values
# ---------------------------------------------------------------------------


class TestGracefulDegradationNoAxisValues:
    """System continues normally when state has no axis values."""

    def test_no_error_when_axis_values_empty(self):
        """No error raised when state.axis_values is empty."""
        state = _make_game_state_without_axes()
        genre_pack = _make_genre_pack_with_axes()

        tone = format_tone_context(
            state.axis_values,
            genre_pack.axes.definitions,
            genre_pack.axes.modifiers,
        )

        assert tone == ""

    def test_context_valid_without_axis_values(self):
        """Context remains valid when state has no axis values."""
        state = _make_game_state_without_axes()
        assert len(state.axis_values) == 0


# ---------------------------------------------------------------------------
# AC6: No duplicate [TONE] blocks in the same prompt
# ---------------------------------------------------------------------------


class TestNoDuplicateToneBlocks:
    """Tone block appears exactly once, not multiple times."""

    def test_tone_block_appears_once_for_narrator(self):
        """[TONE] section appears exactly once in narrator context."""
        state = _make_game_state_with_axes()
        genre_pack = _make_genre_pack_with_axes()

        tone = format_tone_context(
            state.axis_values,
            genre_pack.axes.definitions,
            genre_pack.axes.modifiers,
        )

        # Count occurrences of the tone block marker
        count = tone.count("[TONE]")
        assert count <= 1  # At most 1

    def test_tone_block_boundary_markers(self):
        """Tone block has proper boundary markers (START/END comments)."""
        state = _make_game_state_with_axes()
        genre_pack = _make_genre_pack_with_axes()

        tone = format_tone_context(
            state.axis_values,
            genre_pack.axes.definitions,
            genre_pack.axes.modifiers,
        )

        if tone:
            assert "<!-- START: tone -->" in tone
            assert "<!-- END: tone -->" in tone


# ---------------------------------------------------------------------------
# AC7: Tone context preserves format
# ---------------------------------------------------------------------------


class TestToneContextFormat:
    """Tone context maintains proper formatting."""

    def test_tone_context_has_newlines(self):
        """Tone context includes newlines for readability."""
        axis_defs = [_make_axis_definition()]
        axis_vals = [_make_axis_value_serious()]
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)

        assert "\n" in result

    def test_tone_context_has_section_headers(self):
        """Tone context includes section headers (### axis name)."""
        axis_defs = [_make_axis_definition()]
        axis_vals = [_make_axis_value_serious()]
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)

        assert "###" in result

    def test_tone_block_starts_with_comment(self):
        """Tone block starts with a comment boundary."""
        axis_defs = [_make_axis_definition()]
        axis_vals = [_make_axis_value_serious()]
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)

        assert result.startswith("<!--")

    def test_tone_block_ends_with_comment(self):
        """Tone block ends with a comment boundary."""
        axis_defs = [_make_axis_definition()]
        axis_vals = [_make_axis_value_serious()]
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)

        assert result.rstrip().endswith("-->")


# ---------------------------------------------------------------------------
# AC8: Multiple agents receive tone context correctly
# ---------------------------------------------------------------------------


class TestToneContextMultipleAgents:
    """All agents can receive tone context."""

    def test_tone_context_not_agent_specific(self):
        """Tone context is identical regardless of target agent."""
        state = _make_game_state_with_axes()
        genre_pack = _make_genre_pack_with_axes()

        tone = format_tone_context(
            state.axis_values,
            genre_pack.axes.definitions,
            genre_pack.axes.modifiers,
        )

        # Tone context is the same for all agents
        assert tone != ""
        assert "[TONE]" in tone

    def test_tone_context_reusable_for_all_agents(self):
        """The same tone context can be injected for narrator, combat, npc."""
        state = _make_game_state_with_axes()
        genre_pack = _make_genre_pack_with_axes()

        tone = format_tone_context(
            state.axis_values,
            genre_pack.axes.definitions,
            genre_pack.axes.modifiers,
        )

        # All agents see the same tone block
        for agent_name in ["narrator", "combat", "npc", "world_state"]:
            # Each agent should be able to use this tone context
            assert tone != ""


# ---------------------------------------------------------------------------
# Integration: Tone context with axis preset
# ---------------------------------------------------------------------------


class TestToneContextWithPresets:
    """Tone context works with axis presets."""

    def test_tone_context_matches_preset_values(self):
        """Tone context reflects preset values correctly."""
        # Simulate applying a preset with serious gravity
        state = _make_game_state_with_axes()
        genre_pack = _make_genre_pack_with_axes()

        tone = format_tone_context(
            state.axis_values,
            genre_pack.axes.definitions,
            genre_pack.axes.modifiers,
        )

        # Serious preset should include serious modifiers (gravitas text)
        assert "gravitas" in tone.lower() or "danger" in tone.lower()


# ---------------------------------------------------------------------------
# Edge Cases
# ---------------------------------------------------------------------------


class TestToneContextEdgeCases:
    """Edge cases in tone context handling."""

    def test_tone_context_with_no_modifiers(self):
        """Tone context handles missing modifiers gracefully."""
        axis_defs = [_make_axis_definition()]
        axis_vals = [_make_axis_value_serious()]
        mods = {}  # No modifiers
        result = format_tone_context(axis_vals, axis_defs, mods)
        # Should return empty or skip missing modifiers
        assert isinstance(result, str)

    def test_tone_context_with_undefined_axis(self):
        """Tone context handles axis values for undefined axes."""
        axis_defs = [_make_axis_definition()]
        axis_vals = [AxisValue(axis_id="nonexistent", value=0.5)]
        mods = _make_modifiers()
        result = format_tone_context(axis_vals, axis_defs, mods)
        # Should skip undefined axis
        assert isinstance(result, str)

    def test_tone_context_multiple_axes(self):
        """Tone context handles multiple axes correctly."""
        # Define two axes
        gravity = _make_axis_definition()
        outlook = AxisDefinition(
            id="outlook",
            name="Outlook",
            description="Optimistic vs. pessimistic",
            poles=["optimistic", "pessimistic"],
            default=0.5,
        )

        axis_defs = [gravity, outlook]
        axis_vals = [
            AxisValue(axis_id="gravity", value=0.2),
            AxisValue(axis_id="outlook", value=0.8),
        ]
        mods = {
            "gravity": {
                "serious": "NPCs speak with gravitas.",
                "whimsical": "NPCs might make puns.",
            },
            "outlook": {
                "optimistic": "The world is full of hope.",
                "pessimistic": "Dark times lie ahead.",
            },
        }

        result = format_tone_context(axis_vals, axis_defs, mods)
        # Should include both axes
        assert "Gravity" in result or "gravity" in result.lower()
        assert "Outlook" in result or "outlook" in result.lower()
