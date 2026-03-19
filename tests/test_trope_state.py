"""Tests for trope state tracking in GameState.

Story 16-2: Trope state tracking in GameState
TDD RED — all tests should fail until implementation exists.

TropeState is the runtime instance of a TropeDefinition — when the world state
agent activates a narrative trope, a TropeState is created and tracked in
GameState.active_tropes. It records status, progression, timestamps, and notes
so the narrator and world state agents can drive the story arc.

Acceptance criteria:
  AC1: TropeStatus enum (dormant, active, progressing, resolved)
  AC2: TropeState Pydantic model (id auto-gen, trope_definition_id, status,
       progression 0-1, activated_at, resolved_at, notes)
  AC3: GameState.active_tropes field (list[TropeState])
  AC4: Operations — activate_trope, progress_trope, resolve_trope,
       get_active_tropes, get_tropes_by_status
  AC5: Serialization — save/load GameState with trope state intact
  AC6: Edge cases — activate already-active, resolve unactivated,
       progression bounds, duplicate trope_definition_ids
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from sidequest.game.state import GameState, TropeState, TropeStatus


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_trope_state(
    trope_definition_id: str = "corruption_arc",
    status: TropeStatus = TropeStatus.DORMANT,
    progression: float = 0.0,
    **kwargs: Any,
) -> TropeState:
    """Build a TropeState with sensible defaults for testing."""
    return TropeState(
        trope_definition_id=trope_definition_id,
        status=status,
        progression=progression,
        **kwargs,
    )


# ---------------------------------------------------------------------------
# AC1: TropeStatus enum
# ---------------------------------------------------------------------------


class TestTropeStatus:
    """AC1: TropeStatus covers the lifecycle states of a trope instance."""

    def test_dormant_value(self) -> None:
        assert TropeStatus.DORMANT == "dormant"

    def test_active_value(self) -> None:
        assert TropeStatus.ACTIVE == "active"

    def test_progressing_value(self) -> None:
        assert TropeStatus.PROGRESSING == "progressing"

    def test_resolved_value(self) -> None:
        assert TropeStatus.RESOLVED == "resolved"

    def test_status_is_string_enum(self) -> None:
        """All TropeStatus values are strings for JSON serialization."""
        for member in TropeStatus:
            assert isinstance(member.value, str)

    def test_exactly_four_members(self) -> None:
        """TropeStatus has exactly four lifecycle states."""
        assert len(TropeStatus) == 4


# ---------------------------------------------------------------------------
# AC2: TropeState model — fields and defaults
# ---------------------------------------------------------------------------


class TestTropeStateModel:
    """AC2: TropeState tracks a runtime trope instance."""

    def test_minimal_creation(self) -> None:
        """TropeState requires trope_definition_id; rest has defaults."""
        ts = TropeState(trope_definition_id="corruption_arc")
        assert ts.trope_definition_id == "corruption_arc"

    def test_id_auto_generated(self) -> None:
        """TropeState.id is auto-generated as a non-empty string."""
        ts = TropeState(trope_definition_id="corruption_arc")
        assert ts.id != ""
        assert isinstance(ts.id, str)

    def test_ids_are_unique(self) -> None:
        """Each TropeState gets a unique id."""
        ts1 = TropeState(trope_definition_id="trope_a")
        ts2 = TropeState(trope_definition_id="trope_b")
        assert ts1.id != ts2.id

    def test_explicit_id(self) -> None:
        """TropeState accepts an explicit id, overriding auto-gen."""
        ts = TropeState(id="my-id", trope_definition_id="trope_a")
        assert ts.id == "my-id"

    def test_default_status_dormant(self) -> None:
        """New trope states default to DORMANT."""
        ts = TropeState(trope_definition_id="trope_a")
        assert ts.status == TropeStatus.DORMANT

    def test_default_progression_zero(self) -> None:
        """Progression defaults to 0.0 (not started)."""
        ts = TropeState(trope_definition_id="trope_a")
        assert ts.progression == 0.0

    def test_default_activated_at_none(self) -> None:
        """activated_at is None until the trope is activated."""
        ts = TropeState(trope_definition_id="trope_a")
        assert ts.activated_at is None

    def test_default_resolved_at_none(self) -> None:
        """resolved_at is None until the trope is resolved."""
        ts = TropeState(trope_definition_id="trope_a")
        assert ts.resolved_at is None

    def test_default_notes_empty(self) -> None:
        """Notes default to an empty list."""
        ts = TropeState(trope_definition_id="trope_a")
        assert ts.notes == []

    def test_full_construction(self) -> None:
        """TropeState with all fields populated."""
        now = datetime.now(tz=timezone.utc)
        ts = TropeState(
            id="ts-001",
            trope_definition_id="corruption_arc",
            status=TropeStatus.PROGRESSING,
            progression=0.6,
            activated_at=now,
            resolved_at=None,
            notes=["Baron showing signs of corruption", "Villagers uneasy"],
        )
        assert ts.id == "ts-001"
        assert ts.trope_definition_id == "corruption_arc"
        assert ts.status == TropeStatus.PROGRESSING
        assert ts.progression == 0.6
        assert ts.activated_at == now
        assert ts.resolved_at is None
        assert len(ts.notes) == 2

    def test_notes_is_list_of_strings(self) -> None:
        """Notes stores string entries."""
        ts = TropeState(
            trope_definition_id="trope_a",
            notes=["First note", "Second note"],
        )
        assert all(isinstance(n, str) for n in ts.notes)
        assert ts.notes[0] == "First note"


# ---------------------------------------------------------------------------
# AC2: TropeState validation
# ---------------------------------------------------------------------------


class TestTropeStateValidation:
    """AC2: Validation — progression bounded, required fields enforced."""

    def test_missing_trope_definition_id_raises(self) -> None:
        """trope_definition_id is required."""
        with pytest.raises(Exception):
            TropeState()

    def test_progression_min_zero(self) -> None:
        """Progression must be >= 0.0."""
        with pytest.raises(Exception):
            TropeState(trope_definition_id="t", progression=-0.1)

    def test_progression_max_one(self) -> None:
        """Progression must be <= 1.0."""
        with pytest.raises(Exception):
            TropeState(trope_definition_id="t", progression=1.5)

    def test_progression_zero_valid(self) -> None:
        ts = TropeState(trope_definition_id="t", progression=0.0)
        assert ts.progression == 0.0

    def test_progression_one_valid(self) -> None:
        ts = TropeState(trope_definition_id="t", progression=1.0)
        assert ts.progression == 1.0

    def test_progression_midpoint(self) -> None:
        ts = TropeState(trope_definition_id="t", progression=0.5)
        assert ts.progression == 0.5

    def test_status_string_coercion(self) -> None:
        """Status accepts a raw string matching an enum value."""
        ts = TropeState(trope_definition_id="t", status="active")
        assert ts.status == TropeStatus.ACTIVE

    def test_invalid_status_raises(self) -> None:
        """Invalid status string raises validation error."""
        with pytest.raises(Exception):
            TropeState(trope_definition_id="t", status="exploded")


# ---------------------------------------------------------------------------
# AC2: TropeState serialization
# ---------------------------------------------------------------------------


class TestTropeStateSerialization:
    """AC2: TropeState round-trips through model_dump / model_validate."""

    def test_model_dump_contains_all_fields(self) -> None:
        now = datetime.now(tz=timezone.utc)
        ts = TropeState(
            trope_definition_id="corruption_arc",
            status=TropeStatus.ACTIVE,
            progression=0.3,
            activated_at=now,
            notes=["started"],
        )
        data = ts.model_dump()
        assert data["trope_definition_id"] == "corruption_arc"
        assert data["status"] == "active"
        assert data["progression"] == 0.3
        assert data["notes"] == ["started"]
        assert "id" in data
        assert "activated_at" in data
        assert "resolved_at" in data

    def test_round_trip(self) -> None:
        """model_dump → model_validate produces equivalent model."""
        now = datetime.now(tz=timezone.utc)
        original = TropeState(
            trope_definition_id="reluctant_hero",
            status=TropeStatus.PROGRESSING,
            progression=0.7,
            activated_at=now,
            notes=["hero refuses the call", "hero accepts reluctantly"],
        )
        data = original.model_dump()
        restored = TropeState.model_validate(data)
        assert restored.trope_definition_id == original.trope_definition_id
        assert restored.status == original.status
        assert restored.progression == original.progression
        assert restored.notes == original.notes
        assert restored.id == original.id

    def test_json_serialization(self) -> None:
        """TropeState serializes to valid JSON."""
        ts = TropeState(
            trope_definition_id="betrayal",
            status=TropeStatus.ACTIVE,
            progression=0.2,
        )
        json_str = ts.model_dump_json()
        data = json.loads(json_str)
        assert data["trope_definition_id"] == "betrayal"
        assert data["status"] == "active"


# ---------------------------------------------------------------------------
# AC3: GameState.active_tropes field
# ---------------------------------------------------------------------------


class TestGameStateActiveTropesField:
    """AC3: GameState has an active_tropes list field."""

    def test_active_tropes_defaults_empty(self) -> None:
        """GameState.active_tropes defaults to an empty list."""
        gs = GameState()
        assert gs.active_tropes == []

    def test_active_tropes_accepts_trope_states(self) -> None:
        """GameState can be constructed with TropeState instances."""
        ts = _make_trope_state()
        gs = GameState(active_tropes=[ts])
        assert len(gs.active_tropes) == 1
        assert gs.active_tropes[0].trope_definition_id == "corruption_arc"

    def test_active_tropes_multiple(self) -> None:
        """GameState can hold multiple active tropes."""
        tropes = [
            _make_trope_state("trope_a"),
            _make_trope_state("trope_b"),
            _make_trope_state("trope_c"),
        ]
        gs = GameState(active_tropes=tropes)
        assert len(gs.active_tropes) == 3

    def test_active_tropes_in_to_json(self) -> None:
        """active_tropes appears in GameState.to_json() output."""
        ts = _make_trope_state("corruption_arc", TropeStatus.ACTIVE, 0.3)
        gs = GameState(active_tropes=[ts])
        json_str = gs.to_json()
        data = json.loads(json_str)
        assert "active_tropes" in data
        assert len(data["active_tropes"]) == 1
        assert data["active_tropes"][0]["trope_definition_id"] == "corruption_arc"


# ---------------------------------------------------------------------------
# AC4: Operations — activate_trope
# ---------------------------------------------------------------------------


class TestActivateTrope:
    """AC4: GameState.activate_trope creates and tracks a new active trope."""

    def test_activate_adds_trope(self) -> None:
        """Activating a trope adds a TropeState to active_tropes."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        assert len(gs.active_tropes) == 1
        assert gs.active_tropes[0].trope_definition_id == "corruption_arc"

    def test_activate_sets_status_active(self) -> None:
        """Activated trope has status ACTIVE."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        assert gs.active_tropes[0].status == TropeStatus.ACTIVE

    def test_activate_sets_progression_zero(self) -> None:
        """Activated trope starts at progression 0.0."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        assert gs.active_tropes[0].progression == 0.0

    def test_activate_sets_activated_at(self) -> None:
        """Activated trope gets an activated_at timestamp."""
        gs = GameState()
        before = datetime.now(tz=timezone.utc)
        gs.activate_trope("corruption_arc")
        after = datetime.now(tz=timezone.utc)
        ts = gs.active_tropes[0]
        assert ts.activated_at is not None
        assert before <= ts.activated_at <= after

    def test_activate_resolved_at_is_none(self) -> None:
        """Activated trope has no resolved_at timestamp."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        assert gs.active_tropes[0].resolved_at is None

    def test_activate_returns_trope_state(self) -> None:
        """activate_trope returns the created TropeState."""
        gs = GameState()
        result = gs.activate_trope("corruption_arc")
        assert isinstance(result, TropeState)
        assert result.trope_definition_id == "corruption_arc"

    def test_activate_with_metadata_notes(self) -> None:
        """activate_trope can accept initial notes."""
        gs = GameState()
        gs.activate_trope("betrayal", notes=["Baron Aldric is the betrayer"])
        assert gs.active_tropes[0].notes == ["Baron Aldric is the betrayer"]

    def test_activate_multiple_different_tropes(self) -> None:
        """Multiple different tropes can be activated."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.activate_trope("reluctant_hero")
        assert len(gs.active_tropes) == 2
        ids = {t.trope_definition_id for t in gs.active_tropes}
        assert ids == {"corruption_arc", "reluctant_hero"}


