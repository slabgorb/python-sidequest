"""Tests for world state agent trope awareness.

Story 16-3: World state agent trope awareness — trigger evaluation and activation

The world state agent evaluates trope triggers against current game events/state,
activates tropes when conditions are met, progresses active tropes based on
narrative developments, and provides trope context to other agents via GameState.

Builds on:
  16-1: TropeDefinition model (triggers, narrative_hints, tension_level)
  16-2: TropeState/TropeStatus in GameState (activate/progress/resolve operations)

Acceptance criteria:
  AC1: World state agent evaluates trope triggers against current game state
  AC2: Agent activates tropes when conditions are met
  AC3: Agent progresses trope state (inactive → active → resolved)
  AC4: Trope state changes are persisted in GameState
  AC5: Trope evaluation integrates with existing agent event loop
"""

from __future__ import annotations

import pytest

from sidequest.agents.world_state import (
    WORLD_STATE_SYSTEM_PROMPT,
    evaluate_trope_triggers,
    format_world_state_context,
)
from sidequest.game.state import GameState, TropeStatus
from sidequest.genre.models import TropeCategory, TropeDefinition


# ---------------------------------------------------------------------------
# Fixtures — reusable trope definitions and game states
# ---------------------------------------------------------------------------


def _betrayal_trope() -> TropeDefinition:
    return TropeDefinition(
        id="betrayal",
        name="The Betrayal",
        description="A trusted ally turns traitor.",
        category=TropeCategory.REVELATION,
        triggers=["npc_trusted", "secret_revealed"],
        narrative_hints=["Foreshadow with suspicious behavior"],
        tension_level=0.8,
    )


def _corruption_trope() -> TropeDefinition:
    return TropeDefinition(
        id="corruption_arc",
        name="Corruption Arc",
        description="Dark power slowly corrupts a character.",
        category=TropeCategory.CONFLICT,
        triggers=["dark_magic_used", "forbidden_artifact_found"],
        narrative_hints=["Subtle personality shifts"],
        tension_level=0.7,
    )


def _reluctant_hero_trope() -> TropeDefinition:
    return TropeDefinition(
        id="reluctant_hero",
        name="Reluctant Hero",
        description="The hero resists the call to adventure.",
        category=TropeCategory.ORIGIN,
        triggers=["quest_offered", "danger_approaches"],
        narrative_hints=["Hero expresses doubt"],
        tension_level=0.4,
    )


def _no_trigger_trope() -> TropeDefinition:
    return TropeDefinition(
        id="no_triggers",
        name="Ambient Dread",
        description="A pervasive sense of unease.",
        category=TropeCategory.RECURRING,
        triggers=[],
        tension_level=0.3,
    )


# ---------------------------------------------------------------------------
# AC1: Trigger evaluation — matching events against trope triggers
# ---------------------------------------------------------------------------


