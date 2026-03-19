"""Tests for trope-based achievements — unlock on trope stage progression or subversion.

Story 14-7: Trope-based achievements
RED phase — these tests define the AchievementTracker and Achievement model
that fire when tropes hit lifecycle milestones.

Architecture:
  - Achievement (Pydantic model): id, name, description, trope_id, trigger_status, emoji
  - AchievementTracker: watches TropeState transitions, fires achievements
  - Trigger types:
    - "activated": fires when trope enters ACTIVE
    - "progressing": fires when trope enters PROGRESSING (or crosses threshold)
    - "resolved": fires when trope enters RESOLVED
    - "subverted": fires when trope is resolved with a subversion note
  - AchievementTracker.check(trope_state, old_status) -> list[Achievement] earned
  - Earned achievements are tracked to prevent duplicates
  - Achievements are Pydantic-serializable for persistence

Acceptance criteria (from story title + memory):
  AC1: Achievements fire on trope activation
  AC2: Achievements fire on trope progression milestones
  AC3: Achievements fire on trope resolution
  AC4: Achievements fire on trope subversion
  AC5: Achievements are tracked (no duplicates)
  AC6: Achievements are serializable
"""

from __future__ import annotations

import pytest

from sidequest.game.achievements import Achievement, AchievementTracker
from sidequest.game.state import TropeState, TropeStatus


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SAMPLE_ACHIEVEMENTS = [
    Achievement(
        id="mentor_activated",
        name="The Mentor Appears",
        description="A mentor figure has entered the story.",
        trope_id="mentors_death",
        trigger_status="activated",
        emoji="🧙",
    ),
    Achievement(
        id="mentor_progressing",
        name="Walking the Path",
        description="The mentor's guidance is shaping the journey.",
        trope_id="mentors_death",
        trigger_status="progressing",
        emoji="🚶",
    ),
    Achievement(
        id="mentor_resolved",
        name="Survived the Mentor's Death",
        description="The mentor has fallen — the hero must stand alone.",
        trope_id="mentors_death",
        trigger_status="resolved",
        emoji="💀",
    ),
    Achievement(
        id="prophecy_resolved",
        name="Destiny Fulfilled",
        description="The prophecy has come to pass.",
        trope_id="prophecy",
        trigger_status="resolved",
        emoji="✨",
    ),
    Achievement(
        id="prophecy_subverted",
        name="Defied the Prophecy",
        description="The heroes chose their own path.",
        trope_id="prophecy",
        trigger_status="subverted",
        emoji="🔥",
    ),
]


def _make_trope(
    trope_id: str = "mentors_death",
    status: TropeStatus = TropeStatus.DORMANT,
    progression: float = 0.0,
    notes: list[str] | None = None,
) -> TropeState:
    return TropeState(
        trope_definition_id=trope_id,
        status=status,
        progression=progression,
        notes=notes or [],
    )


def make_tracker(achievements: list[Achievement] | None = None) -> AchievementTracker:
    return AchievementTracker(achievements=achievements or list(SAMPLE_ACHIEVEMENTS))


# ---------------------------------------------------------------------------
# Achievement model basics
# ---------------------------------------------------------------------------


class TestAchievementModel:
    """Achievement is a Pydantic model."""

    def test_is_pydantic_model(self):
        from pydantic import BaseModel

        a = SAMPLE_ACHIEVEMENTS[0]
        assert isinstance(a, BaseModel)

    def test_has_required_fields(self):
        a = SAMPLE_ACHIEVEMENTS[0]
        assert a.id == "mentor_activated"
        assert a.name == "The Mentor Appears"
        assert a.trope_id == "mentors_death"
        assert a.trigger_status == "activated"
        assert a.emoji == "🧙"

    def test_serialization_roundtrip(self):
        a = SAMPLE_ACHIEVEMENTS[0]
        data = a.model_dump()
        restored = Achievement(**data)
        assert restored.id == a.id
        assert restored.name == a.name


# ---------------------------------------------------------------------------
# AchievementTracker basics
# ---------------------------------------------------------------------------


class TestTrackerBasics:
    """AchievementTracker stores achievement definitions and earned state."""

    def test_tracker_stores_achievements(self):
        tracker = make_tracker()
        assert len(tracker.achievements) == 5

    def test_no_earned_initially(self):
        tracker = make_tracker()
        assert tracker.earned == set() or len(tracker.earned) == 0

    def test_tracker_serialization(self):
        tracker = make_tracker()
        data = tracker.model_dump()
        restored = AchievementTracker(**data)
        assert len(restored.achievements) == 5


# ---------------------------------------------------------------------------
# AC1: Achievements fire on trope activation
# ---------------------------------------------------------------------------