# ---------------------------------------------------------------------------
# AC4: Operations — progress_trope
# ---------------------------------------------------------------------------


class TestProgressTrope:
    """AC4: GameState.progress_trope advances a trope's progression."""

    def test_progress_updates_value(self) -> None:
        """progress_trope sets the progression float."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.5)
        trope = gs.active_tropes[0]
        assert trope.progression == 0.5

    def test_progress_sets_status_progressing(self) -> None:
        """Progressing a trope updates status to PROGRESSING."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.3)
        assert gs.active_tropes[0].status == TropeStatus.PROGRESSING

    def test_progress_incremental(self) -> None:
        """Progression can be updated multiple times."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.3)
        gs.progress_trope("corruption_arc", 0.6)
        gs.progress_trope("corruption_arc", 0.9)
        assert gs.active_tropes[0].progression == 0.9

    def test_progress_with_note(self) -> None:
        """progress_trope can add a note about the progression."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope(
            "corruption_arc", 0.4, note="Baron's eyes darken"
        )
        trope = gs.active_tropes[0]
        assert "Baron's eyes darken" in trope.notes

    def test_progress_nonexistent_trope_raises(self) -> None:
        """Progressing a trope that isn't active raises an error."""
        gs = GameState()
        with pytest.raises(ValueError):
            gs.progress_trope("not_active", 0.5)

    def test_progress_clamped_at_one(self) -> None:
        """Progression cannot exceed 1.0."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        with pytest.raises(Exception):
            gs.progress_trope("corruption_arc", 1.5)

    def test_progress_clamped_at_zero(self) -> None:
        """Progression cannot go below 0.0."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        with pytest.raises(Exception):
            gs.progress_trope("corruption_arc", -0.1)


