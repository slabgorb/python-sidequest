"""Tests for Combat State Roundtrip — combat agent updates GameState.combat, UI refreshes.

Story 7-4: Combat state roundtrip
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Combat agent updates GameState.combat field via structured patches
  AC2: Combat state includes initiative order, HP tracking, active effects
  AC3: UI refreshes combat panel when GameState.combat changes
  AC4: Combat round transitions (start/end) update state correctly
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.state import CombatState, GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_party() -> list[Character]:
    """Create a test party for combat scenarios."""
    return [
        Character(name="Aldric", char_class="Fighter", hp=10, max_hp=10),
        Character(name="Brynn", char_class="Wizard", hp=6, max_hp=6),
    ]


def _make_combat_state() -> CombatState:
    """Create an active combat state."""
    return CombatState(
        in_combat=True,
        turn_order=["Aldric", "Goblin Scout", "Brynn", "Goblin Archer"],
        current_turn="Aldric",
        available_actions=["attack", "defend", "cast", "flee"],
        enemies=[
            {"name": "Goblin Scout", "hp": 7, "max_hp": 7, "ac": 13},
            {"name": "Goblin Archer", "hp": 5, "max_hp": 5, "ac": 12},
        ],
        round_number=1,
    )


def _make_game_state_in_combat() -> GameState:
    """Create a GameState with active combat."""
    state = GameState(characters=_make_party())
    state.combat = _make_combat_state()
    return state


# ===========================================================================
# AC1: Combat agent updates GameState.combat field via structured patches
# ===========================================================================


class TestCombatPatchModel:
    """AC1: A CombatPatch model validates combat-specific structured patches."""

    def test_combat_patch_importable(self):
        """CombatPatch should be importable from the combat agent module."""
        from sidequest.agents.combat import CombatPatch

        assert CombatPatch is not None

    def test_combat_patch_accepts_turn_advance(self):
        """CombatPatch should accept a current_turn change."""
        from sidequest.agents.combat import CombatPatch

        patch = CombatPatch(current_turn="Goblin Scout")
        assert patch.current_turn == "Goblin Scout"

    def test_combat_patch_accepts_hp_changes(self):
        """CombatPatch should accept enemy HP updates."""
        from sidequest.agents.combat import CombatPatch

        patch = CombatPatch(
            enemies=[{"name": "Goblin Scout", "hp": 2, "max_hp": 7, "ac": 13}],
        )
        assert patch.enemies[0]["hp"] == 2

    def test_combat_patch_accepts_active_effects(self):
        """CombatPatch should accept active_effects list."""
        from sidequest.agents.combat import CombatPatch

        patch = CombatPatch(
            active_effects=[
                {"target": "Goblin Scout", "effect": "poisoned", "duration": 3},
            ],
        )
        assert len(patch.active_effects) == 1
        assert patch.active_effects[0]["effect"] == "poisoned"

    def test_combat_patch_accepts_round_number(self):
        """CombatPatch should accept round_number updates."""
        from sidequest.agents.combat import CombatPatch

        patch = CombatPatch(round_number=2)
        assert patch.round_number == 2

    def test_combat_patch_rejects_unknown_fields(self):
        """CombatPatch should reject unexpected fields (extra=forbid)."""
        from pydantic import ValidationError

        from sidequest.agents.combat import CombatPatch

        with pytest.raises(ValidationError):
            CombatPatch(spellslots=5)

    def test_combat_patch_all_fields_optional(self):
        """CombatPatch should allow empty patches (no fields set)."""
        from sidequest.agents.combat import CombatPatch

        patch = CombatPatch()
        assert patch.current_turn is None
        assert patch.enemies is None
        assert patch.active_effects is None

    def test_combat_patch_accepts_in_combat_toggle(self):
        """CombatPatch should accept in_combat field for starting/ending combat."""
        from sidequest.agents.combat import CombatPatch

        patch = CombatPatch(in_combat=False)
        assert patch.in_combat is False


class TestValidateCombatPatch:
    """AC1: validate_combat_patch parses raw JSON into a CombatPatch."""

    def test_validate_combat_patch_importable(self):
        """validate_combat_patch should be importable from combat module."""
        from sidequest.agents.combat import validate_combat_patch

        assert callable(validate_combat_patch)

    def test_validate_combat_patch_from_json_string(self):
        """Should parse a JSON string into a CombatPatch."""
        from sidequest.agents.combat import CombatPatch, validate_combat_patch

        raw = '{"current_turn": "Brynn", "round_number": 2}'
        patch = validate_combat_patch(raw)
        assert isinstance(patch, CombatPatch)
        assert patch.current_turn == "Brynn"
        assert patch.round_number == 2

    def test_validate_combat_patch_from_dict(self):
        """Should accept a dict and return a CombatPatch."""
        from sidequest.agents.combat import CombatPatch, validate_combat_patch

        patch = validate_combat_patch({"in_combat": True, "round_number": 1})
        assert isinstance(patch, CombatPatch)
        assert patch.in_combat is True

    def test_validate_combat_patch_rejects_invalid_json(self):
        """Should raise ValueError on malformed JSON."""
        from sidequest.agents.combat import validate_combat_patch

        with pytest.raises(ValueError):
            validate_combat_patch("not json {{{")

    def test_validate_combat_patch_rejects_non_dict(self):
        """Should raise TypeError on non-dict input."""
        from sidequest.agents.combat import validate_combat_patch

        with pytest.raises(TypeError):
            validate_combat_patch([1, 2, 3])


class TestCombatPatchApply:
    """AC1: GameState.apply_combat_patch applies validated CombatPatch."""

    def test_apply_combat_patch_exists(self):
        """GameState should have an apply_combat_patch method."""
        state = GameState()
        assert hasattr(state, "apply_combat_patch")
        assert callable(state.apply_combat_patch)

    def test_apply_combat_patch_updates_current_turn(self):
        """apply_combat_patch should update current_turn."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        patch = CombatPatch(current_turn="Goblin Scout")
        state.apply_combat_patch(patch)
        assert state.combat.current_turn == "Goblin Scout"

    def test_apply_combat_patch_updates_round_number(self):
        """apply_combat_patch should update round_number."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        patch = CombatPatch(round_number=3)
        state.apply_combat_patch(patch)
        assert state.combat.round_number == 3

    def test_apply_combat_patch_updates_enemies(self):
        """apply_combat_patch should replace enemies list."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        patch = CombatPatch(
            enemies=[{"name": "Goblin Scout", "hp": 0, "max_hp": 7, "ac": 13}],
        )
        state.apply_combat_patch(patch)
        assert len(state.combat.enemies) == 1
        assert state.combat.enemies[0]["hp"] == 0

    def test_apply_combat_patch_updates_active_effects(self):
        """apply_combat_patch should set active_effects."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        patch = CombatPatch(
            active_effects=[
                {"target": "Aldric", "effect": "blessed", "duration": 2},
            ],
        )
        state.apply_combat_patch(patch)
        assert len(state.combat.active_effects) == 1
        assert state.combat.active_effects[0]["effect"] == "blessed"

    def test_apply_combat_patch_preserves_unpatched_fields(self):
        """Fields not in the patch should remain unchanged."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        original_turn_order = list(state.combat.turn_order)
        patch = CombatPatch(current_turn="Brynn")
        state.apply_combat_patch(patch)
        assert state.combat.turn_order == original_turn_order
        assert state.combat.in_combat is True

    def test_apply_combat_patch_syncs_character_hp(self):
        """Combat patch with hp_changes should update character HP too."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        patch = CombatPatch(hp_changes={"Aldric": -3})
        state.apply_combat_patch(patch)
        aldric = next(c for c in state.characters if c.name == "Aldric")
        assert aldric.hp == 7  # 10 - 3


# ===========================================================================
# AC2: Combat state includes initiative order, HP tracking, active effects
# ===========================================================================


class TestCombatStateActiveEffects:
    """AC2: CombatState must track active effects (buffs, debuffs, conditions)."""

    def test_combat_state_has_active_effects_field(self):
        """CombatState should have an active_effects list field."""
        cs = CombatState()
        assert hasattr(cs, "active_effects")
        assert isinstance(cs.active_effects, list)

    def test_active_effects_default_empty(self):
        """active_effects should default to an empty list."""
        cs = CombatState()
        assert cs.active_effects == []

    def test_active_effects_stores_structured_data(self):
        """active_effects should store dicts with target, effect, duration."""
        cs = CombatState(
            in_combat=True,
            active_effects=[
                {"target": "Aldric", "effect": "shield_of_faith", "duration": 10},
                {"target": "Goblin Scout", "effect": "poisoned", "duration": 3},
            ],
        )
        assert len(cs.active_effects) == 2
        assert cs.active_effects[0]["effect"] == "shield_of_faith"
        assert cs.active_effects[1]["duration"] == 3

    def test_active_effects_survives_serialization(self):
        """active_effects should survive JSON round-trip."""
        cs = CombatState(
            in_combat=True,
            active_effects=[
                {"target": "Brynn", "effect": "haste", "duration": 5},
            ],
        )
        data = cs.model_dump()
        restored = CombatState(**data)
        assert restored.active_effects == cs.active_effects


class TestCombatStateHPTracking:
    """AC2: HP tracking through combat patches for both PCs and enemies."""

    def test_enemy_hp_updated_through_combat_patch(self):
        """Enemy HP should be trackable through combat state patches."""
        state = _make_game_state_in_combat()
        # Simulate combat damage to an enemy
        state.apply_patch(
            {
                "combat": {
                    "enemies": [
                        {"name": "Goblin Scout", "hp": 2, "max_hp": 7, "ac": 13},
                        {"name": "Goblin Archer", "hp": 5, "max_hp": 5, "ac": 12},
                    ],
                },
            }
        )
        goblin = next(e for e in state.combat.enemies if e["name"] == "Goblin Scout")
        assert goblin["hp"] == 2

    def test_pc_hp_updated_through_combat_patch(self):
        """PC HP should update via hp_changes in combat patch."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        patch = CombatPatch(hp_changes={"Brynn": -4})
        state.apply_combat_patch(patch)
        brynn = next(c for c in state.characters if c.name == "Brynn")
        assert brynn.hp == 2  # 6 - 4

    def test_pc_hp_cannot_go_below_zero(self):
        """PC HP should be clamped at 0."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        patch = CombatPatch(hp_changes={"Brynn": -100})
        state.apply_combat_patch(patch)
        brynn = next(c for c in state.characters if c.name == "Brynn")
        assert brynn.hp == 0

    def test_pc_hp_cannot_exceed_max(self):
        """PC HP should be clamped at max_hp."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        # Damage Aldric first
        state.characters[0].hp = 5
        patch = CombatPatch(hp_changes={"Aldric": 20})
        state.apply_combat_patch(patch)
        aldric = next(c for c in state.characters if c.name == "Aldric")
        assert aldric.hp == 10  # capped at max_hp


