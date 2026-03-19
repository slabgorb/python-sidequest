"""Tests for narrator trope integration — narrative pressure injection.

Story 16-4: Narrator trope integration — narrative pressure injection into narrator responses

The narrator agent receives active trope context (narrative_hints, tension_level)
and uses it to shape narrative tone and content. Trope context is formatted as a
dedicated prompt section injected into the narrator's system prompt.

Builds on:
  16-1: TropeDefinition model (narrative_hints, tension_level)
  16-2: TropeState/TropeStatus in GameState (activate/progress/resolve)
  16-3: World state agent trope awareness (evaluate_trope_triggers)

Acceptance criteria:
  AC1: format_trope_context produces a narrator-consumable prompt section
  AC2: Narrative hints from active tropes are surfaced in trope context
  AC3: Tension level influences tone guidance (higher → more urgent/dramatic)
  AC4: compose_narrator_prompt includes trope awareness section when tropes active
  AC5: Edge cases — no active tropes, multiple tropes, resolved excluded
"""

from __future__ import annotations

from sidequest.agents.narrator import (
    compose_narrator_prompt,
    format_trope_context,
)
from sidequest.game.state import GameState, TropeStatus
from sidequest.genre.models import TropeCategory, TropeDefinition


# ---------------------------------------------------------------------------
# Fixtures — reusable trope definitions
# ---------------------------------------------------------------------------


def _betrayal_trope() -> TropeDefinition:
    return TropeDefinition(
        id="betrayal",
        name="The Betrayal",
        description="A trusted ally turns traitor.",
        category=TropeCategory.REVELATION,
        triggers=["npc_trusted", "secret_revealed"],
        narrative_hints=[
            "Foreshadow with suspicious behavior",
            "Allies exchange uneasy glances",
        ],
        tension_level=0.8,
    )


def _corruption_trope() -> TropeDefinition:
    return TropeDefinition(
        id="corruption_arc",
        name="Corruption Arc",
        description="Dark power slowly corrupts a character.",
        category=TropeCategory.CONFLICT,
        triggers=["dark_magic_used", "forbidden_artifact_found"],
        narrative_hints=[
            "Subtle personality shifts",
            "Shadows cling unnaturally",
        ],
        tension_level=0.7,
    )


def _reluctant_hero_trope() -> TropeDefinition:
    return TropeDefinition(
        id="reluctant_hero",
        name="Reluctant Hero",
        description="The hero resists the call to adventure.",
        category=TropeCategory.ORIGIN,
        triggers=["quest_offered", "danger_approaches"],
        narrative_hints=["Hero expresses doubt and hesitation"],
        tension_level=0.3,
    )


def _high_tension_trope() -> TropeDefinition:
    return TropeDefinition(
        id="final_stand",
        name="The Final Stand",
        description="Everything rides on this last confrontation.",
        category=TropeCategory.CLIMAX,
        triggers=["boss_appears"],
        narrative_hints=["No retreat possible", "Time is running out"],
        tension_level=1.0,
    )


def _low_tension_trope() -> TropeDefinition:
    return TropeDefinition(
        id="peaceful_interlude",
        name="Peaceful Interlude",
        description="A brief respite from danger.",
        category=TropeCategory.RECURRING,
        triggers=["camp_made"],
        narrative_hints=["Characters reflect on their journey"],
        tension_level=0.1,
    )


def _no_hints_trope() -> TropeDefinition:
    return TropeDefinition(
        id="ambient_dread",
        name="Ambient Dread",
        description="A pervasive sense of unease.",
        category=TropeCategory.RECURRING,
        triggers=[],
        narrative_hints=[],
        tension_level=0.5,
    )


# ---------------------------------------------------------------------------
# AC1: format_trope_context produces narrator-consumable prompt section
# ---------------------------------------------------------------------------