# ---------------------------------------------------------------------------
# AC4: Operations — resolve_trope
# ---------------------------------------------------------------------------


class TestResolveTrope:
    """AC4: GameState.resolve_trope marks a trope as resolved."""

    def test_resolve_sets_status(self) -> None:
        """Resolved trope has status RESOLVED."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.resolve_trope("corruption_arc")
        trope = gs.active_tropes[0]
        assert trope.status == TropeStatus.RESOLVED

    def test_resolve_sets_resolved_at(self) -> None:
        """Resolved trope gets a resolved_at timestamp."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        before = datetime.now(tz=timezone.utc)
        gs.resolve_trope("corruption_arc")
        after = datetime.now(tz=timezone.utc)
        trope = gs.active_tropes[0]
        assert trope.resolved_at is not None
        assert before <= trope.resolved_at <= after

    def test_resolve_sets_progression_to_one(self) -> None:
        """Resolved trope has progression 1.0 (complete)."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.5)
        gs.resolve_trope("corruption_arc")
        assert gs.active_tropes[0].progression == 1.0

    def test_resolve_with_note(self) -> None:
        """resolve_trope can add a final note."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.resolve_trope("corruption_arc", note="Baron defeated, corruption lifted")
        trope = gs.active_tropes[0]
        assert "Baron defeated, corruption lifted" in trope.notes

    def test_resolve_returns_trope_state(self) -> None:
        """resolve_trope returns the resolved TropeState."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        result = gs.resolve_trope("corruption_arc")
        assert isinstance(result, TropeState)
        assert result.status == TropeStatus.RESOLVED


# ---------------------------------------------------------------------------
# AC4: Operations — get_active_tropes, get_tropes_by_status
# ---------------------------------------------------------------------------


class TestTropeQueries:
    """AC4: Query methods for filtering tropes by status."""

    def test_get_active_tropes_empty(self) -> None:
        """get_active_tropes returns empty list when no tropes exist."""
        gs = GameState()
        assert gs.get_active_tropes() == []

    def test_get_active_tropes_filters_resolved(self) -> None:
        """get_active_tropes excludes resolved tropes."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.activate_trope("reluctant_hero")
        gs.resolve_trope("corruption_arc")
        active = gs.get_active_tropes()
        assert len(active) == 1
        assert active[0].trope_definition_id == "reluctant_hero"

    def test_get_active_tropes_includes_progressing(self) -> None:
        """get_active_tropes includes ACTIVE and PROGRESSING tropes."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.activate_trope("reluctant_hero")
        gs.progress_trope("reluctant_hero", 0.4)
        active = gs.get_active_tropes()
        assert len(active) == 2

    def test_get_tropes_by_status_active(self) -> None:
        """get_tropes_by_status filters to specified status."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.activate_trope("reluctant_hero")
        gs.progress_trope("reluctant_hero", 0.4)
        active_only = gs.get_tropes_by_status(TropeStatus.ACTIVE)
        assert len(active_only) == 1
        assert active_only[0].trope_definition_id == "corruption_arc"

    def test_get_tropes_by_status_resolved(self) -> None:
        """get_tropes_by_status can filter for resolved tropes."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.activate_trope("reluctant_hero")
        gs.resolve_trope("corruption_arc")
        resolved = gs.get_tropes_by_status(TropeStatus.RESOLVED)
        assert len(resolved) == 1
        assert resolved[0].trope_definition_id == "corruption_arc"

    def test_get_tropes_by_status_progressing(self) -> None:
        """Filter for progressing tropes only."""
        gs = GameState()
        gs.activate_trope("a")
        gs.activate_trope("b")
        gs.progress_trope("b", 0.5)
        progressing = gs.get_tropes_by_status(TropeStatus.PROGRESSING)
        assert len(progressing) == 1
        assert progressing[0].trope_definition_id == "b"

    def test_get_tropes_by_status_empty_result(self) -> None:
        """get_tropes_by_status returns empty list when no match."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        resolved = gs.get_tropes_by_status(TropeStatus.RESOLVED)
        assert resolved == []


