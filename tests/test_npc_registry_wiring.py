"""Tests for NPC registry wiring — agent instantiates from genre archetypes, tracks attitudes.

Story 7-5: NPC registry wiring
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: NPC agent instantiates NPCs from genre pack archetypes
  AC2: NPC attitudes tracked in GameState (friendly/neutral/hostile)
  AC3: Attitude changes based on player interactions
  AC4: NPC registry persists across save/load (with archetypes + attitudes)
"""

import json
import tempfile
from pathlib import Path

import pytest

from sidequest.game.npc import NPC, NPCRegistry
from sidequest.game.state import GameState
from sidequest.genre.models import GenrePack, NpcArchetype


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_archetype(**overrides) -> NpcArchetype:
    """Create a test NPC archetype."""
    defaults = {
        "id": "arch-veteran",
        "name": "Grizzled Veteran",
        "description": "A former soldier with a thousand-yard stare.",
        "role": "veteran",
        "personality_traits": ["stoic", "pragmatic"],
        "typical_classes": ["Fighter"],
        "typical_races": ["Human"],
        "stat_ranges": {"strength": (14, 18), "constitution": (12, 16)},
        "inventory_hints": ["worn sword", "dented shield"],
        "dialogue_quirks": ["speaks in clipped sentences"],
        "disposition_default": 5,
    }
    defaults.update(overrides)
    return NpcArchetype(**defaults)


def _make_merchant_archetype() -> NpcArchetype:
    """Create a merchant archetype for variety in multi-archetype tests."""
    return NpcArchetype(
        id="arch-merchant",
        name="Traveling Merchant",
        description="A road-hardened trader.",
        role="merchant",
        personality_traits=["affable", "shrewd"],
        typical_classes=["Rogue"],
        typical_races=["Human", "Halfling"],
        stat_ranges={"charisma": (12, 16), "wisdom": (10, 14)},
        inventory_hints=["trade ledger", "hidden dagger"],
        dialogue_quirks=["steers every conversation toward a deal"],
        disposition_default=15,
    )


def _make_genre_pack_with_archetypes() -> GenrePack:
    """Create a minimal GenrePack with NPC archetypes for testing."""
    from sidequest.genre.models import Lore, PackMeta, PromptExtensions, RulesConfig

    return GenrePack(
        meta=PackMeta(name="Test Fantasy", version="0.1.0", description="Test pack"),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        archetypes=[_make_archetype(), _make_merchant_archetype()],
    )


def _make_game_state_with_npcs() -> GameState:
    """Create a GameState with NPCs that have attitudes set."""
    registry = NPCRegistry()
    npc1 = NPC(
        id="npc-guard",
        name="Rolf",
        role="guard",
        attitude="neutral",
    )
    npc2 = NPC(
        id="npc-innkeeper",
        name="Marta",
        role="innkeeper",
        attitude="friendly",
    )
    registry.add(npc1)
    registry.add(npc2)
    return GameState(npc_registry=registry)


# ===========================================================================
# AC1: NPC agent instantiates NPCs from genre pack archetypes
# ===========================================================================