class TestFormatTropeContext:
    """AC1: format_trope_context turns active tropes + definitions into a prompt section."""

    def test_returns_string(self) -> None:
        """Output is a string suitable for prompt injection."""
        gs = GameState()
        gs.activate_trope("betrayal")
        trope_defs = [_betrayal_trope()]
        result = format_trope_context(gs, trope_defs)
        assert isinstance(result, str)

    def test_includes_trope_name(self) -> None:
        """Active trope's name appears in the context."""
        gs = GameState()
        gs.activate_trope("betrayal")
        trope_defs = [_betrayal_trope()]
        result = format_trope_context(gs, trope_defs)
        assert "The Betrayal" in result

    def test_includes_trope_description(self) -> None:
        """Active trope's description appears for narrator understanding."""
        gs = GameState()
        gs.activate_trope("betrayal")
        trope_defs = [_betrayal_trope()]
        result = format_trope_context(gs, trope_defs)
        assert "trusted ally turns traitor" in result

    def test_includes_section_header(self) -> None:
        """Output has a recognizable section header for prompt structure."""
        gs = GameState()
        gs.activate_trope("betrayal")
        trope_defs = [_betrayal_trope()]
        result = format_trope_context(gs, trope_defs)
        # Expect a header like [ACTIVE TROPES] or ## Active Tropes
        assert "TROPE" in result.upper() or "trope" in result.lower()

    def test_includes_trope_status(self) -> None:
        """Trope status (active/progressing) is included for narrator awareness."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.6)
        trope_defs = [_corruption_trope()]
        result = format_trope_context(gs, trope_defs)
        assert "progressing" in result.lower()

    def test_includes_progression_value(self) -> None:
        """Progression value is surfaced so narrator knows how far along a trope is."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.6)
        trope_defs = [_corruption_trope()]
        result = format_trope_context(gs, trope_defs)
        assert "0.6" in result or "60" in result


# ---------------------------------------------------------------------------
# AC2: Narrative hints surfaced in trope context
# ---------------------------------------------------------------------------


class TestNarrativeHintsInjection:
    """AC2: narrative_hints from TropeDefinition are surfaced for narrator use."""

    def test_single_hint_present(self) -> None:
        """A trope's narrative hint appears in the context."""
        gs = GameState()
        gs.activate_trope("betrayal")
        trope_defs = [_betrayal_trope()]
        result = format_trope_context(gs, trope_defs)
        assert "Foreshadow with suspicious behavior" in result

    def test_all_hints_present(self) -> None:
        """All narrative hints for a trope are included."""
        gs = GameState()
        gs.activate_trope("betrayal")
        trope_defs = [_betrayal_trope()]
        result = format_trope_context(gs, trope_defs)
        assert "Foreshadow with suspicious behavior" in result
        assert "Allies exchange uneasy glances" in result

    def test_hints_from_multiple_tropes(self) -> None:
        """Narrative hints from all active tropes appear."""
        gs = GameState()
        gs.activate_trope("betrayal")
        gs.activate_trope("corruption_arc")
        trope_defs = [_betrayal_trope(), _corruption_trope()]
        result = format_trope_context(gs, trope_defs)
        assert "Foreshadow with suspicious behavior" in result
        assert "Subtle personality shifts" in result

    def test_no_hints_trope_still_included(self) -> None:
        """A trope with empty narrative_hints is still listed (without hints section)."""
        gs = GameState()
        gs.activate_trope("ambient_dread")
        trope_defs = [_no_hints_trope()]
        result = format_trope_context(gs, trope_defs)
        assert "Ambient Dread" in result


# ---------------------------------------------------------------------------
# AC3: Tension level influences tone guidance
# ---------------------------------------------------------------------------