class TestTriggerEvaluation:
    """AC1: evaluate_trope_triggers matches game events to trope triggers."""

    def test_single_event_matches_single_trigger(self) -> None:
        """A single event matching one trigger returns that trope."""
        tropes = [_betrayal_trope()]
        events = ["secret_revealed"]
        matched = evaluate_trope_triggers(tropes, events, GameState())
        assert len(matched) == 1
        assert matched[0].id == "betrayal"

    def test_no_events_no_matches(self) -> None:
        """Empty events list produces no matches."""
        tropes = [_betrayal_trope(), _corruption_trope()]
        matched = evaluate_trope_triggers(tropes, [], GameState())
        assert matched == []

    def test_no_tropes_no_matches(self) -> None:
        """Empty trope list produces no matches."""
        matched = evaluate_trope_triggers([], ["secret_revealed"], GameState())
        assert matched == []

    def test_event_matches_multiple_tropes(self) -> None:
        """One event can trigger multiple tropes if they share a trigger."""
        trope_a = TropeDefinition(
            id="trope_a",
            name="A",
            description="D",
            category=TropeCategory.CONFLICT,
            triggers=["battle_begins"],
        )
        trope_b = TropeDefinition(
            id="trope_b",
            name="B",
            description="D",
            category=TropeCategory.CLIMAX,
            triggers=["battle_begins", "boss_appears"],
        )
        matched = evaluate_trope_triggers(
            [trope_a, trope_b], ["battle_begins"], GameState()
        )
        assert len(matched) == 2

    def test_multiple_events_match_different_tropes(self) -> None:
        """Different events can trigger different tropes."""
        tropes = [_betrayal_trope(), _corruption_trope()]
        events = ["secret_revealed", "dark_magic_used"]
        matched = evaluate_trope_triggers(tropes, events, GameState())
        assert len(matched) == 2
        matched_ids = {t.id for t in matched}
        assert matched_ids == {"betrayal", "corruption_arc"}

    def test_unmatched_event_ignored(self) -> None:
        """Events that match no trope triggers produce no matches."""
        tropes = [_betrayal_trope()]
        events = ["player_rests", "merchant_visited"]
        matched = evaluate_trope_triggers(tropes, events, GameState())
        assert matched == []

    def test_trope_with_no_triggers_never_matches(self) -> None:
        """A trope with empty triggers list is never matched by events."""
        tropes = [_no_trigger_trope()]
        events = ["anything", "everything"]
        matched = evaluate_trope_triggers(tropes, events, GameState())
        assert matched == []

    def test_any_trigger_sufficient(self) -> None:
        """A trope matches if ANY of its triggers match (OR logic)."""
        trope = _betrayal_trope()  # triggers: ["npc_trusted", "secret_revealed"]
        # Only one trigger matches
        matched = evaluate_trope_triggers([trope], ["npc_trusted"], GameState())
        assert len(matched) == 1

    def test_duplicate_events_dont_duplicate_matches(self) -> None:
        """Same event appearing twice doesn't return the trope twice."""
        tropes = [_betrayal_trope()]
        events = ["secret_revealed", "secret_revealed"]
        matched = evaluate_trope_triggers(tropes, events, GameState())
        assert len(matched) == 1


# ---------------------------------------------------------------------------
# AC2: Auto-activation — tropes activated when triggers fire
# ---------------------------------------------------------------------------