class TestNPCInstantiationFromArchetype:
    """AC1: NPC agent reads genre pack archetypes and instantiates NPCs."""

    def test_instantiate_npc_from_archetype_exists(self):
        """npc agent module should export an instantiate_npc_from_archetype function."""
        from sidequest.agents.npc import instantiate_npc_from_archetype

        assert callable(instantiate_npc_from_archetype)

    def test_instantiate_npc_from_archetype_returns_npc(self):
        """instantiate_npc_from_archetype should return an NPC instance."""
        from sidequest.agents.npc import instantiate_npc_from_archetype

        archetype = _make_archetype()
        npc = instantiate_npc_from_archetype(archetype)
        assert isinstance(npc, NPC)

    def test_instantiated_npc_has_archetype_role(self):
        """Instantiated NPC should inherit the archetype's role."""
        from sidequest.agents.npc import instantiate_npc_from_archetype

        archetype = _make_archetype(role="veteran")
        npc = instantiate_npc_from_archetype(archetype)
        assert npc.role == "veteran"

    def test_instantiated_npc_has_archetype_personality(self):
        """Instantiated NPC personality should derive from archetype traits."""
        from sidequest.agents.npc import instantiate_npc_from_archetype

        archetype = _make_archetype(personality_traits=["stoic", "pragmatic"])
        npc = instantiate_npc_from_archetype(archetype)
        assert "stoic" in npc.personality
        assert "pragmatic" in npc.personality

    def test_instantiated_npc_has_archetype_dialogue_quirks(self):
        """Instantiated NPC should inherit dialogue quirks from archetype."""
        from sidequest.agents.npc import instantiate_npc_from_archetype

        archetype = _make_archetype(dialogue_quirks=["speaks in clipped sentences"])
        npc = instantiate_npc_from_archetype(archetype)
        assert "speaks in clipped sentences" in npc.dialogue_quirks

    def test_instantiated_npc_has_archetype_inventory(self):
        """Instantiated NPC should get inventory from archetype hints."""
        from sidequest.agents.npc import instantiate_npc_from_archetype

        archetype = _make_archetype(inventory_hints=["worn sword", "dented shield"])
        npc = instantiate_npc_from_archetype(archetype)
        assert "worn sword" in npc.inventory
        assert "dented shield" in npc.inventory

    def test_instantiated_npc_has_stats_from_ranges(self):
        """Instantiated NPC stats should fall within archetype stat ranges."""
        from sidequest.agents.npc import instantiate_npc_from_archetype

        archetype = _make_archetype(
            stat_ranges={"strength": (14, 18), "constitution": (12, 16)},
        )
        npc = instantiate_npc_from_archetype(archetype)
        assert 14 <= npc.stats["strength"] <= 18
        assert 12 <= npc.stats["constitution"] <= 16

    def test_instantiated_npc_has_archetype_disposition(self):
        """Instantiated NPC should get default disposition from archetype."""
        from sidequest.agents.npc import instantiate_npc_from_archetype

        archetype = _make_archetype(disposition_default=5)
        npc = instantiate_npc_from_archetype(archetype)
        assert npc.disposition == 5

    def test_instantiated_npc_has_unique_id(self):
        """Each instantiated NPC should get a unique ID."""
        from sidequest.agents.npc import instantiate_npc_from_archetype

        archetype = _make_archetype()
        npc1 = instantiate_npc_from_archetype(archetype)
        npc2 = instantiate_npc_from_archetype(archetype)
        assert npc1.id != npc2.id

    def test_instantiate_with_name_override(self):
        """instantiate_npc_from_archetype should accept name override."""
        from sidequest.agents.npc import instantiate_npc_from_archetype

        archetype = _make_archetype()
        npc = instantiate_npc_from_archetype(archetype, name="Sergeant Harken")
        assert npc.name == "Sergeant Harken"

    def test_instantiate_with_stat_override(self):
        """instantiate_npc_from_archetype should accept partial stat overrides."""
        from sidequest.agents.npc import instantiate_npc_from_archetype

        archetype = _make_archetype(
            stat_ranges={"strength": (14, 18), "constitution": (12, 16)},
        )
        npc = instantiate_npc_from_archetype(archetype, stats={"strength": 20})
        assert npc.stats["strength"] == 20
        # Constitution should still be generated from range
        assert 12 <= npc.stats["constitution"] <= 16