# ---------------------------------------------------------------------------
# AC5: Serialization — save/load GameState with trope state
# ---------------------------------------------------------------------------


class TestTropeStatePersistence:
    """AC5: Trope state survives save/load cycle."""

    def test_save_load_round_trip(self, tmp_path: Path) -> None:
        """GameState with active tropes round-trips through save/load."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.4, note="Growing darkness")
        gs.activate_trope("reluctant_hero")

        save_path = tmp_path / "state.json"
        gs.save(save_path)
        loaded = GameState.load(save_path)

        assert len(loaded.active_tropes) == 2
        corruption = next(
            t for t in loaded.active_tropes
            if t.trope_definition_id == "corruption_arc"
        )
        assert corruption.status == TropeStatus.PROGRESSING
        assert corruption.progression == 0.4
        assert "Growing darkness" in corruption.notes
        assert corruption.activated_at is not None

    def test_save_load_with_resolved_trope(self, tmp_path: Path) -> None:
        """Resolved tropes persist through save/load."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.resolve_trope("corruption_arc", note="Corruption ended")

        save_path = tmp_path / "state.json"
        gs.save(save_path)
        loaded = GameState.load(save_path)

        trope = loaded.active_tropes[0]
        assert trope.status == TropeStatus.RESOLVED
        assert trope.progression == 1.0
        assert trope.resolved_at is not None
        assert "Corruption ended" in trope.notes

    def test_save_load_empty_tropes(self, tmp_path: Path) -> None:
        """GameState with no tropes round-trips cleanly."""
        gs = GameState()
        save_path = tmp_path / "state.json"
        gs.save(save_path)
        loaded = GameState.load(save_path)
        assert loaded.active_tropes == []

    def test_to_json_includes_trope_state(self) -> None:
        """to_json() includes active_tropes with full trope state data."""
        gs = GameState()
        gs.activate_trope("betrayal")
        gs.progress_trope("betrayal", 0.5, note="Spy revealed")

        data = json.loads(gs.to_json())
        assert "active_tropes" in data
        trope_data = data["active_tropes"][0]
        assert trope_data["trope_definition_id"] == "betrayal"
        assert trope_data["progression"] == 0.5
        assert "Spy revealed" in trope_data["notes"]

    def test_trope_ids_preserved_through_save_load(self, tmp_path: Path) -> None:
        """TropeState ids are preserved, not regenerated on load."""
        gs = GameState()
        result = gs.activate_trope("corruption_arc")
        original_id = result.id

        save_path = tmp_path / "state.json"
        gs.save(save_path)
        loaded = GameState.load(save_path)

        assert loaded.active_tropes[0].id == original_id