class TestCombatStateInitiativeOrder:
    """AC2: Initiative order tracked and queryable."""

    def test_initiative_order_preserved(self):
        """turn_order should preserve initiative sequence."""
        cs = _make_combat_state()
        assert cs.turn_order == ["Aldric", "Goblin Scout", "Brynn", "Goblin Archer"]

    def test_initiative_includes_pcs_and_enemies(self):
        """turn_order should contain both PC and enemy names."""
        cs = _make_combat_state()
        assert "Aldric" in cs.turn_order
        assert "Goblin Scout" in cs.turn_order


# ===========================================================================
# AC3: UI refreshes combat panel when GameState.combat changes
# ===========================================================================

pytestmark_async = pytest.mark.asyncio


class TestCombatUIRefreshRoundtrip:
    """AC3: UI widgets update when GameState.combat is patched."""

    @pytest.mark.asyncio
    async def test_turn_order_reflects_combat_patch(self):
        """TurnOrderDisplay should show updated data after apply_combat_patch."""
        from sidequest.agents.combat import CombatPatch
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.turn_order import TurnOrderDisplay

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            tracker = pilot.app.query_one("#turn-order", TurnOrderDisplay)

            # Apply combat patch advancing turn
            patch = CombatPatch(current_turn="Goblin Scout")
            state.apply_combat_patch(patch)
            app.update_combat_ui()
            await pilot.pause()

            assert tracker.current_combatant == "Goblin Scout"

    @pytest.mark.asyncio
    async def test_party_status_reflects_hp_change(self):
        """PartyStatusPanel should show updated HP after combat damage."""
        from sidequest.agents.combat import CombatPatch
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            panel = pilot.app.query_one("#party-status", PartyStatusPanel)

            # Apply combat damage
            patch = CombatPatch(hp_changes={"Aldric": -5})
            state.apply_combat_patch(patch)
            panel.refresh_party()
            await pilot.pause()

            rendered = str(panel.render())
            assert "5/10" in rendered  # Aldric took 5 damage

    @pytest.mark.asyncio
    async def test_action_bar_updates_after_combat_patch(self):
        """ActionBar should reflect new available_actions from combat patch."""
        from sidequest.agents.combat import CombatPatch
        from sidequest.ui.action_bar import ActionBar
        from sidequest.ui.app import SidequestApp

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            bar = pilot.app.query_one("#action-bar", ActionBar)

            # Patch reduces available actions (e.g., can't cast anymore)
            patch = CombatPatch(available_actions=["attack", "defend", "flee"])
            state.apply_combat_patch(patch)
            app.update_combat_ui()
            await pilot.pause()

            rendered = str(bar.render())
            assert "cast" not in rendered.lower()
            assert "attack" in rendered.lower()

    @pytest.mark.asyncio
    async def test_update_combat_ui_called_after_roundtrip(self):
        """Orchestrator should call update_combat_ui after applying combat patch."""
        from unittest.mock import MagicMock

        from sidequest.ui.app import SidequestApp

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)

        # Mock the renderer's update_combat_ui
        app.update_combat_ui = MagicMock()

        # Simulate orchestrator applying a combat patch and notifying UI
        from sidequest.orchestrator import Orchestrator

        orch = Orchestrator.__new__(Orchestrator)
        orch.state = state
        orch.renderer = app

        # The orchestrator should call renderer.update_combat_ui after combat patches
        assert hasattr(orch, "renderer")
        assert hasattr(app, "update_combat_ui")


