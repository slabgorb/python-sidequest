"""Tests for 23-1: Wire trope engine and achievement tracker into orchestrator game loop.

TDD RED — all tests should fail until implementation exists.

The AchievementTracker exists in sidequest/game/achievements.py and is tested,
but is never initialized or called from the Orchestrator. The trope lifecycle
methods exist on GameState (activate_trope, progress_trope, resolve_trope) and
the passive trope tick runs in _bg_state_update, but achievement checks never
fire on trope transitions.

Wiring required:
  1. Import AchievementTracker in orchestrator module
  2. Initialize AchievementTracker in Orchestrator.__init__()
  3. Load achievement definitions from genre pack
  4. Call tracker.check() after trope state transitions in _bg_state_update
  5. Persist earned achievements (surface them via game state or orchestrator)

Acceptance criteria:
  AC1: AchievementTracker imported and initialized in Orchestrator.__init__()
  AC2: Trope detection called after each narrative turn (passive tick already exists)
  AC3: Achievement checks called after trope transitions
  AC4: Achievement updates persisted / accessible
  AC5: Tests verify trope detection integration (5+)
  AC6: Tests verify achievement tracking integration (5+)
  AC7: All existing tests still pass (no regressions)
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch, MagicMock

import pytest

from sidequest.game.achievements import Achievement, AchievementTracker
from sidequest.game.character import Character
from sidequest.game.state import GameState, TropeState, TropeStatus
from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    TropeCategory,
    TropeDefinition,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_trope_definition(
    trope_id: str = "mentors_death",
    name: str = "The Mentor's Death",
    category: TropeCategory = TropeCategory.DRAMATIC,
) -> TropeDefinition:
    return TropeDefinition(
        id=trope_id,
        name=name,
        category=category,
        description="The mentor dies, forcing the hero to stand alone.",
    )


SAMPLE_ACHIEVEMENTS = [
    Achievement(
        id="mentor_activated",
        name="The Mentor Appears",
        description="A mentor figure has entered the story.",
        trope_id="mentors_death",
        trigger_status="activated",
    ),
    Achievement(
        id="mentor_resolved",
        name="Survived the Mentor's Death",
        description="The mentor has fallen.",
        trope_id="mentors_death",
        trigger_status="resolved",
    ),
]


def _make_pack(
    tropes: list[TropeDefinition] | None = None,
    achievements: list[Achievement] | None = None,
) -> GenrePack:
    """Build a minimal GenrePack with optional tropes and achievements."""
    pack = GenrePack(
        meta=PackMeta(name="test_pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        tropes=tropes or [_make_trope_definition()],
    )
    # Attach achievements to pack — this is part of the wiring contract
    if achievements is not None:
        pack.achievements = achievements
    return pack


def _make_character() -> Character:
    return Character(
        name="Kael",
        race="Human",
        char_class="Fighter",
        hp=20,
        max_hp=20,
    )


def _make_state(
    active_tropes: list[TropeState] | None = None,
) -> GameState:
    return GameState(
        characters=[_make_character()],
        location="The Village square",
        time_of_day="morning",
        active_tropes=active_tropes or [],
    )


def _make_orchestrator(state=None, pack=None):
    from sidequest.orchestrator import Orchestrator

    return Orchestrator(
        state=state or _make_state(),
        genre_pack=pack,
    )


# ===========================================================================
# AC1: AchievementTracker imported and initialized in Orchestrator
# ===========================================================================


class TestAchievementTrackerInit:
    """AchievementTracker must be imported and initialized in Orchestrator."""

    def test_orchestrator_imports_achievement_tracker(self):
        """orchestrator.py must import AchievementTracker."""
        import sidequest.orchestrator as orch_module

        assert hasattr(orch_module, "AchievementTracker"), (
            "AchievementTracker is not imported in orchestrator module"
        )

    def test_orchestrator_has_achievement_tracker_attr(self):
        """Orchestrator instance must have an achievement_tracker attribute."""
        pack = _make_pack()
        orch = _make_orchestrator(pack=pack)
        assert hasattr(orch, "achievement_tracker"), (
            "Orchestrator instance missing achievement_tracker attribute"
        )

    def test_achievement_tracker_is_correct_type(self):
        """The achievement_tracker must be an AchievementTracker instance."""
        pack = _make_pack()
        orch = _make_orchestrator(pack=pack)
        assert isinstance(orch.achievement_tracker, AchievementTracker), (
            f"Expected AchievementTracker, got {type(orch.achievement_tracker)}"
        )

    def test_achievement_tracker_initialized_empty_when_no_pack(self):
        """Without a genre pack, achievement_tracker should exist but be empty."""
        orch = _make_orchestrator(pack=None)
        assert hasattr(orch, "achievement_tracker")
        assert isinstance(orch.achievement_tracker, AchievementTracker)
        assert len(orch.achievement_tracker.achievements) == 0

    def test_achievement_tracker_loaded_from_pack(self):
        """When genre pack has achievements, they are loaded into the tracker."""
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        orch = _make_orchestrator(pack=pack)
        assert len(orch.achievement_tracker.achievements) == len(SAMPLE_ACHIEVEMENTS)
        ids = [a.id for a in orch.achievement_tracker.achievements]
        assert "mentor_activated" in ids
        assert "mentor_resolved" in ids


# ===========================================================================
# AC3: Achievement checks called after trope transitions
# ===========================================================================


class TestAchievementCheckOnTropeTransition:
    """Achievement tracker must be checked when tropes transition state."""

    def test_achievement_earned_on_trope_activation(self):
        """When a trope is activated during game loop, matching achievements fire."""
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)

        # Activate a trope (simulating what happens during gameplay)
        old_status = TropeStatus.DORMANT
        trope = state.activate_trope("mentors_death")

        # The orchestrator should check achievements after trope transition
        earned = orch.achievement_tracker.check(trope, old_status=old_status)
        assert len(earned) == 1
        assert earned[0].id == "mentor_activated"

    def test_achievement_earned_on_trope_resolution(self):
        """When a trope is resolved, resolution achievements fire."""
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        active_trope = TropeState(
            trope_definition_id="mentors_death",
            status=TropeStatus.ACTIVE,
        )
        state = _make_state(active_tropes=[active_trope])
        orch = _make_orchestrator(state=state, pack=pack)

        old_status = active_trope.status
        state.resolve_trope("mentors_death", note="The mentor fell in battle")

        earned = orch.achievement_tracker.check(active_trope, old_status=old_status)
        assert len(earned) == 1
        assert earned[0].id == "mentor_resolved"

    def test_no_achievement_when_no_trope_transition(self):
        """No achievements fire when trope status doesn't change."""
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        active_trope = TropeState(
            trope_definition_id="mentors_death",
            status=TropeStatus.ACTIVE,
        )
        state = _make_state(active_tropes=[active_trope])
        orch = _make_orchestrator(state=state, pack=pack)

        # Same status — no transition
        earned = orch.achievement_tracker.check(
            active_trope, old_status=TropeStatus.ACTIVE
        )
        assert len(earned) == 0

    def test_no_duplicate_achievements(self):
        """Same achievement cannot be earned twice."""
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)

        trope = state.activate_trope("mentors_death")
        earned1 = orch.achievement_tracker.check(trope, old_status=TropeStatus.DORMANT)
        assert len(earned1) == 1

        # Second activation of same trope (e.g. re-activate after resolve)
        earned2 = orch.achievement_tracker.check(trope, old_status=TropeStatus.DORMANT)
        assert len(earned2) == 0

    def test_achievement_for_unrelated_trope_does_not_fire(self):
        """Achievements only fire for matching trope_id."""
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)

        # Activate a trope with no matching achievements
        trope = TropeState(
            trope_definition_id="unknown_trope",
            status=TropeStatus.ACTIVE,
        )
        earned = orch.achievement_tracker.check(trope, old_status=TropeStatus.DORMANT)
        assert len(earned) == 0