class TestActivationTrigger:
    """Achievements with trigger_status='activated' fire on DORMANT→ACTIVE."""

    def test_activation_fires_achievement(self):
        tracker = make_tracker()
        trope = _make_trope(status=TropeStatus.ACTIVE)
        earned = tracker.check(trope, old_status=TropeStatus.DORMANT)
        ids = [a.id for a in earned]
        assert "mentor_activated" in ids

    def test_activation_does_not_fire_resolved_achievement(self):
        tracker = make_tracker()
        trope = _make_trope(status=TropeStatus.ACTIVE)
        earned = tracker.check(trope, old_status=TropeStatus.DORMANT)
        ids = [a.id for a in earned]
        assert "mentor_resolved" not in ids

    def test_no_activation_achievement_for_wrong_trope(self):
        tracker = make_tracker()
        trope = _make_trope(trope_id="unknown_trope", status=TropeStatus.ACTIVE)
        earned = tracker.check(trope, old_status=TropeStatus.DORMANT)
        assert len(earned) == 0


# ---------------------------------------------------------------------------
# AC2: Achievements fire on progression
# ---------------------------------------------------------------------------


class TestProgressionTrigger:
    """Achievements with trigger_status='progressing' fire on ACTIVE→PROGRESSING."""

    def test_progression_fires_achievement(self):
        tracker = make_tracker()
        trope = _make_trope(status=TropeStatus.PROGRESSING, progression=0.5)
        earned = tracker.check(trope, old_status=TropeStatus.ACTIVE)
        ids = [a.id for a in earned]
        assert "mentor_progressing" in ids

    def test_progression_does_not_fire_activation(self):
        tracker = make_tracker()
        trope = _make_trope(status=TropeStatus.PROGRESSING, progression=0.5)
        earned = tracker.check(trope, old_status=TropeStatus.ACTIVE)
        ids = [a.id for a in earned]
        assert "mentor_activated" not in ids


# ---------------------------------------------------------------------------
# AC3: Achievements fire on resolution
# ---------------------------------------------------------------------------


class TestResolutionTrigger:
    """Achievements with trigger_status='resolved' fire on →RESOLVED."""

    def test_resolution_fires_achievement(self):
        tracker = make_tracker()
        trope = _make_trope(status=TropeStatus.RESOLVED, progression=1.0)
        earned = tracker.check(trope, old_status=TropeStatus.PROGRESSING)
        ids = [a.id for a in earned]
        assert "mentor_resolved" in ids

    def test_resolution_from_active_also_fires(self):
        """Resolution directly from ACTIVE (skipping PROGRESSING) still fires."""
        tracker = make_tracker()
        trope = _make_trope(status=TropeStatus.RESOLVED, progression=1.0)
        earned = tracker.check(trope, old_status=TropeStatus.ACTIVE)
        ids = [a.id for a in earned]
        assert "mentor_resolved" in ids

    def test_different_trope_resolution(self):
        tracker = make_tracker()
        trope = _make_trope(trope_id="prophecy", status=TropeStatus.RESOLVED, progression=1.0)
        earned = tracker.check(trope, old_status=TropeStatus.PROGRESSING)
        ids = [a.id for a in earned]
        assert "prophecy_resolved" in ids
        assert "mentor_resolved" not in ids


# ---------------------------------------------------------------------------
# AC4: Achievements fire on subversion
# ---------------------------------------------------------------------------


class TestSubversionTrigger:
    """Achievements with trigger_status='subverted' fire when trope is subverted."""

    def test_subversion_fires_when_note_indicates_subversion(self):
        """A resolved trope with a 'subverted' note triggers subversion achievements."""
        tracker = make_tracker()
        trope = _make_trope(
            trope_id="prophecy",
            status=TropeStatus.RESOLVED,
            progression=1.0,
            notes=["subverted: the heroes defied fate"],
        )
        earned = tracker.check(trope, old_status=TropeStatus.PROGRESSING)
        ids = [a.id for a in earned]
        assert "prophecy_subverted" in ids

    def test_subversion_does_not_fire_without_subversion_note(self):
        """Normal resolution without subversion note does not fire subversion achievement."""
        tracker = make_tracker()
        trope = _make_trope(
            trope_id="prophecy",
            status=TropeStatus.RESOLVED,
            progression=1.0,
            notes=["the prophecy was fulfilled"],
        )
        earned = tracker.check(trope, old_status=TropeStatus.PROGRESSING)
        ids = [a.id for a in earned]
        assert "prophecy_subverted" not in ids

    def test_subversion_and_resolved_can_both_fire(self):
        """A subverted trope can earn both 'resolved' and 'subverted' achievements."""
        tracker = make_tracker()
        trope = _make_trope(
            trope_id="prophecy",
            status=TropeStatus.RESOLVED,
            progression=1.0,
            notes=["subverted: they chose their own path"],
        )
        earned = tracker.check(trope, old_status=TropeStatus.PROGRESSING)
        ids = [a.id for a in earned]
        assert "prophecy_resolved" in ids
        assert "prophecy_subverted" in ids


# ---------------------------------------------------------------------------
# AC5: Earned tracking — no duplicates
# ---------------------------------------------------------------------------