class TestNPCAgentBatchInstantiation:
    """AC1: NPC agent can instantiate multiple NPCs from a genre pack."""

    def test_instantiate_npcs_from_genre_pack_exists(self):
        """npc agent should have instantiate_npcs_from_genre_pack function."""
        from sidequest.agents.npc import instantiate_npcs_from_genre_pack

        assert callable(instantiate_npcs_from_genre_pack)

    def test_instantiate_npcs_from_genre_pack_returns_list(self):
        """Should return a list of NPCs, one per archetype."""
        from sidequest.agents.npc import instantiate_npcs_from_genre_pack

        pack = _make_genre_pack_with_archetypes()
        npcs = instantiate_npcs_from_genre_pack(pack)
        assert isinstance(npcs, list)
        assert len(npcs) == 2

    def test_instantiate_npcs_all_are_npc_instances(self):
        """Every item in the returned list should be an NPC."""
        from sidequest.agents.npc import instantiate_npcs_from_genre_pack

        pack = _make_genre_pack_with_archetypes()
        npcs = instantiate_npcs_from_genre_pack(pack)
        for npc in npcs:
            assert isinstance(npc, NPC)

    def test_instantiate_npcs_empty_archetypes_returns_empty(self):
        """A genre pack with no archetypes should return an empty list."""
        from sidequest.agents.npc import instantiate_npcs_from_genre_pack
        from sidequest.genre.models import Lore, PackMeta, PromptExtensions, RulesConfig

        pack = GenrePack(
            meta=PackMeta(name="Empty", version="0.1.0", description="No NPCs"),
            lore=Lore(world_name="Void"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            archetypes=[],
        )
        npcs = instantiate_npcs_from_genre_pack(pack)
        assert npcs == []

    def test_instantiated_npcs_registered_in_game_state(self):
        """Instantiated NPCs should be addable to GameState.npc_registry."""
        from sidequest.agents.npc import instantiate_npcs_from_genre_pack

        pack = _make_genre_pack_with_archetypes()
        npcs = instantiate_npcs_from_genre_pack(pack)
        state = GameState()
        for npc in npcs:
            state.npc_registry.add(npc)
        assert len(state.npc_registry) == 2


class TestNPCRegistryArchetypeLoading:
    """AC1: NPCRegistry loads archetypes from genre pack for reference."""

    def test_load_archetypes_from_genre_pack(self):
        """NPCRegistry.load_archetypes should accept genre pack archetypes."""
        pack = _make_genre_pack_with_archetypes()
        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        assert len(registry.list_archetypes()) == 2

    def test_loaded_archetypes_queryable_by_name(self):
        """Loaded archetypes should be findable by name."""
        pack = _make_genre_pack_with_archetypes()
        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        results = registry.find_archetypes_by_name("Grizzled Veteran")
        assert len(results) == 1
        assert results[0].role == "veteran"

    def test_archetypes_persist_in_registry_serialization(self):
        """Archetypes should survive registry JSON round-trip."""
        pack = _make_genre_pack_with_archetypes()
        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        raw = registry.model_dump_json()
        restored = NPCRegistry.model_validate_json(raw)
        assert len(restored.list_archetypes()) == 2


# ===========================================================================
# AC2: NPC attitudes tracked in GameState (friendly/neutral/hostile)
# ===========================================================================


class TestNPCAttitudeEnum:
    """AC2: Attitude enum exists with friendly/neutral/hostile values."""

    def test_attitude_enum_importable(self):
        """Attitude should be importable from npc module."""
        from sidequest.game.npc import Attitude

        assert Attitude is not None

    def test_attitude_has_friendly(self):
        from sidequest.game.npc import Attitude

        assert hasattr(Attitude, "FRIENDLY")

    def test_attitude_has_neutral(self):
        from sidequest.game.npc import Attitude

        assert hasattr(Attitude, "NEUTRAL")

    def test_attitude_has_hostile(self):
        from sidequest.game.npc import Attitude

        assert hasattr(Attitude, "HOSTILE")

    def test_attitude_values_are_strings(self):
        """Attitude values should be string-based for JSON serialization."""
        from sidequest.game.npc import Attitude

        assert Attitude.FRIENDLY.value == "friendly"
        assert Attitude.NEUTRAL.value == "neutral"
        assert Attitude.HOSTILE.value == "hostile"


class TestNPCAttitudeField:
    """AC2: NPC model has an attitude field."""

    def test_npc_has_attitude_field(self):
        """NPC should accept an attitude field."""
        npc = NPC(name="Rolf", role="guard", attitude="neutral")
        assert npc.attitude == "neutral"

    def test_npc_attitude_defaults_to_neutral(self):
        """NPC attitude should default to 'neutral'."""
        npc = NPC(name="Rolf", role="guard")
        assert npc.attitude == "neutral"

    def test_npc_attitude_friendly(self):
        npc = NPC(name="Marta", role="innkeeper", attitude="friendly")
        assert npc.attitude == "friendly"

    def test_npc_attitude_hostile(self):
        npc = NPC(name="Grak", role="bandit", attitude="hostile")
        assert npc.attitude == "hostile"

    def test_npc_attitude_rejects_invalid_value(self):
        """NPC should reject invalid attitude values."""
        with pytest.raises(Exception):  # ValidationError or ValueError
            NPC(name="Rolf", role="guard", attitude="confused")


class TestGameStateAttitudeTracking:
    """AC2: GameState tracks NPC attitudes via npc_registry."""

    def test_attitude_accessible_via_registry_get(self):
        """NPC attitude should be accessible via registry.get(id).attitude."""
        state = _make_game_state_with_npcs()
        guard = state.npc_registry.get("npc-guard")
        assert guard.attitude == "neutral"

    def test_attitude_accessible_for_all_npcs(self):
        """All NPCs in registry should have queryable attitudes."""
        state = _make_game_state_with_npcs()
        attitudes = {
            npc.id: npc.attitude for npc in state.npc_registry
        }
        assert attitudes["npc-guard"] == "neutral"
        assert attitudes["npc-innkeeper"] == "friendly"

    def test_get_npcs_by_attitude_exists(self):
        """NPCRegistry should have a get_npcs_by_attitude method."""
        registry = NPCRegistry()
        assert hasattr(registry, "get_npcs_by_attitude")
        assert callable(registry.get_npcs_by_attitude)

    def test_get_npcs_by_attitude_filters_correctly(self):
        """get_npcs_by_attitude should return NPCs matching the attitude."""
        state = _make_game_state_with_npcs()
        friendly = state.npc_registry.get_npcs_by_attitude("friendly")
        assert len(friendly) == 1
        assert friendly[0].name == "Marta"

    def test_get_npcs_by_attitude_no_match(self):
        """get_npcs_by_attitude returns empty list when no NPCs match."""
        state = _make_game_state_with_npcs()
        hostile = state.npc_registry.get_npcs_by_attitude("hostile")
        assert hostile == []


# ===========================================================================
# AC3: Attitude changes based on player interactions
# ===========================================================================


class TestAttitudeUpdate:
    """AC3: NPC agent can update attitude based on interactions."""

    def test_update_npc_attitude_exists(self):
        """npc agent should export an update_npc_attitude function."""
        from sidequest.agents.npc import update_npc_attitude

        assert callable(update_npc_attitude)

    def test_update_attitude_neutral_to_friendly(self):
        """Positive interaction should shift attitude toward friendly."""
        from sidequest.agents.npc import update_npc_attitude

        state = _make_game_state_with_npcs()
        update_npc_attitude(state, "npc-guard", "friendly")
        guard = state.npc_registry.get("npc-guard")
        assert guard.attitude == "friendly"

    def test_update_attitude_neutral_to_hostile(self):
        """Negative interaction should shift attitude toward hostile."""
        from sidequest.agents.npc import update_npc_attitude

        state = _make_game_state_with_npcs()
        update_npc_attitude(state, "npc-guard", "hostile")
        guard = state.npc_registry.get("npc-guard")
        assert guard.attitude == "hostile"

    def test_update_attitude_friendly_to_hostile(self):
        """Dramatic betrayal can shift attitude from friendly to hostile."""
        from sidequest.agents.npc import update_npc_attitude

        state = _make_game_state_with_npcs()
        update_npc_attitude(state, "npc-innkeeper", "hostile")
        innkeeper = state.npc_registry.get("npc-innkeeper")
        assert innkeeper.attitude == "hostile"

    def test_update_attitude_invalid_npc_raises(self):
        """Updating attitude for nonexistent NPC should raise KeyError."""
        from sidequest.agents.npc import update_npc_attitude

        state = _make_game_state_with_npcs()
        with pytest.raises(KeyError):
            update_npc_attitude(state, "npc-nonexistent", "friendly")

    def test_update_attitude_invalid_value_raises(self):
        """Updating with invalid attitude value should raise ValueError."""
        from sidequest.agents.npc import update_npc_attitude

        state = _make_game_state_with_npcs()
        with pytest.raises(ValueError):
            update_npc_attitude(state, "npc-guard", "confused")

    def test_update_attitude_reflected_in_subsequent_query(self):
        """After attitude change, subsequent queries should see the new value."""
        from sidequest.agents.npc import update_npc_attitude

        state = _make_game_state_with_npcs()
        # Guard starts neutral
        assert state.npc_registry.get("npc-guard").attitude == "neutral"
        # Update to friendly
        update_npc_attitude(state, "npc-guard", "friendly")
        # Now both direct get and by_attitude should reflect the change
        assert state.npc_registry.get("npc-guard").attitude == "friendly"
        friendly = state.npc_registry.get_npcs_by_attitude("friendly")
        guard_names = [n.name for n in friendly]
        assert "Rolf" in guard_names


class TestAttitudeFromDisposition:
    """AC3: Attitude can be derived from disposition score for backward compat."""

    def test_derive_attitude_from_disposition_exists(self):
        """npc module should have a derive_attitude function."""
        from sidequest.game.npc import derive_attitude

        assert callable(derive_attitude)

    def test_positive_disposition_is_friendly(self):
        """High positive disposition should map to friendly."""
        from sidequest.game.npc import derive_attitude

        assert derive_attitude(20) == "friendly"

    def test_zero_disposition_is_neutral(self):
        """Zero disposition should map to neutral."""
        from sidequest.game.npc import derive_attitude

        assert derive_attitude(0) == "neutral"

    def test_negative_disposition_is_hostile(self):
        """Negative disposition should map to hostile."""
        from sidequest.game.npc import derive_attitude

        assert derive_attitude(-20) == "hostile"

    def test_slight_positive_is_neutral(self):
        """Small positive disposition (< threshold) should still be neutral."""
        from sidequest.game.npc import derive_attitude

        # Disposition 5 is slightly positive but not enough for "friendly"
        assert derive_attitude(5) == "neutral"

    def test_slight_negative_is_neutral(self):
        """Small negative disposition (> -threshold) should still be neutral."""
        from sidequest.game.npc import derive_attitude

        assert derive_attitude(-5) == "neutral"


# ===========================================================================
# AC4: NPC registry persists across save/load (with attitudes + archetypes)
# ===========================================================================


class TestNPCAttitudePersistence:
    """AC4: NPC attitudes survive save/load cycle."""

    def test_attitude_survives_save_load(self, tmp_path):
        """NPC attitude should persist through GameState save/load."""
        state = _make_game_state_with_npcs()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)
        guard = loaded.npc_registry.get("npc-guard")
        assert guard.attitude == "neutral"
        innkeeper = loaded.npc_registry.get("npc-innkeeper")
        assert innkeeper.attitude == "friendly"

    def test_attitude_change_persists(self, tmp_path):
        """Attitude change should survive save/load."""
        from sidequest.agents.npc import update_npc_attitude

        state = _make_game_state_with_npcs()
        update_npc_attitude(state, "npc-guard", "hostile")
        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)
        guard = loaded.npc_registry.get("npc-guard")
        assert guard.attitude == "hostile"

    def test_multiple_attitude_changes_persist(self, tmp_path):
        """Multiple attitude changes should all survive save/load."""
        from sidequest.agents.npc import update_npc_attitude

        state = _make_game_state_with_npcs()
        update_npc_attitude(state, "npc-guard", "friendly")
        update_npc_attitude(state, "npc-innkeeper", "hostile")
        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)
        assert loaded.npc_registry.get("npc-guard").attitude == "friendly"
        assert loaded.npc_registry.get("npc-innkeeper").attitude == "hostile"