class TestTropeAutoActivation:
    """AC2: evaluate_trope_triggers skips already-active tropes."""

    def test_already_active_trope_not_returned(self) -> None:
        """A trope that is already active in GameState is not re-triggered."""
        gs = GameState()
        gs.activate_trope("betrayal")
        tropes = [_betrayal_trope()]
        events = ["secret_revealed"]
        matched = evaluate_trope_triggers(tropes, events, gs)
        assert matched == []

    def test_already_progressing_trope_not_returned(self) -> None:
        """A progressing trope is not re-triggered."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.3)
        tropes = [_corruption_trope()]
        events = ["dark_magic_used"]
        matched = evaluate_trope_triggers(tropes, events, gs)
        assert matched == []

    def test_resolved_trope_can_retrigger(self) -> None:
        """A resolved trope CAN be re-triggered (new instance)."""
        gs = GameState()
        gs.activate_trope("betrayal")
        gs.resolve_trope("betrayal")
        tropes = [_betrayal_trope()]
        events = ["secret_revealed"]
        matched = evaluate_trope_triggers(tropes, events, gs)
        assert len(matched) == 1
        assert matched[0].id == "betrayal"

    def test_mix_active_and_dormant_tropes(self) -> None:
        """Only dormant/resolved tropes are returned; active ones filtered out."""
        gs = GameState()
        gs.activate_trope("betrayal")
        tropes = [_betrayal_trope(), _corruption_trope()]
        events = ["secret_revealed", "dark_magic_used"]
        matched = evaluate_trope_triggers(tropes, events, gs)
        assert len(matched) == 1
        assert matched[0].id == "corruption_arc"


# ---------------------------------------------------------------------------
# AC3: Trope progression via narrative events
# ---------------------------------------------------------------------------


class TestTropeProgression:
    """AC3: World state agent progresses tropes based on narrative events.

    These tests verify that format_world_state_context includes trope
    progression info and that the progression data is accessible.
    """

    def test_active_trope_in_context(self) -> None:
        """Active tropes appear in format_world_state_context output."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        ctx = format_world_state_context(gs)
        assert "corruption_arc" in ctx

    def test_progressing_trope_shows_progression(self) -> None:
        """Progressing tropes show progression value in context."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.6, note="Growing darkness")
        ctx = format_world_state_context(gs)
        assert "0.6" in ctx or "60" in ctx

    def test_resolved_tropes_not_in_active_context(self) -> None:
        """Resolved tropes should not appear in the active tropes context section."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.resolve_trope("corruption_arc")
        ctx = format_world_state_context(gs)
        # The context should either not mention the trope or mark it resolved
        # It should NOT list it as active
        assert "active" not in ctx.lower() or "corruption_arc" not in ctx

    def test_multiple_active_tropes_in_context(self) -> None:
        """Multiple active tropes all appear in context."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.activate_trope("reluctant_hero")
        ctx = format_world_state_context(gs)
        assert "corruption_arc" in ctx
        assert "reluctant_hero" in ctx

    def test_trope_notes_in_context(self) -> None:
        """Trope notes appear in context for narrative continuity."""
        gs = GameState()
        gs.activate_trope("corruption_arc", notes=["Baron's eyes darken"])
        ctx = format_world_state_context(gs)
        assert "Baron's eyes darken" in ctx


# ---------------------------------------------------------------------------
# AC4: Trope state changes persisted in GameState
# ---------------------------------------------------------------------------


class TestTropePersistenceInContext:
    """AC4: Trope state changes are reflected in GameState and context."""

    def test_trope_status_in_context(self) -> None:
        """Trope status (active/progressing) appears in context."""
        gs = GameState()
        gs.activate_trope("betrayal")
        ctx = format_world_state_context(gs)
        assert "active" in ctx.lower()

    def test_progressing_status_in_context(self) -> None:
        """Progressing status is visible in context."""
        gs = GameState()
        gs.activate_trope("betrayal")
        gs.progress_trope("betrayal", 0.5)
        ctx = format_world_state_context(gs)
        assert "progressing" in ctx.lower()


# ---------------------------------------------------------------------------
# AC5: System prompt includes trope awareness
# ---------------------------------------------------------------------------


class TestWorldStatePromptTropeAwareness:
    """AC5: World State system prompt includes trope evaluation instructions."""

    def test_prompt_mentions_tropes(self) -> None:
        """System prompt references tropes for agent awareness."""
        assert "trope" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_triggers(self) -> None:
        """System prompt mentions trigger evaluation."""
        assert "trigger" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_activation(self) -> None:
        """System prompt mentions trope activation."""
        assert "activat" in WORLD_STATE_SYSTEM_PROMPT.lower()


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestTropeAwarenessEdgeCases:
    """Edge cases for trope awareness integration."""

    def test_evaluate_with_empty_game_state(self) -> None:
        """Evaluation works with a default (empty) GameState."""
        tropes = [_reluctant_hero_trope()]
        events = ["quest_offered"]
        matched = evaluate_trope_triggers(tropes, events, GameState())
        assert len(matched) == 1

    def test_evaluate_returns_trope_definitions(self) -> None:
        """evaluate_trope_triggers returns TropeDefinition objects."""
        tropes = [_betrayal_trope()]
        events = ["secret_revealed"]
        matched = evaluate_trope_triggers(tropes, events, GameState())
        assert all(isinstance(t, TropeDefinition) for t in matched)

    def test_context_with_no_tropes_omits_section(self) -> None:
        """Context with no active tropes doesn't show a trope section."""
        gs = GameState()
        ctx = format_world_state_context(gs)
        # Should not have a trope header when no tropes exist
        assert "Trope" not in ctx and "trope" not in ctx

    def test_all_tropes_already_active_returns_empty(self) -> None:
        """When every matching trope is already active, result is empty."""
        gs = GameState()
        gs.activate_trope("betrayal")
        gs.activate_trope("corruption_arc")
        tropes = [_betrayal_trope(), _corruption_trope()]
        events = ["secret_revealed", "dark_magic_used"]
        matched = evaluate_trope_triggers(tropes, events, gs)
        assert matched == []

    def test_trope_tension_level_accessible(self) -> None:
        """Matched tropes retain their tension_level for priority decisions."""
        tropes = [_betrayal_trope()]  # tension_level=0.8
        events = ["secret_revealed"]
        matched = evaluate_trope_triggers(tropes, events, GameState())
        assert matched[0].tension_level == 0.8

    def test_context_trope_section_header(self) -> None:
        """Active tropes section has a recognizable header."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        ctx = format_world_state_context(gs)
        # Expect some kind of trope header/section marker
        assert "Trope" in ctx or "trope" in ctx