class TestTensionLevelInfluence:
    """AC3: tension_level produces tone guidance — higher tension = more dramatic."""

    def test_high_tension_produces_urgent_guidance(self) -> None:
        """High tension (>=0.8) produces urgent/dramatic tone guidance."""
        gs = GameState()
        gs.activate_trope("final_stand")
        trope_defs = [_high_tension_trope()]
        result = format_trope_context(gs, trope_defs)
        result_lower = result.lower()
        assert any(
            word in result_lower
            for word in ["urgent", "dramatic", "intense", "critical", "dire"]
        )

    def test_low_tension_produces_subtle_guidance(self) -> None:
        """Low tension (<=0.3) produces subtle/understated tone guidance."""
        gs = GameState()
        gs.activate_trope("peaceful_interlude")
        trope_defs = [_low_tension_trope()]
        result = format_trope_context(gs, trope_defs)
        result_lower = result.lower()
        assert any(
            word in result_lower
            for word in ["subtle", "understated", "gentle", "quiet", "calm"]
        )

    def test_medium_tension_produces_moderate_guidance(self) -> None:
        """Medium tension (0.4-0.7) produces moderate tone guidance."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        trope_defs = [_corruption_trope()]  # tension_level=0.7
        result = format_trope_context(gs, trope_defs)
        result_lower = result.lower()
        # Should indicate growing tension without full urgency
        assert any(
            word in result_lower
            for word in ["growing", "rising", "building", "mounting", "moderate", "tension"]
        )

    def test_tension_level_value_included(self) -> None:
        """The numeric tension level is included for precision."""
        gs = GameState()
        gs.activate_trope("betrayal")
        trope_defs = [_betrayal_trope()]  # tension_level=0.8
        result = format_trope_context(gs, trope_defs)
        assert "0.8" in result

    def test_multiple_tropes_highest_tension_drives_overall_tone(self) -> None:
        """When multiple tropes active, the highest tension shapes overall guidance."""
        gs = GameState()
        gs.activate_trope("peaceful_interlude")
        gs.activate_trope("final_stand")
        trope_defs = [_low_tension_trope(), _high_tension_trope()]
        result = format_trope_context(gs, trope_defs)
        result_lower = result.lower()
        # Overall tone should reflect the highest tension (1.0)
        assert any(
            word in result_lower
            for word in ["urgent", "dramatic", "intense", "critical", "dire"]
        )


# ---------------------------------------------------------------------------
# AC4: compose_narrator_prompt includes trope section when active
# ---------------------------------------------------------------------------


class TestComposeNarratorPrompt:
    """AC4: compose_narrator_prompt injects trope context into the full prompt."""

    def test_trope_section_in_composed_prompt(self) -> None:
        """Composed prompt includes trope context when tropes are active."""
        gs = GameState()
        gs.activate_trope("betrayal")
        trope_defs = [_betrayal_trope()]
        prompt = compose_narrator_prompt(gs, trope_defs)
        assert "The Betrayal" in prompt

    def test_base_prompt_still_present(self) -> None:
        """The base narrator system prompt is preserved in composed output."""
        gs = GameState()
        gs.activate_trope("betrayal")
        trope_defs = [_betrayal_trope()]
        prompt = compose_narrator_prompt(gs, trope_defs)
        assert "NARRATOR agent" in prompt

    def test_genre_extension_still_works(self) -> None:
        """Genre extension is still included alongside trope context."""
        gs = GameState()
        gs.activate_trope("betrayal")
        trope_defs = [_betrayal_trope()]
        prompt = compose_narrator_prompt(gs, trope_defs, genre_extension="Dark and gritty tone")
        assert "Dark and gritty tone" in prompt
        assert "The Betrayal" in prompt

    def test_no_active_tropes_no_trope_section(self) -> None:
        """When no tropes active, the trope section is omitted."""
        gs = GameState()
        trope_defs = [_betrayal_trope()]  # defined but not active
        prompt = compose_narrator_prompt(gs, trope_defs)
        assert "The Betrayal" not in prompt

    def test_narrative_hints_in_composed_prompt(self) -> None:
        """Narrative hints from active tropes appear in the composed prompt."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        trope_defs = [_corruption_trope()]
        prompt = compose_narrator_prompt(gs, trope_defs)
        assert "Subtle personality shifts" in prompt

    def test_tension_guidance_in_composed_prompt(self) -> None:
        """Tension-based tone guidance appears in the composed prompt."""
        gs = GameState()
        gs.activate_trope("final_stand")
        trope_defs = [_high_tension_trope()]
        prompt = compose_narrator_prompt(gs, trope_defs)
        prompt_lower = prompt.lower()
        assert any(
            word in prompt_lower
            for word in ["urgent", "dramatic", "intense", "critical", "dire"]
        )