class TestNPCRegistryFullPersistence:
    """AC4: Full NPC registry (NPCs + archetypes + attitudes) persists."""

    def test_full_registry_roundtrip(self, tmp_path):
        """Full registry with archetypes and attituded NPCs survives save/load."""
        from sidequest.agents.npc import instantiate_npcs_from_genre_pack

        pack = _make_genre_pack_with_archetypes()
        npcs = instantiate_npcs_from_genre_pack(pack)

        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        for npc in npcs:
            registry.add(npc)

        state = GameState(npc_registry=registry)
        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert len(loaded.npc_registry) == 2
        assert len(loaded.npc_registry.list_archetypes()) == 2

    def test_npc_data_fidelity_after_roundtrip(self, tmp_path):
        """NPC fields should match exactly after save/load."""
        registry = NPCRegistry()
        npc = NPC(
            id="npc-test",
            name="Test NPC",
            role="test",
            description="A test character",
            personality="methodical",
            attitude="friendly",
            disposition=25,
            stats={"strength": 16},
            inventory=["test item"],
            dialogue_quirks=["speaks in tests"],
        )
        registry.add(npc)
        state = GameState(npc_registry=registry, location="Test Location")
        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        restored = loaded.npc_registry.get("npc-test")
        assert restored.name == "Test NPC"
        assert restored.attitude == "friendly"
        assert restored.disposition == 25
        assert restored.stats["strength"] == 16
        assert restored.inventory == ["test item"]
        assert restored.dialogue_quirks == ["speaks in tests"]

    def test_empty_registry_persists(self, tmp_path):
        """Empty registry should still work after save/load."""
        state = GameState()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)
        assert len(loaded.npc_registry) == 0

    def test_no_npc_data_loss_on_multiple_saves(self, tmp_path):
        """Saving multiple times should not lose NPC data."""
        from sidequest.agents.npc import update_npc_attitude

        state = _make_game_state_with_npcs()
        save_path = tmp_path / "state.json"

        # Save, load, modify, save again
        state.save(save_path)
        loaded1 = GameState.load(save_path)
        update_npc_attitude(loaded1, "npc-guard", "friendly")
        loaded1.save(save_path)
        loaded2 = GameState.load(save_path)

        assert len(loaded2.npc_registry) == 2
        assert loaded2.npc_registry.get("npc-guard").attitude == "friendly"
        assert loaded2.npc_registry.get("npc-innkeeper").attitude == "friendly"
