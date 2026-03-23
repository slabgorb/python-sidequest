"""Tests for typed combat and narrative collections (Story 32-6).

Replace list[dict] with Pydantic models for combat enemies, active effects,
and narrative log entries. Pure backend — no TUI or Discord wiring.

Acceptance criteria:
  AC1: Enemy Pydantic model with name, hp, max_hp fields
  AC2: ActiveEffect Pydantic model with name, duration, source fields
  AC3: NarrativeEntry Pydantic model with description, encounter_tags, timestamp
  AC4: CombatState uses typed Enemy and ActiveEffect lists
  AC5: GameState.narrative_log uses typed NarrativeEntry list
  AC6: NarrativeLog persistence round-trips typed entries through JSONL
  AC7: Backward compatibility — raw dicts still loadable via model_validate
  AC8: CombatPatch uses typed Enemy and ActiveEffect lists
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest
from pydantic import ValidationError


# --- AC1: Enemy model ---


class TestEnemyModel:
    """Enemy Pydantic model with validated fields."""

    def test_enemy_has_name_hp_max_hp(self):
        from sidequest.game.combat_models import Enemy

        enemy = Enemy(name="Goblin", hp=8, max_hp=8)
        assert enemy.name == "Goblin"
        assert enemy.hp == 8
        assert enemy.max_hp == 8

    def test_enemy_rejects_empty_name(self):
        from sidequest.game.combat_models import Enemy

        with pytest.raises(ValidationError):
            Enemy(name="", hp=8, max_hp=8)

    def test_enemy_rejects_negative_hp(self):
        from sidequest.game.combat_models import Enemy

        with pytest.raises(ValidationError):
            Enemy(name="Goblin", hp=-1, max_hp=8)

    def test_enemy_hp_cannot_exceed_max_hp(self):
        from sidequest.game.combat_models import Enemy

        with pytest.raises(ValidationError):
            Enemy(name="Goblin", hp=15, max_hp=8)

    def test_enemy_optional_fields(self):
        """Enemies can have optional ac, level, description."""
        from sidequest.game.combat_models import Enemy

        enemy = Enemy(name="Dragon", hp=100, max_hp=100, ac=18, level=10)
        assert enemy.ac == 18
        assert enemy.level == 10

    def test_enemy_serializes_to_dict(self):
        from sidequest.game.combat_models import Enemy

        enemy = Enemy(name="Goblin", hp=8, max_hp=8)
        d = enemy.model_dump()
        assert d["name"] == "Goblin"
        assert d["hp"] == 8

    def test_enemy_from_raw_dict(self):
        """Backward compat — raw dicts should parse into Enemy."""
        from sidequest.game.combat_models import Enemy

        raw = {"name": "Goblin", "hp": 8, "max_hp": 8}
        enemy = Enemy.model_validate(raw)
        assert enemy.name == "Goblin"


# --- AC2: ActiveEffect model ---


class TestActiveEffectModel:
    """ActiveEffect Pydantic model for combat status effects."""

    def test_active_effect_has_required_fields(self):
        from sidequest.game.combat_models import ActiveEffect

        effect = ActiveEffect(name="Poisoned", duration=3, source="Goblin")
        assert effect.name == "Poisoned"
        assert effect.duration == 3
        assert effect.source == "Goblin"

    def test_active_effect_rejects_empty_name(self):
        from sidequest.game.combat_models import ActiveEffect

        with pytest.raises(ValidationError):
            ActiveEffect(name="", duration=3, source="Goblin")

    def test_active_effect_rejects_negative_duration(self):
        from sidequest.game.combat_models import ActiveEffect

        with pytest.raises(ValidationError):
            ActiveEffect(name="Shield", duration=-1, source="Wizard")

    def test_active_effect_optional_target(self):
        from sidequest.game.combat_models import ActiveEffect

        effect = ActiveEffect(
            name="Blessed", duration=5, source="Cleric", target="Thrain"
        )
        assert effect.target == "Thrain"

    def test_active_effect_from_raw_dict(self):
        from sidequest.game.combat_models import ActiveEffect

        raw = {"name": "Stunned", "duration": 1, "source": "Giant"}
        effect = ActiveEffect.model_validate(raw)
        assert effect.name == "Stunned"


# --- AC3: NarrativeEntry model ---


class TestNarrativeEntryModel:
    """NarrativeEntry Pydantic model for narrative log."""

    def test_narrative_entry_has_description(self):
        from sidequest.game.narrative_models import NarrativeEntry

        entry = NarrativeEntry(description="The party enters the cave.")
        assert entry.description == "The party enters the cave."

    def test_narrative_entry_rejects_empty_description(self):
        from sidequest.game.narrative_models import NarrativeEntry

        with pytest.raises(ValidationError):
            NarrativeEntry(description="")

    def test_narrative_entry_has_optional_encounter_tags(self):
        from sidequest.game.encounter_tag import EncounterTag
        from sidequest.game.narrative_models import NarrativeEntry

        tag = EncounterTag(npc_id="goblin_chief", encounter_type="combat")
        entry = NarrativeEntry(
            description="Combat begins.", encounter_tags=[tag]
        )
        assert len(entry.encounter_tags) == 1
        assert entry.encounter_tags[0].npc_id == "goblin_chief"

    def test_narrative_entry_has_optional_speaker(self):
        from sidequest.game.narrative_models import NarrativeEntry

        entry = NarrativeEntry(
            description="'Welcome, traveler,' says the innkeeper.",
            speaker="innkeeper",
        )
        assert entry.speaker == "innkeeper"

    def test_narrative_entry_has_optional_entry_type(self):
        from sidequest.game.narrative_models import NarrativeEntry

        entry = NarrativeEntry(
            description="The dragon roars.", entry_type="narration"
        )
        assert entry.entry_type == "narration"

    def test_narrative_entry_serializes_to_dict(self):
        from sidequest.game.narrative_models import NarrativeEntry

        entry = NarrativeEntry(description="A quiet moment.")
        d = entry.model_dump()
        assert d["description"] == "A quiet moment."

    def test_narrative_entry_from_raw_dict(self):
        """Backward compat — raw dicts from JSONL should parse."""
        from sidequest.game.narrative_models import NarrativeEntry

        raw = {"description": "The battle begins."}
        entry = NarrativeEntry.model_validate(raw)
        assert entry.description == "The battle begins."

    def test_narrative_entry_from_raw_dict_with_tags(self):
        from sidequest.game.narrative_models import NarrativeEntry

        raw = {
            "description": "Combat encounter.",
            "encounter_tags": [
                {"npc_id": "wolf", "encounter_type": "combat"}
            ],
        }
        entry = NarrativeEntry.model_validate(raw)
        assert entry.encounter_tags[0].npc_id == "wolf"


# --- AC4: CombatState uses typed lists ---


class TestCombatStateTyped:
    """CombatState.enemies and .active_effects use Pydantic models."""

    def test_combat_state_enemies_are_enemy_objects(self):
        from sidequest.game.combat_models import Enemy
        from sidequest.game.state import CombatState

        cs = CombatState(
            in_combat=True,
            enemies=[Enemy(name="Goblin", hp=8, max_hp=8)],
        )
        assert isinstance(cs.enemies[0], Enemy)
        assert cs.enemies[0].name == "Goblin"

    def test_combat_state_enemies_from_raw_dicts(self):
        """Backward compat — CombatState should coerce raw dicts to Enemy."""
        from sidequest.game.combat_models import Enemy
        from sidequest.game.state import CombatState

        cs = CombatState(
            in_combat=True,
            enemies=[{"name": "Goblin", "hp": 8, "max_hp": 8}],
        )
        assert isinstance(cs.enemies[0], Enemy)

    def test_combat_state_active_effects_are_typed(self):
        from sidequest.game.combat_models import ActiveEffect
        from sidequest.game.state import CombatState

        cs = CombatState(
            in_combat=True,
            active_effects=[
                ActiveEffect(name="Poisoned", duration=3, source="Snake")
            ],
        )
        assert isinstance(cs.active_effects[0], ActiveEffect)

    def test_combat_state_active_effects_from_raw_dicts(self):
        from sidequest.game.combat_models import ActiveEffect
        from sidequest.game.state import CombatState

        cs = CombatState(
            in_combat=True,
            active_effects=[{"name": "Stunned", "duration": 1, "source": "Giant"}],
        )
        assert isinstance(cs.active_effects[0], ActiveEffect)

    def test_combat_state_serializes_enemies_to_dicts(self):
        """JSON serialization should produce plain dicts for save compat."""
        from sidequest.game.combat_models import Enemy
        from sidequest.game.state import CombatState

        cs = CombatState(
            in_combat=True,
            enemies=[Enemy(name="Goblin", hp=8, max_hp=8)],
        )
        data = cs.model_dump()
        assert isinstance(data["enemies"][0], dict)
        assert data["enemies"][0]["name"] == "Goblin"


# --- AC5: GameState.narrative_log uses typed list ---


class TestGameStateNarrativeLog:
    """GameState.narrative_log uses NarrativeEntry models."""

    def test_narrative_log_entries_are_typed(self):
        from sidequest.game.narrative_models import NarrativeEntry
        from sidequest.game.state import GameState

        state = GameState(
            narrative_log=[
                NarrativeEntry(description="The adventure begins.")
            ]
        )
        assert isinstance(state.narrative_log[0], NarrativeEntry)

    def test_narrative_log_coerces_raw_dicts(self):
        """Backward compat — raw dicts in narrative_log should coerce."""
        from sidequest.game.narrative_models import NarrativeEntry
        from sidequest.game.state import GameState

        state = GameState(
            narrative_log=[{"description": "The adventure begins."}]
        )
        assert isinstance(state.narrative_log[0], NarrativeEntry)

    def test_narrative_log_serializes_to_dicts(self):
        from sidequest.game.narrative_models import NarrativeEntry
        from sidequest.game.state import GameState

        state = GameState(
            narrative_log=[
                NarrativeEntry(description="The adventure begins.")
            ]
        )
        data = state.model_dump()
        assert isinstance(data["narrative_log"][0], dict)

    def test_narrative_log_append_via_world_state_patch(self):
        """World state patch narrative_log_entry should become NarrativeEntry."""
        from sidequest.game.narrative_models import NarrativeEntry
        from sidequest.game.state import GameState

        state = GameState()
        patch = {"narrative_log_entry": {"description": "A door creaks open."}}
        state.apply_patch(patch)
        assert len(state.narrative_log) == 1
        assert isinstance(state.narrative_log[0], NarrativeEntry)


# --- AC6: NarrativeLog persistence round-trip ---


class TestNarrativeLogPersistence:
    """NarrativeLog JSONL round-trips typed entries."""

    def test_append_typed_entry_writes_json(self):
        from sidequest.game.narrative_models import NarrativeEntry
        from sidequest.game.persistence import NarrativeLog

        with tempfile.TemporaryDirectory() as tmp:
            log = NarrativeLog(Path(tmp) / "log.jsonl")
            entry = NarrativeEntry(description="The party rests.")
            log.append(entry.model_dump())

            lines = (Path(tmp) / "log.jsonl").read_text().strip().split("\n")
            assert len(lines) == 1
            data = json.loads(lines[0])
            assert data["description"] == "The party rests."

    def test_load_returns_typed_entries(self):
        """NarrativeLog.load() should return NarrativeEntry objects."""
        from sidequest.game.narrative_models import NarrativeEntry
        from sidequest.game.persistence import TypedNarrativeLog

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "log.jsonl"
            path.write_text(
                json.dumps({"description": "Chapter one."}) + "\n"
                + json.dumps({"description": "Chapter two."}) + "\n"
            )
            log = TypedNarrativeLog(path)
            entries = log.load()
            assert len(entries) == 2
            assert all(isinstance(e, NarrativeEntry) for e in entries)
            assert entries[0].description == "Chapter one."


# --- AC7: Backward compatibility ---


class TestBackwardCompatibility:
    """Raw dict data from saved games must still load correctly."""

    def test_game_state_loads_from_json_with_raw_enemies(self):
        """A saved state.json with raw enemy dicts should still parse."""
        from sidequest.game.combat_models import Enemy
        from sidequest.game.state import GameState

        raw_state = {
            "combat": {
                "in_combat": True,
                "enemies": [{"name": "Goblin", "hp": 8, "max_hp": 8}],
                "active_effects": [],
                "turn_order": [],
                "current_turn": "",
                "available_actions": [],
                "round_number": 1,
            },
            "narrative_log": [{"description": "Combat started."}],
        }
        state = GameState.model_validate(raw_state)
        assert isinstance(state.combat.enemies[0], Enemy)

    def test_game_state_loads_from_json_with_raw_narrative(self):
        from sidequest.game.narrative_models import NarrativeEntry
        from sidequest.game.state import GameState

        raw_state = {
            "narrative_log": [
                {"description": "The party arrives."},
                {
                    "description": "They meet a stranger.",
                    "encounter_tags": [
                        {"npc_id": "stranger", "encounter_type": "social"}
                    ],
                },
            ]
        }
        state = GameState.model_validate(raw_state)
        assert all(
            isinstance(e, NarrativeEntry) for e in state.narrative_log
        )
        assert state.narrative_log[1].encounter_tags[0].npc_id == "stranger"

    def test_factory_make_combat_state_uses_typed_enemies(self):
        """Test factory should produce typed Enemy objects."""
        from sidequest.game.combat_models import Enemy
        from sidequest.testing.factories import make_combat_state

        state = make_combat_state()
        assert isinstance(state.combat.enemies[0], Enemy)


# --- AC8: CombatPatch uses typed lists ---


class TestCombatPatchTyped:
    """CombatPatch should accept and coerce typed enemy/effect lists."""

    def test_combat_patch_enemies_coerce_from_dicts(self):
        from sidequest.agents.combat import CombatPatch
        from sidequest.game.combat_models import Enemy

        patch = CombatPatch(
            enemies=[{"name": "Wolf", "hp": 6, "max_hp": 6}]
        )
        assert isinstance(patch.enemies[0], Enemy)

    def test_combat_patch_effects_coerce_from_dicts(self):
        from sidequest.agents.combat import CombatPatch
        from sidequest.game.combat_models import ActiveEffect

        patch = CombatPatch(
            active_effects=[{"name": "Burning", "duration": 2, "source": "Fire trap"}]
        )
        assert isinstance(patch.active_effects[0], ActiveEffect)

    def test_validate_combat_patch_with_typed_enemies(self):
        from sidequest.agents.combat import validate_combat_patch
        from sidequest.game.combat_models import Enemy

        raw = {"enemies": [{"name": "Orc", "hp": 12, "max_hp": 12}]}
        patch = validate_combat_patch(raw)
        assert isinstance(patch.enemies[0], Enemy)