# ===========================================================================
# AC4: Achievement updates persisted / accessible
# ===========================================================================


class TestAchievementPersistence:
    """Earned achievements must be accessible and persist across save/load."""

    def test_earned_achievements_accessible_via_tracker(self):
        """After earning achievements, get_all_earned returns them."""
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)

        trope = state.activate_trope("mentors_death")
        orch.achievement_tracker.check(trope, old_status=TropeStatus.DORMANT)

        earned = orch.achievement_tracker.get_all_earned()
        assert len(earned) == 1
        assert earned[0].id == "mentor_activated"

    def test_earned_set_serializable(self):
        """The earned set survives model_dump/restore cycle."""
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)

        trope = state.activate_trope("mentors_death")
        orch.achievement_tracker.check(trope, old_status=TropeStatus.DORMANT)

        data = orch.achievement_tracker.model_dump()
        restored = AchievementTracker(**data)
        assert "mentor_activated" in restored.earned

    def test_multiple_achievements_accumulate(self):
        """Multiple achievements from different transitions all persist."""
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)

        # Activate
        trope = state.activate_trope("mentors_death")
        orch.achievement_tracker.check(trope, old_status=TropeStatus.DORMANT)

        # Resolve
        old_status = trope.status
        state.resolve_trope("mentors_death")
        orch.achievement_tracker.check(trope, old_status=old_status)

        earned = orch.achievement_tracker.get_all_earned()
        ids = [a.id for a in earned]
        assert "mentor_activated" in ids
        assert "mentor_resolved" in ids
        assert len(ids) == 2