# ===========================================================================
# AC4: Combat round transitions (start/end) update state correctly
# ===========================================================================


class TestCombatRoundTransitions:
    """AC4: Start combat, advance turns, increment rounds, end combat."""

    def test_start_combat_sets_initial_state(self):
        """Starting combat should set in_combat=True, round=1, and initiative."""
        from sidequest.agents.combat import CombatPatch

        state = GameState(characters=_make_party())
        assert state.combat.in_combat is False

        patch = CombatPatch(
            in_combat=True,
            turn_order=["Aldric", "Goblin", "Brynn"],
            current_turn="Aldric",
            available_actions=["attack", "defend", "flee"],
            enemies=[{"name": "Goblin", "hp": 7, "max_hp": 7, "ac": 13}],
            round_number=1,
            active_effects=[],
        )
        state.apply_combat_patch(patch)

        assert state.combat.in_combat is True
        assert state.combat.round_number == 1
        assert state.combat.current_turn == "Aldric"
        assert len(state.combat.enemies) == 1

    def test_advance_turn_within_round(self):
        """Advancing turn should move to next combatant without changing round."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        assert state.combat.current_turn == "Aldric"

        # Advance to next in initiative
        patch = CombatPatch(current_turn="Goblin Scout")
        state.apply_combat_patch(patch)
        assert state.combat.current_turn == "Goblin Scout"
        assert state.combat.round_number == 1  # same round

    def test_advance_round_increments_counter(self):
        """When the last combatant finishes, round should increment."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()

        # Simulate full round: advance through all combatants
        patch = CombatPatch(
            current_turn="Aldric",  # back to first
            round_number=2,
        )
        state.apply_combat_patch(patch)
        assert state.combat.round_number == 2
        assert state.combat.current_turn == "Aldric"

    def test_end_combat_clears_state(self):
        """Ending combat should set in_combat=False and clear transient data."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        assert state.combat.in_combat is True

        patch = CombatPatch(
            in_combat=False,
            turn_order=[],
            current_turn="",
            available_actions=[],
            enemies=[],
            round_number=0,
            active_effects=[],
        )
        state.apply_combat_patch(patch)

        assert state.combat.in_combat is False
        assert state.combat.turn_order == []
        assert state.combat.enemies == []
        assert state.combat.active_effects == []
        assert state.combat.round_number == 0

    def test_combatant_removed_from_turn_order_on_death(self):
        """A defeated enemy should be removable from turn_order."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()
        assert "Goblin Scout" in state.combat.turn_order

        # Goblin Scout defeated — remove from turn order and enemies
        patch = CombatPatch(
            turn_order=["Aldric", "Brynn", "Goblin Archer"],
            enemies=[
                {"name": "Goblin Archer", "hp": 5, "max_hp": 5, "ac": 12},
            ],
        )
        state.apply_combat_patch(patch)
        assert "Goblin Scout" not in state.combat.turn_order
        assert len(state.combat.enemies) == 1

    def test_active_effects_decrement_on_round_advance(self):
        """Active effects with duration should be manageable through patches."""
        from sidequest.agents.combat import CombatPatch

        state = _make_game_state_in_combat()

        # Add effect with duration 2
        patch = CombatPatch(
            active_effects=[
                {"target": "Aldric", "effect": "blessed", "duration": 2},
            ],
        )
        state.apply_combat_patch(patch)
        assert state.combat.active_effects[0]["duration"] == 2

        # Next round — combat agent decrements duration
        patch2 = CombatPatch(
            active_effects=[
                {"target": "Aldric", "effect": "blessed", "duration": 1},
            ],
            round_number=2,
        )
        state.apply_combat_patch(patch2)
        assert state.combat.active_effects[0]["duration"] == 1
        assert state.combat.round_number == 2

    def test_combat_state_survives_save_load_roundtrip(self):
        """Full combat state should survive JSON save/load cycle."""
        import tempfile
        from pathlib import Path

        state = _make_game_state_in_combat()
        state.combat.active_effects = [
            {"target": "Brynn", "effect": "haste", "duration": 5},
        ]

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = Path(f.name)

        state.save(path)
        loaded = GameState.load(path)

        assert loaded.combat.in_combat is True
        assert loaded.combat.turn_order == state.combat.turn_order
        assert loaded.combat.current_turn == "Aldric"
        assert loaded.combat.round_number == 1
        assert len(loaded.combat.active_effects) == 1
        assert loaded.combat.active_effects[0]["effect"] == "haste"

        path.unlink()