# ---------------------------------------------------------------------------
# AC6: Edge cases
# ---------------------------------------------------------------------------


class TestTropeStateEdgeCases:
    """AC6: Edge cases and boundary conditions."""

    def test_activate_already_active_raises(self) -> None:
        """Activating a trope that is already active raises an error."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        with pytest.raises(ValueError):
            gs.activate_trope("corruption_arc")

    def test_resolve_nonexistent_trope_raises(self) -> None:
        """Resolving a trope that was never activated raises an error."""
        gs = GameState()
        with pytest.raises(ValueError):
            gs.resolve_trope("never_activated")

    def test_resolve_already_resolved_raises(self) -> None:
        """Resolving a trope that is already resolved raises an error."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.resolve_trope("corruption_arc")
        with pytest.raises(ValueError):
            gs.resolve_trope("corruption_arc")

    def test_progress_resolved_trope_raises(self) -> None:
        """Progressing a resolved trope raises an error."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.resolve_trope("corruption_arc")
        with pytest.raises(ValueError):
            gs.progress_trope("corruption_arc", 0.5)

    def test_progression_boundary_precision(self) -> None:
        """Progression accepts float boundary values with precision."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.999)
        assert gs.active_tropes[0].progression == 0.999

    def test_multiple_notes_accumulate(self) -> None:
        """Notes accumulate across activate, progress, resolve calls."""
        gs = GameState()
        gs.activate_trope("corruption_arc", notes=["Activated"])
        gs.progress_trope("corruption_arc", 0.3, note="Escalating")
        gs.progress_trope("corruption_arc", 0.7, note="Peak")
        gs.resolve_trope("corruption_arc", note="Resolved")
        trope = gs.active_tropes[0]
        assert len(trope.notes) == 4
        assert trope.notes[0] == "Activated"
        assert trope.notes[-1] == "Resolved"

    def test_same_definition_reactivate_after_resolve(self) -> None:
        """A resolved trope definition can be activated as a new instance."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.resolve_trope("corruption_arc")

        # Should be able to activate a new instance
        gs.activate_trope("corruption_arc")
        active = gs.get_active_tropes()
        assert len(active) == 1
        assert active[0].trope_definition_id == "corruption_arc"
        assert active[0].status == TropeStatus.ACTIVE

    def test_get_active_tropes_returns_copy(self) -> None:
        """get_active_tropes returns a list; modifying it doesn't affect state."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        active = gs.get_active_tropes()
        active.clear()
        assert len(gs.get_active_tropes()) == 1

    def test_dormant_trope_not_in_active(self) -> None:
        """A DORMANT trope state is not returned by get_active_tropes."""
        ts = _make_trope_state("dormant_one", TropeStatus.DORMANT)
        gs = GameState(active_tropes=[ts])
        active = gs.get_active_tropes()
        assert len(active) == 0

    def test_progression_backward_allowed(self) -> None:
        """Progression can decrease (regression in story arc is valid)."""
        gs = GameState()
        gs.activate_trope("corruption_arc")
        gs.progress_trope("corruption_arc", 0.7)
        gs.progress_trope("corruption_arc", 0.3)
        assert gs.active_tropes[0].progression == 0.3