class TestEarnedTracking:
    """Earned achievements are tracked to prevent duplicates."""

    def test_same_achievement_not_earned_twice(self):
        tracker = make_tracker()
        trope = _make_trope(status=TropeStatus.ACTIVE)
        earned1 = tracker.check(trope, old_status=TropeStatus.DORMANT)
        assert len(earned1) == 1

        # Check again with same transition
        earned2 = tracker.check(trope, old_status=TropeStatus.DORMANT)
        assert len(earned2) == 0

    def test_earned_set_grows(self):
        tracker = make_tracker()
        # Activate
        trope = _make_trope(status=TropeStatus.ACTIVE)
        tracker.check(trope, old_status=TropeStatus.DORMANT)
        assert "mentor_activated" in tracker.earned

        # Progress
        trope.status = TropeStatus.PROGRESSING
        trope.progression = 0.5
        tracker.check(trope, old_status=TropeStatus.ACTIVE)
        assert "mentor_progressing" in tracker.earned

    def test_different_tropes_earned_independently(self):
        tracker = make_tracker()
        trope_a = _make_trope(trope_id="mentors_death", status=TropeStatus.RESOLVED, progression=1.0)
        trope_b = _make_trope(trope_id="prophecy", status=TropeStatus.RESOLVED, progression=1.0)

        earned_a = tracker.check(trope_a, old_status=TropeStatus.PROGRESSING)
        earned_b = tracker.check(trope_b, old_status=TropeStatus.PROGRESSING)

        assert len(earned_a) == 1  # mentor_resolved
        assert len(earned_b) == 1  # prophecy_resolved

    def test_get_all_earned_returns_achievement_objects(self):
        """get_all_earned returns the full Achievement objects for earned IDs."""
        tracker = make_tracker()
        trope = _make_trope(status=TropeStatus.ACTIVE)
        tracker.check(trope, old_status=TropeStatus.DORMANT)

        all_earned = tracker.get_all_earned()
        assert len(all_earned) == 1
        assert all_earned[0].id == "mentor_activated"
        assert all_earned[0].name == "The Mentor Appears"


# ---------------------------------------------------------------------------
# AC6: Serialization
# ---------------------------------------------------------------------------


class TestSerialization:
    """Achievement tracker state is serializable for persistence."""

    def test_tracker_with_earned_serializes(self):
        tracker = make_tracker()
        trope = _make_trope(status=TropeStatus.ACTIVE)
        tracker.check(trope, old_status=TropeStatus.DORMANT)

        data = tracker.model_dump()
        assert "mentor_activated" in data["earned"]

    def test_tracker_roundtrip_preserves_earned(self):
        tracker = make_tracker()
        trope = _make_trope(status=TropeStatus.ACTIVE)
        tracker.check(trope, old_status=TropeStatus.DORMANT)

        data = tracker.model_dump()
        restored = AchievementTracker(**data)
        assert "mentor_activated" in restored.earned
        # Should not re-earn on same check
        earned = restored.check(trope, old_status=TropeStatus.DORMANT)
        assert len(earned) == 0

    def test_empty_tracker_roundtrip(self):
        tracker = make_tracker()
        data = tracker.model_dump()
        restored = AchievementTracker(**data)
        assert len(restored.achievements) == 5
        assert len(restored.earned) == 0


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases for achievement checking."""

    def test_no_status_change_earns_nothing(self):
        """If old_status equals current status, no achievement fires."""
        tracker = make_tracker()
        trope = _make_trope(status=TropeStatus.ACTIVE)
        earned = tracker.check(trope, old_status=TropeStatus.ACTIVE)
        assert len(earned) == 0

    def test_empty_achievements_list(self):
        """Tracker with no achievement definitions earns nothing."""
        tracker = AchievementTracker(achievements=[])
        trope = _make_trope(status=TropeStatus.RESOLVED, progression=1.0)
        earned = tracker.check(trope, old_status=TropeStatus.PROGRESSING)
        assert len(earned) == 0

    def test_trope_with_no_matching_achievements(self):
        """A trope transition with no matching achievement defs earns nothing."""
        tracker = make_tracker()
        trope = _make_trope(trope_id="completely_unknown", status=TropeStatus.RESOLVED)
        earned = tracker.check(trope, old_status=TropeStatus.ACTIVE)
        assert len(earned) == 0

    def test_full_lifecycle_earns_all_stages(self):
        """Walking a trope through its full lifecycle earns all stage achievements."""
        tracker = make_tracker()
        trope = _make_trope(trope_id="mentors_death")

        # DORMANT → ACTIVE
        trope.status = TropeStatus.ACTIVE
        e1 = tracker.check(trope, old_status=TropeStatus.DORMANT)
        assert len(e1) == 1

        # ACTIVE → PROGRESSING
        trope.status = TropeStatus.PROGRESSING
        trope.progression = 0.5
        e2 = tracker.check(trope, old_status=TropeStatus.ACTIVE)
        assert len(e2) == 1

        # PROGRESSING → RESOLVED
        trope.status = TropeStatus.RESOLVED
        trope.progression = 1.0
        e3 = tracker.check(trope, old_status=TropeStatus.PROGRESSING)
        assert len(e3) == 1

        assert len(tracker.earned) == 3
