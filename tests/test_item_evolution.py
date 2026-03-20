"""Tests for story 24-7: Item evolution — named items, power_level growth, narrative weight escalation.

TDD RED phase — all tests should fail until implementation exists.

Covers:
  AC1: ItemEvolutionConfig model in genre/models.py
  AC2: evolve_items() naming phase at naming_threshold
  AC3: evolve_items() power-up phase at power_up_threshold
  AC4: apply_patch() item_evolve and narrative_weight_delta keys
  AC5: item.id stability through all evolution mutations
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_item(**kwargs) -> Item:
    defaults = {"name": "Iron Sword", "power_level": 3, "narrative_weight": 0.0}
    defaults.update(kwargs)
    return Item(**defaults)


def _make_character(**kwargs) -> Character:
    defaults = {"name": "Thorn", "char_class": "Rogue", "race": "Human"}
    defaults.update(kwargs)
    return Character(**defaults)


def _make_state(*characters: Character) -> GameState:
    return GameState(characters=list(characters))


def _make_genre_pack_with_thresholds(naming: float = 0.5, power_up: float = 0.8):
    """Return a minimal GenrePack-like object with item_evolution config."""
    from sidequest.genre.models import (
        GenrePack,
        ItemEvolutionConfig,
        Lore,
        PackMeta,
        ProgressionConfig,
        PromptExtensions,
        RulesConfig,
    )

    iec = ItemEvolutionConfig(naming_threshold=naming, power_up_threshold=power_up)
    prog = ProgressionConfig(
        milestone_categories=["bravery"],
        milestones_per_level=3,
        max_level=10,
        item_evolution=iec,
    )
    return GenrePack(
        meta=PackMeta(name="Test", version="0.1", description="test pack"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        progression=prog,
    )


# ---------------------------------------------------------------------------
# AC1: ItemEvolutionConfig model
# ---------------------------------------------------------------------------


class TestItemEvolutionConfig:
    """AC1: ItemEvolutionConfig exists, attaches to ProgressionConfig, loads from YAML."""

    def test_item_evolution_config_exists(self):
        """ItemEvolutionConfig can be imported from genre.models."""
        from sidequest.genre.models import ItemEvolutionConfig

        cfg = ItemEvolutionConfig()
        assert cfg.naming_threshold == 0.5
        assert cfg.power_up_threshold == 0.8

    def test_item_evolution_config_custom_values(self):
        """ItemEvolutionConfig accepts custom threshold values."""
        from sidequest.genre.models import ItemEvolutionConfig

        cfg = ItemEvolutionConfig(naming_threshold=0.3, power_up_threshold=0.7)
        assert cfg.naming_threshold == 0.3
        assert cfg.power_up_threshold == 0.7

    def test_item_evolution_config_thresholds_in_0_1_range(self):
        """naming_threshold and power_up_threshold must be in [0.0, 1.0]."""
        from pydantic import ValidationError

        from sidequest.genre.models import ItemEvolutionConfig

        with pytest.raises(ValidationError):
            ItemEvolutionConfig(naming_threshold=-0.1)
        with pytest.raises(ValidationError):
            ItemEvolutionConfig(power_up_threshold=1.1)

    def test_naming_threshold_must_not_exceed_power_up_threshold(self):
        """naming_threshold > power_up_threshold raises ValueError."""
        from pydantic import ValidationError

        from sidequest.genre.models import ItemEvolutionConfig

        with pytest.raises(ValidationError):
            ItemEvolutionConfig(naming_threshold=0.9, power_up_threshold=0.5)

    def test_progression_config_has_item_evolution_field(self):
        """ProgressionConfig has item_evolution field defaulting to ItemEvolutionConfig()."""
        from sidequest.genre.models import ItemEvolutionConfig, ProgressionConfig

        prog = ProgressionConfig(milestone_categories=[], milestones_per_level=3, max_level=10)
        assert hasattr(prog, "item_evolution")
        assert isinstance(prog.item_evolution, ItemEvolutionConfig)

    def test_progression_config_omitting_item_evolution_uses_defaults(self):
        """ProgressionConfig without item_evolution still has default thresholds."""
        from sidequest.genre.models import ProgressionConfig

        prog = ProgressionConfig(milestone_categories=[], milestones_per_level=3, max_level=10)
        assert prog.item_evolution.naming_threshold == 0.5
        assert prog.item_evolution.power_up_threshold == 0.8

    def test_genre_pack_yaml_omitting_item_evolution_loads_without_error(self, tmp_path: Path):
        """A genre pack YAML without item_evolution block loads cleanly."""
        from sidequest.genre.loader import GenrePackLoader

        pack_dir = tmp_path / "test_pack"
        pack_dir.mkdir()
        pack_yaml = pack_dir / "pack.yaml"
        pack_yaml.write_text(
            "meta:\n"
            "  name: Test\n"
            "  version: '0.1'\n"
            "  description: no item_evolution\n"
            "lore:\n"
            "  world_name: Testworld\n"
            "rules:\n"
            "  stat_generation: point_buy\n"
            "prompts:\n"
            "  narrator: ''\n"
            "progression:\n"
            "  milestone_categories: [bravery]\n"
            "  milestones_per_level: 3\n"
            "  max_level: 10\n"
            "  affinities:\n"
            "    - name: Iron\n"
            "      description: Physical might\n"
            "      triggers: []\n"
            "      tier_thresholds: [3, 6, 10]\n"
            "inventory:\n"
            "  currency:\n"
            "    name: gold\n"
            "    denominations: [copper, silver, gold]\n"
        )
        loader = GenrePackLoader(str(tmp_path))
        pack = loader.load("test_pack")
        assert pack is not None
        assert pack.progression.item_evolution.naming_threshold == 0.5

    def test_low_fantasy_pack_has_item_evolution_config(self):
        """The low_fantasy genre pack defines item_evolution thresholds."""
        from sidequest.genre.loader import GenrePackLoader

        loader = GenrePackLoader("genre_packs")
        pack = loader.load("low_fantasy")
        assert pack.progression is not None
        assert hasattr(pack.progression, "item_evolution")
        assert 0.0 <= pack.progression.item_evolution.naming_threshold <= 1.0
        assert 0.0 <= pack.progression.item_evolution.power_up_threshold <= 1.0


# ---------------------------------------------------------------------------
# AC2: evolve_items() naming phase
# ---------------------------------------------------------------------------


class TestEvolveItemsNamingPhase:
    """AC2: evolve_items() triggers naming phase at naming_threshold."""

    def test_item_below_naming_threshold_not_evolved(self):
        """Item with narrative_weight=0.49 does not trigger naming phase."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.49, tags=[])
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.8)

        events = evolve_items(char, pack)

        assert "named" not in item.tags
        assert not any(e.phase == "naming" for e in events)

    def test_item_at_naming_threshold_triggers_naming(self):
        """Item with narrative_weight=0.5 triggers naming phase."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.5, tags=[])
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.8)

        events = evolve_items(char, pack)

        assert "named" in item.tags
        assert item.lore != ""
        naming_events = [e for e in events if e.phase == "naming"]
        assert len(naming_events) == 1

    def test_naming_event_has_correct_fields(self):
        """EvolveEvent returned for naming has item_id and lore string."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.5, tags=[])
        item_id_before = item.id
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.8)

        events = evolve_items(char, pack)

        naming = next(e for e in events if e.phase == "naming")
        assert naming.item_id == item_id_before
        assert isinstance(naming.lore_entry, str)
        assert len(naming.lore_entry) > 0

    def test_item_id_unchanged_after_naming(self):
        """item.id is stable through naming phase."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.6, tags=[])
        original_id = item.id
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.9)

        evolve_items(char, pack)

        assert item.id == original_id

    def test_item_name_unchanged_without_new_name(self):
        """item.name is not changed by naming phase when no new_name is provided."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(name="Iron Sword", narrative_weight=0.6, tags=[])
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.9)

        evolve_items(char, pack)

        assert item.name == "Iron Sword"

    def test_already_named_item_not_re_evolved(self):
        """Item tagged 'named' skips naming phase even if above threshold."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.9, tags=["named"], lore="Already has lore")
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.95)

        events = evolve_items(char, pack)

        assert not any(e.phase == "naming" for e in events)

    def test_naming_gate_is_tag_not_lore_emptiness(self):
        """Item with non-empty lore but no 'named' tag still triggers naming phase."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.6, tags=[], lore="Manually set lore")
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.9)

        events = evolve_items(char, pack)

        assert "named" in item.tags
        assert any(e.phase == "naming" for e in events)


