"""Tests for CombatPatch drama_weight field and combat agent wiring (Story 29-2).

Verifies that CombatPatch carries drama_weight, that validate_combat_patch
accepts it, and that apply_combat_patch propagates it through GameState.

PRD: docs/prd-combat-pacing.md FR-2
"""

from __future__ import annotations

import pytest

from sidequest.agents.combat import CombatPatch, validate_combat_patch
from sidequest.game.character import Character
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_party() -> list[Character]:
    """Create a test party for combat scenarios."""
    return [
        Character(name="Aldric", char_class="Fighter", hp=10, max_hp=10),
        Character(name="Brynn", char_class="Wizard", hp=6, max_hp=6),
    ]


# ===================================================================
# AC-1: drama_weight field on CombatPatch
# ===================================================================


class TestCombatPatchDramaWeightField:
    """CombatPatch must carry a drama_weight field."""

    def test_drama_weight_field_exists(self) -> None:
        """CombatPatch has a drama_weight field."""
        patch = CombatPatch(drama_weight=0.75)
        assert patch.drama_weight == pytest.approx(0.75)

    def test_drama_weight_defaults_to_none(self) -> None:
        """drama_weight is optional and defaults to None."""
        patch = CombatPatch()
        assert patch.drama_weight is None

    def test_drama_weight_accepts_zero(self) -> None:
        """drama_weight=0.0 is valid (low tension, not absent)."""
        patch = CombatPatch(drama_weight=0.0)
        assert patch.drama_weight == pytest.approx(0.0)

    def test_drama_weight_accepts_one(self) -> None:
        """drama_weight=1.0 is valid (maximum tension)."""
        patch = CombatPatch(drama_weight=1.0)
        assert patch.drama_weight == pytest.approx(1.0)

    def test_drama_weight_with_other_fields(self) -> None:
        """drama_weight coexists with existing CombatPatch fields."""
        patch = CombatPatch(
            in_combat=True,
            round_number=3,
            hp_changes={"Aldric": -5},
            drama_weight=0.85,
        )
        assert patch.in_combat is True
        assert patch.round_number == 3
        assert patch.hp_changes == {"Aldric": -5}
        assert patch.drama_weight == pytest.approx(0.85)

    def test_drama_weight_excluded_when_none_in_dump(self) -> None:
        """When drama_weight is None, model_dump(exclude_none=True) omits it."""
        patch = CombatPatch(in_combat=True)
        dumped = patch.model_dump(exclude_none=True)
        assert "drama_weight" not in dumped

    def test_drama_weight_included_when_set_in_dump(self) -> None:
        """When drama_weight is set, model_dump(exclude_none=True) includes it."""
        patch = CombatPatch(drama_weight=0.6)
        dumped = patch.model_dump(exclude_none=True)
        assert "drama_weight" in dumped
        assert dumped["drama_weight"] == pytest.approx(0.6)


# ===================================================================
# AC-1 continued: validate_combat_patch accepts drama_weight
# ===================================================================


class TestValidateCombatPatchDramaWeight:
    """validate_combat_patch should accept drama_weight in raw input."""

    def test_dict_with_drama_weight(self) -> None:
        """A dict containing drama_weight validates successfully."""
        patch = validate_combat_patch({"drama_weight": 0.5, "round_number": 2})
        assert patch.drama_weight == pytest.approx(0.5)
        assert patch.round_number == 2

    def test_json_string_with_drama_weight(self) -> None:
        """A JSON string containing drama_weight validates successfully."""
        raw = '{"drama_weight": 0.42, "in_combat": true}'
        patch = validate_combat_patch(raw)
        assert patch.drama_weight == pytest.approx(0.42)
        assert patch.in_combat is True

    def test_dict_without_drama_weight(self) -> None:
        """A dict without drama_weight still validates (field is optional)."""
        patch = validate_combat_patch({"round_number": 1})
        assert patch.drama_weight is None


# ===================================================================
# AC-4: drama_weight flows through apply_combat_patch
# ===================================================================


class TestDramaWeightFlowsThrough:
    """drama_weight should be accessible after applying a CombatPatch."""

    def test_apply_combat_patch_preserves_drama_weight(self) -> None:
        """GameState should store/expose drama_weight after patch application."""
        state = GameState(
            genre="low_fantasy",
            characters=_make_party(),
        )
        patch = CombatPatch(
            in_combat=True,
            drama_weight=0.72,
        )
        state.apply_combat_patch(patch)
        # drama_weight should be accessible on the combat state
        assert state.combat.drama_weight == pytest.approx(0.72)

    def test_drama_weight_none_does_not_overwrite(self) -> None:
        """A patch with drama_weight=None should not clear an existing value."""
        state = GameState(
            genre="low_fantasy",
            characters=_make_party(),
        )
        # First patch sets drama_weight
        state.apply_combat_patch(CombatPatch(in_combat=True, drama_weight=0.8))
        # Second patch doesn't mention drama_weight (None → excluded)
        state.apply_combat_patch(CombatPatch(round_number=2))
        # drama_weight should still be 0.8
        assert state.combat.drama_weight == pytest.approx(0.8)

    def test_drama_weight_updates_on_new_patch(self) -> None:
        """A new patch with drama_weight replaces the old value."""
        state = GameState(
            genre="low_fantasy",
            characters=_make_party(),
        )
        state.apply_combat_patch(CombatPatch(in_combat=True, drama_weight=0.3))
        state.apply_combat_patch(CombatPatch(drama_weight=0.9))
        assert state.combat.drama_weight == pytest.approx(0.9)


# ===================================================================
# Edge Cases
# ===================================================================


class TestDramaWeightEdgeCases:
    """Edge cases for drama_weight on CombatPatch."""

    def test_drama_weight_zero_point_zero_is_not_none(self) -> None:
        """drama_weight=0.0 is distinct from None in model_dump."""
        patch = CombatPatch(drama_weight=0.0)
        dumped = patch.model_dump(exclude_none=True)
        # 0.0 is falsy but not None — it should be included
        assert "drama_weight" in dumped
        assert dumped["drama_weight"] == pytest.approx(0.0)

    def test_combat_patch_forbids_extra_fields(self) -> None:
        """CombatPatch with extra="forbid" still rejects unknown fields."""
        with pytest.raises(Exception):
            CombatPatch(drama_weight=0.5, unknown_field="bad")

    def test_drama_weight_type_is_float(self) -> None:
        """drama_weight field is typed as float."""
        patch = CombatPatch(drama_weight=0.5)
        assert isinstance(patch.drama_weight, float)
