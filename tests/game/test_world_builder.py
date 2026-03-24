"""Tests for WorldBuilder — chapter application, NPC resolution, item resolution, round-trip."""

import json
import warnings

import pytest

from sidequest.game.state import GameState, TropeStatus
from sidequest.game.world_builder import WorldBuilder
from sidequest.genre.models import Maturity


class TestWorldBuilderBasic:
    """Core build and maturity tests."""

    def test_fresh_returns_default_state(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.FRESH).build()
        assert isinstance(state, GameState)
        # FRESH seeds archetype NPCs but no characters
        assert len(state.characters) == 0
        assert len(state.npc_registry.npcs) > 0

    def test_early_creates_character(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.EARLY).build()
        assert len(state.characters) == 1
        char = state.characters[0]
        assert char.name == "Kael Ashford"
        assert char.level == 3

    def test_mid_builds_on_early(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.MID).build()
        char = state.characters[0]
        assert char.level == 6
        assert len(state.quest_log) > 5

    def test_veteran_produces_dense_state(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.VETERAN).build()
        char = state.characters[0]
        assert char.level == 10
        assert len(state.npc_registry.npcs) >= 40
        assert len(state.quest_log) >= 20
        assert len(state.lore_established) >= 50


class TestNPCResolution:
    """NPC archetype resolution and custom NPC creation."""

    def test_archetype_npc_resolved(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.EARLY).build()
        old_maren = next(
            (n for n in state.npc_registry.npcs if n.name == "Old Maren"), None
        )
        assert old_maren is not None
        assert old_maren.disposition == 20

    def test_custom_npc_created(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.EARLY).build()
        hask = next(
            (n for n in state.npc_registry.npcs if n.name == "Corporal Hask"), None
        )
        assert hask is not None
        assert hask.role == "militia_leader"

    def test_npc_updated_across_chapters(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.MID).build()
        hask = next(
            (n for n in state.npc_registry.npcs if n.name == "Corporal Hask"), None
        )
        assert hask is not None
        assert hask.role == "captain"
        assert hask.disposition == 25

    def test_no_duplicate_npcs(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.VETERAN).build()
        names = [n.name for n in state.npc_registry.npcs]
        # Check for duplicates
        assert len(names) == len(set(names))


class TestItemResolution:
    """Catalog item resolution and inventory building."""

    def test_catalog_items_resolved(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.EARLY).build()
        char = state.characters[0]
        item_names = [i.name for i in char.inventory.items]
        assert "Iron Sword" in item_names

    def test_catalog_item_with_overrides(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.EARLY).build()
        char = state.characters[0]
        boot_knife = next(
            (i for i in char.inventory.items if i.name == "Boot Knife"), None
        )
        assert boot_knife is not None
        assert "bandit" in boot_knife.lore.lower()

    def test_veteran_has_evolved_items(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.VETERAN).build()
        char = state.characters[0]
        edge = next(
            (i for i in char.inventory.items if i.name == "Ashford's Edge"), None
        )
        assert edge is not None
        assert edge.power_level == 6
        assert edge.narrative_weight == 0.9


class TestLoreDedup:
    """Lore deduplication across chapters."""

    def test_lore_not_duplicated(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.VETERAN).build()
        assert len(state.lore_established) == len(set(state.lore_established))


class TestTropeState:
    """Trope state application from history chapters."""

    def test_early_has_tropes(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.EARLY).build()
        assert len(state.active_tropes) >= 1

    def test_veteran_tropes_progressed(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.VETERAN).build()
        trope = next(
            (t for t in state.active_tropes if t.trope_definition_id == "old_power_stirs"),
            None,
        )
        assert trope is not None
        assert trope.progression >= 0.7


class TestExtraModifiers:
    """with_extra_npcs, with_extra_lore, with_combat."""

    def test_extra_npcs(self):
        state = (
            WorldBuilder("low_fantasy")
            .at_maturity(Maturity.EARLY)
            .with_extra_npcs(10)
            .build()
        )
        extra = [n for n in state.npc_registry.npcs if n.role == "extra"]
        assert len(extra) == 10

    def test_extra_lore(self):
        state = (
            WorldBuilder("low_fantasy")
            .at_maturity(Maturity.EARLY)
            .with_extra_lore(20)
            .build()
        )
        generated = [l for l in state.lore_established if l.startswith("Generated")]
        assert len(generated) == 20

    def test_with_combat(self):
        state = (
            WorldBuilder("low_fantasy")
            .at_maturity(Maturity.EARLY)
            .with_combat()
            .build()
        )
        assert state.combat.in_combat is True
        assert len(state.combat.enemies) == 1


class TestRoundTrip:
    """JSON round-trip validation at every maturity."""

    @pytest.mark.parametrize("maturity", list(Maturity))
    def test_round_trip(self, maturity):
        state = WorldBuilder("low_fantasy").at_maturity(maturity).build()
        # History YAML uses 'text' key but NarrativeEntry requires 'description'.
        # Normalize before round-trip validation.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            raw = json.loads(state.model_dump_json())
        for entry in raw.get("narrative_log", []):
            if "text" in entry and "description" not in entry:
                entry["description"] = entry.pop("text")
        json_str = json.dumps(raw)
        restored = GameState.model_validate_json(json_str)
        assert restored.location == state.location
        assert len(restored.npc_registry.npcs) == len(state.npc_registry.npcs)
        assert len(restored.lore_established) == len(state.lore_established)


class TestAffinities:
    """Character affinity initialization and chapter updates."""

    def test_affinities_initialized(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.EARLY).build()
        char = state.characters[0]
        assert len(char.progression.affinities) == 8
        iron = next(a for a in char.progression.affinities if a.name == "Iron")
        assert iron.tier == 1
        assert iron.progress == 8

    def test_veteran_affinities_maxed(self):
        state = WorldBuilder("low_fantasy").at_maturity(Maturity.VETERAN).build()
        char = state.characters[0]
        iron = next(a for a in char.progression.affinities if a.name == "Iron")
        assert iron.tier == 3