# ---------------------------------------------------------------------------
# AC3: evolve_items() power-up phase
# ---------------------------------------------------------------------------


class TestEvolveItemsPowerUpPhase:
    """AC3: evolve_items() triggers power-up phase at power_up_threshold."""

    def test_item_below_power_up_threshold_not_upgraded(self):
        """Item with narrative_weight=0.79 does not trigger power-up."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.79, power_level=3, tags=["named"])
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.8)

        events = evolve_items(char, pack)

        assert item.power_level == 3
        assert not any(e.phase == "power_up" for e in events)

    def test_item_at_power_up_threshold_increments_power_level(self):
        """Item with narrative_weight=0.8 increments power_level by 1."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.8, power_level=3, tags=["named"])
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.8)

        events = evolve_items(char, pack)

        assert item.power_level == 4
        assert "power_up" in item.tags
        power_events = [e for e in events if e.phase == "power_up"]
        assert len(power_events) == 1
        assert power_events[0].power_delta == 1

    def test_power_level_capped_at_10(self):
        """Item at power_level=10 does not exceed 10; EvolveEvent still returned."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.9, power_level=10, tags=["named"])
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.8)

        events = evolve_items(char, pack)

        assert item.power_level == 10
        power_events = [e for e in events if e.phase == "power_up"]
        assert len(power_events) == 1
        assert power_events[0].power_delta == 0

    def test_already_powered_up_item_not_re_upgraded(self):
        """Item tagged 'power_up' skips power-up phase regardless of narrative_weight."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.95, power_level=5, tags=["named", "power_up"])
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.8)

        events = evolve_items(char, pack)

        assert item.power_level == 5
        assert not any(e.phase == "power_up" for e in events)

    def test_both_phases_fire_when_both_thresholds_crossed(self):
        """Both naming and power-up phases fire if narrative_weight crosses both thresholds."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.9, power_level=3, tags=[])
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.8)

        events = evolve_items(char, pack)

        phases = [e.phase for e in events]
        assert "naming" in phases
        assert "power_up" in phases

    def test_both_phases_fire_in_order_naming_then_power_up(self):
        """Naming fires before power-up when both thresholds crossed simultaneously."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.9, power_level=3, tags=[])
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.8)

        events = evolve_items(char, pack)

        phases = [e.phase for e in events]
        assert phases.index("naming") < phases.index("power_up")

    def test_power_up_event_has_item_id(self):
        """EvolveEvent for power-up contains the item_id."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.85, power_level=2, tags=["named"])
        item_id = item.id
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds(naming=0.5, power_up=0.8)

        events = evolve_items(char, pack)

        power_event = next(e for e in events if e.phase == "power_up")
        assert power_event.item_id == item_id


# ---------------------------------------------------------------------------
# AC4: evolve_item() direct function (SM spec: single-item imperative evolution)
# ---------------------------------------------------------------------------


class TestEvolveItemFunction:
    """evolve_item(item, power_level_delta, lore_entry, new_name=None) -> ItemEvolutionEvent."""

    def test_evolve_item_increases_power_level(self):
        """evolve_item increments power_level by delta."""
        from sidequest.game.progression import evolve_item

        item = _make_item(power_level=3)
        event = evolve_item(item, power_level_delta=2, lore_entry="Survived the bridge.")

        assert item.power_level == 5
        assert event.new_power == 5
        assert event.old_power == 3

    def test_evolve_item_clamps_power_level_at_10(self):
        """evolve_item clamps power_level to 10."""
        from sidequest.game.progression import evolve_item

        item = _make_item(power_level=9)
        event = evolve_item(item, power_level_delta=5, lore_entry="Overpowered.")

        assert item.power_level == 10
        assert event.new_power == 10

    def test_evolve_item_appends_lore_entry(self):
        """evolve_item sets/appends lore_entry to item.lore."""
        from sidequest.game.progression import evolve_item

        item = _make_item(lore="")
        evolve_item(item, power_level_delta=1, lore_entry="Earned its name in the Silvermine.")

        assert "Silvermine" in item.lore

    def test_evolve_item_sets_new_name(self):
        """evolve_item renames item when new_name is provided."""
        from sidequest.game.progression import evolve_item

        item = _make_item(name="Iron Sword")
        event = evolve_item(item, power_level_delta=1, lore_entry="Renamed.", new_name="Old Reliable")

        assert item.name == "Old Reliable"
        assert event.new_name == "Old Reliable"

    def test_evolve_item_no_rename_when_new_name_omitted(self):
        """evolve_item does not rename item when new_name is None."""
        from sidequest.game.progression import evolve_item

        item = _make_item(name="Iron Sword")
        event = evolve_item(item, power_level_delta=1, lore_entry="Silent upgrade.")

        assert item.name == "Iron Sword"
        assert event.new_name is None

    def test_evolve_item_bumps_narrative_weight(self):
        """evolve_item increments narrative_weight on evolution."""
        from sidequest.game.progression import evolve_item

        item = _make_item(narrative_weight=0.3)
        evolve_item(item, power_level_delta=1, lore_entry="Weight bump test.")

        assert item.narrative_weight > 0.3

    def test_item_evolution_event_fields(self):
        """ItemEvolutionEvent has item_name, old_power, new_power, lore_added, new_name."""
        from sidequest.game.progression import ItemEvolutionEvent, evolve_item

        item = _make_item(name="Dagger", power_level=2)
        event = evolve_item(item, power_level_delta=1, lore_entry="Found in the dark.", new_name="Shadowfang")

        assert isinstance(event, ItemEvolutionEvent)
        assert event.item_name == "Dagger"  # original name at call time
        assert event.old_power == 2
        assert event.new_power == 3
        assert event.lore_added == "Found in the dark."
        assert event.new_name == "Shadowfang"


# ---------------------------------------------------------------------------
# AC4 (cont): apply_patch() item_evolve key
# ---------------------------------------------------------------------------


class TestApplyPatchItemEvolve:
    """AC4: apply_patch() dispatches item_evolve patches correctly."""

    def test_item_evolve_patch_updates_name_power_lore(self):
        """Full item_evolve patch renames item, increments power_level, sets lore."""
        char = _make_character()
        item = _make_item(name="Iron Sword", power_level=2)
        char.inventory.items.append(item)
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [
                {
                    "name": "Iron Sword",
                    "new_name": "Old Reliable",
                    "power_level_delta": 1,
                    "lore_entry": "Carried through the Silvermine.",
                }
            ]
        })

        assert item.name == "Old Reliable"
        assert item.power_level == 3
        assert "Silvermine" in item.lore

    def test_item_evolve_patch_adds_named_and_power_up_tags(self):
        """item_evolve patch with name+power adds 'named' and 'power_up' tags."""
        char = _make_character()
        item = _make_item(name="Iron Sword", power_level=2, tags=[])
        char.inventory.items.append(item)
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [
                {
                    "name": "Iron Sword",
                    "new_name": "Old Reliable",
                    "power_level_delta": 1,
                    "lore_entry": "Proven in battle.",
                }
            ]
        })

        assert "named" in item.tags
        assert "power_up" in item.tags

    def test_item_evolve_patch_clamps_power_level_at_10(self):
        """item_evolve patch clamps power_level to 10, does not raise."""
        char = _make_character()
        item = _make_item(name="Iron Sword", power_level=9)
        char.inventory.items.append(item)
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [{"name": "Iron Sword", "power_level_delta": 5, "lore_entry": "Max power."}]
        })

        assert item.power_level == 10

    def test_item_evolve_patch_unknown_name_silently_skipped(self):
        """item_evolve patch with unknown item name does nothing, no error raised."""
        char = _make_character()
        state = _make_state(char)

        # Should not raise
        state.apply_patch({
            "item_evolve": [{"name": "Ghost Sword", "power_level_delta": 1, "lore_entry": "Never found."}]
        })

    def test_item_evolve_patch_appends_lore_to_lore_established(self):
        """Lore entry from item_evolve is also appended to GameState.lore_established."""
        char = _make_character()
        item = _make_item(name="Iron Sword")
        char.inventory.items.append(item)
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [
                {"name": "Iron Sword", "power_level_delta": 1, "lore_entry": "Carried through the Silvermine."}
            ]
        })

        assert "Carried through the Silvermine." in state.lore_established

    def test_item_evolve_patch_emits_character_stats_changed(self):
        """apply_patch item_evolve emits CharacterStatsChanged when power_level changes."""
        from sidequest.ui.messages import CharacterStatsChanged

        char = _make_character()
        item = _make_item(name="Iron Sword", power_level=2)
        char.inventory.items.append(item)
        state = _make_state(char)
        messages: list = []
        state.on_message = lambda msg: messages.append(msg)

        state.apply_patch({
            "item_evolve": [{"name": "Iron Sword", "power_level_delta": 1, "lore_entry": "Test."}]
        })

        matching = [m for m in messages if isinstance(m, CharacterStatsChanged)]
        assert len(matching) >= 1

    def test_item_evolve_narrative_weight_delta_increments_weight(self):
        """item_evolve with narrative_weight_delta increments item.narrative_weight."""
        char = _make_character()
        item = _make_item(name="Iron Sword", narrative_weight=0.2)
        char.inventory.items.append(item)
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [{"name": "Iron Sword", "narrative_weight_delta": 0.3}]
        })

        assert abs(item.narrative_weight - 0.5) < 1e-9

    def test_item_evolve_narrative_weight_delta_clamped_at_1(self):
        """narrative_weight_delta clamps result to 1.0, does not exceed it."""
        char = _make_character()
        item = _make_item(name="Iron Sword", narrative_weight=0.9)
        char.inventory.items.append(item)
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [{"name": "Iron Sword", "narrative_weight_delta": 0.5}]
        })

        assert item.narrative_weight == 1.0

    def test_item_evolve_narrative_weight_delta_does_not_call_evolve_items(self):
        """narrative_weight_delta patch does not auto-trigger evolve_items threshold check."""
        char = _make_character()
        # narrative_weight starts at 0.4, delta brings it to 0.9 — above both thresholds
        item = _make_item(name="Iron Sword", narrative_weight=0.4, power_level=3, tags=[])
        char.inventory.items.append(item)
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [{"name": "Iron Sword", "narrative_weight_delta": 0.5}]
        })

        # Tags should NOT be added — evolve_items() was not called automatically
        assert "named" not in item.tags
        assert "power_up" not in item.tags


# ---------------------------------------------------------------------------
# AC5: item.id stability through all evolution mutations
# ---------------------------------------------------------------------------


class TestItemIdStability:
    """AC5: id never changes through rename, power-up, or lore assignment."""

    def test_id_stable_through_apply_patch_evolve(self):
        """apply_patch item_evolve does not replace the Item object."""
        char = _make_character()
        item = _make_item(name="Iron Sword")
        original_id = item.id
        char.inventory.items.append(item)
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [
                {"name": "Iron Sword", "new_name": "Old Reliable", "power_level_delta": 1, "lore_entry": "Proven."}
            ]
        })

        assert item.id == original_id

    def test_find_by_new_name_works_after_rename(self):
        """Inventory.find_by_name(new_name) succeeds after item_evolve rename."""
        char = _make_character()
        item = _make_item(name="Iron Sword")
        char.inventory.items.append(item)
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [
                {"name": "Iron Sword", "new_name": "Old Reliable", "power_level_delta": 0, "lore_entry": "Renamed."}
            ]
        })

        assert char.inventory.find_by_name("Old Reliable") is item

    def test_find_by_old_name_fails_after_rename(self):
        """Inventory.find_by_name(old_name) returns None after item_evolve rename."""
        char = _make_character()
        item = _make_item(name="Iron Sword")
        char.inventory.items.append(item)
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [
                {"name": "Iron Sword", "new_name": "Old Reliable", "power_level_delta": 0, "lore_entry": "Renamed."}
            ]
        })

        assert char.inventory.find_by_name("Iron Sword") is None

    def test_remove_item_by_id_still_works_after_rename(self):
        """Inventory.remove_item(item.id) succeeds after rename."""
        char = _make_character()
        item = _make_item(name="Iron Sword")
        original_id = item.id
        char.inventory.items.append(item)
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [
                {"name": "Iron Sword", "new_name": "Old Reliable", "power_level_delta": 0, "lore_entry": "Renamed."}
            ]
        })

        removed = char.inventory.remove_item(original_id)
        assert removed is not None
        assert removed.id == original_id

    def test_id_stable_through_evolve_items(self):
        """evolve_items does not replace the Item object — id is unchanged."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.9, tags=[])
        original_id = item.id
        char.inventory.items.append(item)
        pack = _make_genre_pack_with_thresholds()

        evolve_items(char, pack)

        assert item.id == original_id

    def test_first_occurrence_matched_when_duplicate_names(self):
        """item_evolve patch with duplicate item names targets first occurrence."""
        char = _make_character()
        item1 = _make_item(name="Iron Sword", power_level=1)
        item2 = _make_item(name="Iron Sword", power_level=2)
        char.inventory.items.extend([item1, item2])
        state = _make_state(char)

        state.apply_patch({
            "item_evolve": [{"name": "Iron Sword", "power_level_delta": 3, "lore_entry": "First one."}]
        })

        assert item1.power_level == 4
        assert item2.power_level == 2  # untouched