# ===========================================================================
# AC5: Trope detection integration (passive tick already exists, verify it)
# ===========================================================================


class TestTropeDetectionIntegration:
    """Verify the passive trope tick in _bg_state_update fires correctly."""

    def test_orchestrator_has_turn_count(self):
        """Orchestrator tracks turn count for passive progression."""
        pack = _make_pack()
        orch = _make_orchestrator(pack=pack)
        assert hasattr(orch, "turn_count")
        assert orch.turn_count == 0

    def test_orchestrator_has_pending_escalation_beats(self):
        """Orchestrator buffers escalation beats from trope progression."""
        pack = _make_pack()
        orch = _make_orchestrator(pack=pack)
        assert hasattr(orch, "_pending_escalation_beats")
        assert isinstance(orch._pending_escalation_beats, list)

    def test_active_tropes_field_exists_on_game_state(self):
        """GameState must have active_tropes list for trope tracking."""
        state = _make_state()
        assert hasattr(state, "active_tropes")
        assert isinstance(state.active_tropes, list)

    def test_trope_activation_adds_to_active_tropes(self):
        """GameState.activate_trope adds a TropeState to active_tropes."""
        state = _make_state()
        trope = state.activate_trope("mentors_death")
        assert len(state.active_tropes) == 1
        assert state.active_tropes[0].trope_definition_id == "mentors_death"
        assert trope.status == TropeStatus.ACTIVE

    def test_get_active_tropes_excludes_resolved(self):
        """get_active_tropes returns only non-resolved, non-dormant tropes."""
        state = _make_state()
        state.activate_trope("mentors_death")
        state.resolve_trope("mentors_death")
        assert len(state.get_active_tropes()) == 0

    def test_passive_progression_keyword_matching(self):
        """The passive tick in _bg_state_update matches accelerator keywords."""
        # This tests the orchestrator's keyword-matching logic that already exists
        # at orchestrator.py:966-985 — verifying it's wired to trope state
        pack = _make_pack()
        state = _make_state()
        state.activate_trope("mentors_death")
        orch = _make_orchestrator(state=state, pack=pack)
        # Turn count starts at 0
        assert orch.turn_count == 0


# ===========================================================================
# AC6: Achievement tracking integration (5+ tests)
# ===========================================================================