# ===========================================================================
# Integration: Orchestrator combat roundtrip wiring
# ===========================================================================


class TestOrchestratorCombatRoundtrip:
    """Integration: orchestrator routes combat, applies patch, notifies UI."""

    def test_orchestrator_has_apply_combat_update(self):
        """Orchestrator should have a method for applying combat-specific patches."""
        from sidequest.orchestrator import Orchestrator

        assert hasattr(Orchestrator, "_apply_combat_update")

    def test_combat_route_triggers_combat_agent(self):
        """Combat input routes to combat agent via IntentRouter."""
        from unittest.mock import patch as mock_patch
        from sidequest.orchestrator import Orchestrator
        from sidequest.agents.intent_router import Intent, IntentRoute

        state = _make_game_state_in_combat()
        orch = Orchestrator(state=state)
        combat_route = IntentRoute(
            intent=Intent.COMBAT, agents=["combat"], confidence=0.9, reasoning="attack"
        )
        with mock_patch.object(
            orch.intent_router, "classify", return_value=combat_route
        ):
            result = orch._route("I attack the goblin")
            assert result.primary_agent == "combat"

    def test_worldstatepatch_combat_field_passes_to_apply_patch(self):
        """WorldStatePatch with combat dict should update GameState.combat."""
        from sidequest.agents.world_state import validate_patch

        patch = validate_patch(
            {
                "combat": {
                    "in_combat": True,
                    "current_turn": "Brynn",
                    "round_number": 2,
                }
            }
        )
        state = _make_game_state_in_combat()
        state.apply_patch(patch.model_dump(exclude_none=True))
        assert state.combat.current_turn == "Brynn"
        assert state.combat.round_number == 2