# ---------------------------------------------------------------------------
# Round-trip persistence of evolved items
# ---------------------------------------------------------------------------


class TestEvolvedItemPersistence:
    """Evolved item fields survive save/load round-trip."""

    def test_evolved_item_round_trips_via_json(self, tmp_path: Path):
        """Evolved item with new name, lore, tags, and power_level persists correctly."""
        char = _make_character()
        item = _make_item(
            name="Old Reliable",
            power_level=5,
            lore="Earned in the Silvermine.",
            narrative_weight=0.85,
            tags=["named", "power_up"],
        )
        char.inventory.items.append(item)
        state = _make_state(char)

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        loaded_item = loaded.characters[0].inventory.find_by_name("Old Reliable")
        assert loaded_item is not None
        assert loaded_item.power_level == 5
        assert loaded_item.lore == "Earned in the Silvermine."
        assert loaded_item.narrative_weight == 0.85
        assert "named" in loaded_item.tags
        assert "power_up" in loaded_item.tags

    def test_evolved_item_id_preserved_after_round_trip(self, tmp_path: Path):
        """Item id is stable across save/load after evolution."""
        char = _make_character()
        item = _make_item(name="Old Reliable", power_level=5, tags=["named", "power_up"])
        original_id = item.id
        char.inventory.items.append(item)
        state = _make_state(char)

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        loaded_item = loaded.characters[0].inventory.find_by_name("Old Reliable")
        assert loaded_item.id == original_id


# ---------------------------------------------------------------------------
# Missing item_evolution config falls back to defaults
# ---------------------------------------------------------------------------


class TestMissingItemEvolutionConfigFallback:
    """evolve_items() works when genre pack has no item_evolution block."""

    def test_evolve_items_with_none_progression_returns_empty(self):
        """evolve_items() with genre_pack.progression=None returns empty list."""
        from sidequest.game.progression import evolve_items

        char = _make_character()
        item = _make_item(narrative_weight=0.9, tags=[])
        char.inventory.items.append(item)

        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )

        pack = GenrePack(
            meta=PackMeta(name="Minimal", version="0.1", description="no progression"),
            lore=Lore(world_name="Void"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            progression=None,
        )

        events = evolve_items(char, pack)
        assert events == []