# ---------------------------------------------------------------------------
# AC5: Edge cases
# ---------------------------------------------------------------------------


class TestNarratorTropeEdgeCases:
    """AC5: Edge cases for narrator trope integration."""

    def test_no_active_tropes_returns_empty_context(self) -> None:
        """No active tropes produces empty string from format_trope_context."""
        gs = GameState()
        trope_defs = [_betrayal_trope()]
        result = format_trope_context(gs, trope_defs)
        assert result == ""

    def test_empty_trope_defs_returns_empty_context(self) -> None:
        """Empty trope definitions list returns empty context."""
        gs = GameState()
        gs.activate_trope("betrayal")
        result = format_trope_context(gs, [])
        assert result == ""

    def test_resolved_tropes_excluded(self) -> None:
        """Resolved tropes do not appear in narrator trope context."""
        gs = GameState()
        gs.activate_trope("betrayal")
        gs.resolve_trope("betrayal")
        trope_defs = [_betrayal_trope()]
        result = format_trope_context(gs, trope_defs)
        assert "The Betrayal" not in result

    def test_dormant_tropes_excluded(self) -> None:
        """Dormant tropes do not appear in narrator trope context."""
        gs = GameState()
        # Add a dormant trope directly (not via activate_trope which sets active)
        from sidequest.game.state import TropeState

        gs.active_tropes.append(
            TropeState(trope_definition_id="betrayal", status=TropeStatus.DORMANT)
        )
        trope_defs = [_betrayal_trope()]
        result = format_trope_context(gs, trope_defs)
        assert "The Betrayal" not in result

    def test_multiple_active_tropes_all_included(self) -> None:
        """Multiple active tropes all appear in context."""
        gs = GameState()
        gs.activate_trope("betrayal")
        gs.activate_trope("corruption_arc")
        gs.activate_trope("reluctant_hero")
        trope_defs = [_betrayal_trope(), _corruption_trope(), _reluctant_hero_trope()]
        result = format_trope_context(gs, trope_defs)
        assert "The Betrayal" in result
        assert "Corruption Arc" in result
        assert "Reluctant Hero" in result

    def test_active_trope_without_matching_definition_skipped(self) -> None:
        """Active trope with no matching TropeDefinition is silently skipped."""
        gs = GameState()
        gs.activate_trope("unknown_trope_id")
        trope_defs = [_betrayal_trope()]  # doesn't include "unknown_trope_id"
        result = format_trope_context(gs, trope_defs)
        # Should not crash, should return empty since no definitions match
        assert result == ""

    def test_mix_of_active_resolved_dormant(self) -> None:
        """Only active/progressing tropes appear; resolved and dormant excluded."""
        gs = GameState()
        from sidequest.game.state import TropeState

        # Active
        gs.activate_trope("betrayal")
        # Progressing
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.5)
        # Resolved
        gs.activate_trope("reluctant_hero")
        gs.resolve_trope("reluctant_hero")
        # Dormant
        gs.active_tropes.append(
            TropeState(trope_definition_id="peaceful_interlude", status=TropeStatus.DORMANT)
        )

        trope_defs = [
            _betrayal_trope(),
            _corruption_trope(),
            _reluctant_hero_trope(),
            _low_tension_trope(),
        ]
        result = format_trope_context(gs, trope_defs)
        assert "The Betrayal" in result
        assert "Corruption Arc" in result
        assert "Reluctant Hero" not in result
        assert "Peaceful Interlude" not in result