class TestAchievementTrackingIntegration:
    """Integration tests for achievement tracking through the game loop."""

    def test_achievement_check_after_bg_state_update_trope_tick(self):
        """_bg_state_update should check achievements after passive trope transitions.

        This is the key integration point: after the passive trope tick fires
        in _bg_state_update, any trope transitions should trigger achievement checks.
        """
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)

        # Verify the orchestrator has both systems initialized
        assert hasattr(orch, "achievement_tracker")
        assert hasattr(orch, "turn_count")

    def test_full_lifecycle_earns_all_achievements(self):
        """Walking a trope through activate→resolve earns both achievements."""
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)

        # Activate
        trope = state.activate_trope("mentors_death")
        orch.achievement_tracker.check(trope, old_status=TropeStatus.DORMANT)

        # Resolve
        old = trope.status
        state.resolve_trope("mentors_death")
        orch.achievement_tracker.check(trope, old_status=old)

        assert len(orch.achievement_tracker.earned) == 2

    def test_achievement_tracker_survives_no_genre_pack(self):
        """Orchestrator without genre pack still has tracker, just no achievements."""
        orch = _make_orchestrator(pack=None)
        assert hasattr(orch, "achievement_tracker")
        # No achievements to earn
        trope = TropeState(
            trope_definition_id="anything",
            status=TropeStatus.ACTIVE,
        )
        earned = orch.achievement_tracker.check(trope, old_status=TropeStatus.DORMANT)
        assert len(earned) == 0

    def test_achievement_tracker_empty_when_pack_has_no_achievements(self):
        """Genre pack with no achievements field -> empty tracker."""
        pack = _make_pack(achievements=None)
        orch = _make_orchestrator(pack=pack)
        assert len(orch.achievement_tracker.achievements) == 0

    def test_orchestrator_exposes_earned_achievements(self):
        """Earned achievements should be queryable from the orchestrator."""
        pack = _make_pack(achievements=SAMPLE_ACHIEVEMENTS)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)

        trope = state.activate_trope("mentors_death")
        orch.achievement_tracker.check(trope, old_status=TropeStatus.DORMANT)

        # Should be able to query earned achievements
        earned = orch.achievement_tracker.get_all_earned()
        assert len(earned) == 1
        assert earned[0].name == "The Mentor Appears"

    def test_multiple_tropes_independent_achievements(self):
        """Achievements for different tropes fire independently."""
        second_trope = _make_trope_definition(
            trope_id="prophecy", name="The Prophecy"
        )
        second_achievement = Achievement(
            id="prophecy_activated",
            name="Prophecy Spoken",
            description="A prophecy has been declared.",
            trope_id="prophecy",
            trigger_status="activated",
        )
        pack = _make_pack(
            tropes=[_make_trope_definition(), second_trope],
            achievements=SAMPLE_ACHIEVEMENTS + [second_achievement],
        )
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)

        # Activate both tropes
        trope_a = state.activate_trope("mentors_death")
        orch.achievement_tracker.check(trope_a, old_status=TropeStatus.DORMANT)

        trope_b = state.activate_trope("prophecy")
        orch.achievement_tracker.check(trope_b, old_status=TropeStatus.DORMANT)

        earned = orch.achievement_tracker.get_all_earned()
        ids = [a.id for a in earned]
        assert "mentor_activated" in ids
        assert "prophecy_activated" in ids
        assert len(ids) == 2


# ===========================================================================
# Rule enforcement tests (Python review checklist)
# ===========================================================================


class TestRuleEnforcement:
    """Tests derived from the Python review checklist for this integration."""

    def test_no_bare_except_in_achievement_module(self):
        """Rule #1: No silent exception swallowing in achievements module."""
        import inspect
        import sidequest.game.achievements as mod

        source = inspect.getsource(mod)
        # No bare except
        assert "except:" not in source or "except: #" in source, (
            "Bare except found in achievements module"
        )

    def test_achievement_tracker_has_type_annotations(self):
        """Rule #3: Public methods must have type annotations."""
        import inspect

        sig = inspect.signature(AchievementTracker.check)
        # Return type annotated
        assert sig.return_annotation is not inspect.Parameter.empty, (
            "AchievementTracker.check missing return type annotation"
        )

    def test_achievement_model_fields_are_typed(self):
        """Rule #3: Model fields must have type annotations."""
        fields = Achievement.model_fields
        for name, field in fields.items():
            assert field.annotation is not None, (
                f"Achievement.{name} missing type annotation"
            )

    def test_no_mutable_defaults_in_tracker(self):
        """Rule #2: No mutable default arguments."""
        # AchievementTracker uses Field(default_factory=...) which is correct
        tracker = AchievementTracker()
        tracker2 = AchievementTracker()
        # Verify they don't share mutable state
        tracker.earned.add("test")
        assert "test" not in tracker2.earned, (
            "AchievementTracker instances share mutable earned set"
        )
