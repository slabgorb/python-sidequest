"""Tests for NPC registry and persistence.

Story 2-8: NPC Registry and Persistence
RED phase — these tests define the NPC model, NPCRegistry, and persistence.

The NPC model mirrors the Character model pattern: unified narrative + mechanical data.
The NPCRegistry provides CRUD operations and lookup by ID/role.
Persistence integrates with GameState save/load.

Acceptance criteria:
  AC1: NPC model supports both narrative (description, personality, role) and mechanical (stats, disposition) data
  AC2: NPCRegistry can be instantiated, NPCs added/retrieved/updated/removed
  AC3: NPCs can be serialized to JSON and loaded back with full fidelity
  AC4: Registry integrates with GameState persistence (save/load cycle)
  AC5: NPC lookup by ID and by role/type is efficient and well-tested
  AC6: All code has type hints; mypy passes; 90%+ test coverage
"""

import json

import pytest
from pydantic import ValidationError

from sidequest.game.npc import NPC, NPCRegistry


# ---------------------------------------------------------------------------
# AC1: NPC model — narrative + mechanical data
# ---------------------------------------------------------------------------


class TestNPCNarrativeFields:
    """AC1: NPC has narrative fields (description, personality, role)."""

    def test_npc_has_name(self):
        npc = NPC(name="Brokk", role="blacksmith")
        assert npc.name == "Brokk"

    def test_npc_has_role(self):
        npc = NPC(name="Brokk", role="blacksmith")
        assert npc.role == "blacksmith"

    def test_npc_has_description(self):
        npc = NPC(name="Brokk", role="blacksmith", description="A burly dwarf")
        assert npc.description == "A burly dwarf"

    def test_npc_has_personality(self):
        npc = NPC(name="Brokk", role="blacksmith", personality="Gruff but fair")
        assert npc.personality == "Gruff but fair"

    def test_npc_has_backstory(self):
        npc = NPC(
            name="Brokk", role="blacksmith", backstory="Exiled from the mountain halls"
        )
        assert npc.backstory == "Exiled from the mountain halls"

    def test_npc_has_dialogue_quirks(self):
        npc = NPC(
            name="Brokk", role="blacksmith", dialogue_quirks=["Speaks in third person"]
        )
        assert npc.dialogue_quirks == ["Speaks in third person"]

    def test_narrative_defaults(self):
        """Narrative fields default to empty when not provided."""
        npc = NPC(name="Brokk", role="blacksmith")
        assert npc.description == ""
        assert npc.personality == ""
        assert npc.backstory == ""
        assert npc.dialogue_quirks == []


class TestNPCMechanicalFields:
    """AC1: NPC has mechanical fields (stats, disposition)."""

    def test_npc_has_disposition(self):
        npc = NPC(name="Brokk", role="blacksmith", disposition=50)
        assert npc.disposition == 50

    def test_npc_has_level(self):
        npc = NPC(name="Brokk", role="blacksmith", level=5)
        assert npc.level == 5

    def test_npc_has_hp(self):
        npc = NPC(name="Brokk", role="blacksmith", hp=30, max_hp=30)
        assert npc.hp == 30
        assert npc.max_hp == 30

    def test_npc_has_ac(self):
        npc = NPC(name="Brokk", role="blacksmith", ac=12)
        assert npc.ac == 12

    def test_npc_has_stats(self):
        stats = {"strength": 16, "dexterity": 10, "constitution": 14}
        npc = NPC(name="Brokk", role="blacksmith", stats=stats)
        assert npc.stats == stats

    def test_npc_has_inventory(self):
        npc = NPC(name="Brokk", role="blacksmith", inventory=["Hammer", "Tongs"])
        assert set(npc.inventory.unstructured) == {"Hammer", "Tongs"}

    def test_mechanical_defaults(self):
        """Mechanical fields default to sensible values."""
        npc = NPC(name="Brokk", role="blacksmith")
        assert npc.disposition == 0
        assert npc.level == 1
        assert npc.hp == 10
        assert npc.max_hp == 10
        assert npc.ac == 10
        assert npc.stats == {}
        assert len(npc.inventory) == 0


class TestNPCIdentity:
    """AC1/AC5: NPC has a unique ID for registry lookup."""

    def test_npc_has_auto_generated_id(self):
        """NPC gets a unique ID if none is provided."""
        npc = NPC(name="Brokk", role="blacksmith")
        assert npc.id is not None
        assert len(npc.id) > 0

    def test_npc_accepts_explicit_id(self):
        npc = NPC(id="npc-brokk-001", name="Brokk", role="blacksmith")
        assert npc.id == "npc-brokk-001"

    def test_two_npcs_get_different_ids(self):
        npc1 = NPC(name="Brokk", role="blacksmith")
        npc2 = NPC(name="Elda", role="herbalist")
        assert npc1.id != npc2.id


class TestNPCValidation:
    """AC1: NPC model validates its inputs."""

    def test_name_cannot_be_empty(self):
        with pytest.raises(ValidationError):
            NPC(name="", role="blacksmith")

    def test_name_cannot_be_whitespace(self):
        with pytest.raises(ValidationError):
            NPC(name="   ", role="blacksmith")

    def test_name_is_stripped(self):
        npc = NPC(name="  Brokk  ", role="blacksmith")
        assert npc.name == "Brokk"

    def test_role_cannot_be_empty(self):
        with pytest.raises(ValidationError):
            NPC(name="Brokk", role="")

    def test_role_cannot_be_whitespace(self):
        with pytest.raises(ValidationError):
            NPC(name="Brokk", role="   ")

    def test_role_is_stripped(self):
        npc = NPC(name="Brokk", role="  blacksmith  ")
        assert npc.role == "blacksmith"

    def test_name_is_required(self):
        with pytest.raises(ValidationError):
            NPC(role="blacksmith")  # type: ignore[call-arg]

    def test_role_is_required(self):
        with pytest.raises(ValidationError):
            NPC(name="Brokk")  # type: ignore[call-arg]


class TestNPCFullCreation:
    """AC1: Full NPC creation with all fields populated."""

    def test_full_npc_creation(self):
        npc = NPC(
            id="npc-brokk-001",
            name="Brokk",
            role="blacksmith",
            description="A burly dwarf with soot-stained hands",
            personality="Gruff but fair, loves his craft",
            backstory="Exiled from the mountain halls for a crime he didn't commit",
            dialogue_quirks=[
                "Speaks in third person",
                "References the forge constantly",
            ],
            disposition=25,
            level=5,
            hp=40,
            max_hp=40,
            ac=14,
            stats={
                "strength": 16,
                "dexterity": 10,
                "constitution": 14,
                "intelligence": 12,
                "wisdom": 11,
                "charisma": 8,
            },
            inventory=["Masterwork hammer", "Iron tongs", "Leather apron"],
        )
        assert npc.id == "npc-brokk-001"
        assert npc.name == "Brokk"
        assert npc.role == "blacksmith"
        assert npc.description == "A burly dwarf with soot-stained hands"
        assert npc.personality == "Gruff but fair, loves his craft"
        assert npc.disposition == 25
        assert npc.level == 5
        assert npc.hp == 40
        assert len(npc.dialogue_quirks) == 2
        assert len(npc.inventory) == 3
        assert npc.stats["strength"] == 16


# ---------------------------------------------------------------------------
# AC2: NPCRegistry CRUD operations
# ---------------------------------------------------------------------------


class TestNPCRegistryInstantiation:
    """AC2: NPCRegistry can be instantiated."""

    def test_empty_registry(self):
        registry = NPCRegistry()
        assert len(registry) == 0

    def test_registry_is_iterable(self):
        registry = NPCRegistry()
        assert list(registry) == []


class TestNPCRegistryAdd:
    """AC2: NPCs can be added to the registry."""

    def test_add_npc(self):
        registry = NPCRegistry()
        npc = NPC(name="Brokk", role="blacksmith")
        registry.add(npc)
        assert len(registry) == 1

    def test_add_multiple_npcs(self):
        registry = NPCRegistry()
        registry.add(NPC(name="Brokk", role="blacksmith"))
        registry.add(NPC(name="Elda", role="herbalist"))
        registry.add(NPC(name="Rolf", role="guard"))
        assert len(registry) == 3

    def test_add_duplicate_id_raises(self):
        """Adding an NPC with an existing ID should raise."""
        registry = NPCRegistry()
        npc1 = NPC(id="npc-001", name="Brokk", role="blacksmith")
        npc2 = NPC(id="npc-001", name="Elda", role="herbalist")
        registry.add(npc1)
        with pytest.raises(ValueError, match="already exists"):
            registry.add(npc2)

    def test_add_returns_npc(self):
        """Add returns the NPC for convenience."""
        registry = NPCRegistry()
        npc = NPC(name="Brokk", role="blacksmith")
        result = registry.add(npc)
        assert result.name == "Brokk"


class TestNPCRegistryRetrieve:
    """AC2: NPCs can be retrieved from the registry."""

    def test_get_by_id(self):
        registry = NPCRegistry()
        npc = NPC(id="npc-brokk", name="Brokk", role="blacksmith")
        registry.add(npc)
        retrieved = registry.get("npc-brokk")
        assert retrieved.name == "Brokk"

    def test_get_missing_id_raises(self):
        registry = NPCRegistry()
        with pytest.raises(KeyError):
            registry.get("nonexistent")

    def test_get_returns_same_instance(self):
        registry = NPCRegistry()
        npc = NPC(id="npc-brokk", name="Brokk", role="blacksmith")
        registry.add(npc)
        retrieved = registry.get("npc-brokk")
        assert retrieved is npc


class TestNPCRegistryUpdate:
    """AC2: NPCs can be updated in the registry."""

    def test_update_npc(self):
        registry = NPCRegistry()
        npc = NPC(id="npc-brokk", name="Brokk", role="blacksmith", disposition=0)
        registry.add(npc)
        updated = NPC(id="npc-brokk", name="Brokk", role="blacksmith", disposition=50)
        registry.update(updated)
        retrieved = registry.get("npc-brokk")
        assert retrieved.disposition == 50

    def test_update_missing_npc_raises(self):
        registry = NPCRegistry()
        npc = NPC(id="npc-brokk", name="Brokk", role="blacksmith")
        with pytest.raises(KeyError):
            registry.update(npc)

    def test_update_preserves_other_npcs(self):
        registry = NPCRegistry()
        npc1 = NPC(id="npc-1", name="Brokk", role="blacksmith")
        npc2 = NPC(id="npc-2", name="Elda", role="herbalist")
        registry.add(npc1)
        registry.add(npc2)
        updated = NPC(id="npc-1", name="Brokk", role="blacksmith", disposition=99)
        registry.update(updated)
        assert registry.get("npc-2").name == "Elda"
        assert registry.get("npc-1").disposition == 99


class TestNPCRegistryRemove:
    """AC2: NPCs can be removed from the registry."""

    def test_remove_npc(self):
        registry = NPCRegistry()
        npc = NPC(id="npc-brokk", name="Brokk", role="blacksmith")
        registry.add(npc)
        registry.remove("npc-brokk")
        assert len(registry) == 0

    def test_remove_missing_npc_raises(self):
        registry = NPCRegistry()
        with pytest.raises(KeyError):
            registry.remove("nonexistent")

    def test_remove_returns_removed_npc(self):
        registry = NPCRegistry()
        npc = NPC(id="npc-brokk", name="Brokk", role="blacksmith")
        registry.add(npc)
        removed = registry.remove("npc-brokk")
        assert removed.name == "Brokk"

    def test_remove_does_not_affect_other_npcs(self):
        registry = NPCRegistry()
        registry.add(NPC(id="npc-1", name="Brokk", role="blacksmith"))
        registry.add(NPC(id="npc-2", name="Elda", role="herbalist"))
        registry.remove("npc-1")
        assert len(registry) == 1
        assert registry.get("npc-2").name == "Elda"


# ---------------------------------------------------------------------------
# AC3: JSON serialization round-trip
# ---------------------------------------------------------------------------


class TestNPCSerialization:
    """AC3: NPC model serializes to JSON and back with full fidelity."""

    def test_model_dump_includes_all_fields(self):
        npc = NPC(
            name="Brokk",
            role="blacksmith",
            description="A dwarf",
            disposition=25,
            stats={"strength": 16},
        )
        data = npc.model_dump()
        assert "id" in data
        assert "name" in data
        assert "role" in data
        assert "description" in data
        assert "personality" in data
        assert "backstory" in data
        assert "dialogue_quirks" in data
        assert "disposition" in data
        assert "level" in data
        assert "hp" in data
        assert "max_hp" in data
        assert "ac" in data
        assert "stats" in data
        assert "inventory" in data

    def test_json_round_trip(self):
        npc = NPC(
            id="npc-brokk",
            name="Brokk",
            role="blacksmith",
            description="A burly dwarf",
            personality="Gruff but fair",
            backstory="Exiled from the halls",
            dialogue_quirks=["Third person", "Forge references"],
            disposition=25,
            level=5,
            hp=40,
            max_hp=40,
            ac=14,
            stats={"strength": 16, "dexterity": 10},
            inventory=["Hammer", "Tongs"],
        )
        raw = npc.model_dump_json()
        restored = NPC.model_validate_json(raw)
        assert restored == npc

    def test_dict_round_trip(self):
        npc = NPC(name="Brokk", role="blacksmith", disposition=25)
        data = npc.model_dump()
        restored = NPC.model_validate(data)
        assert restored == npc

    def test_json_round_trip_preserves_stats(self):
        stats = {
            "strength": 16,
            "dexterity": 10,
            "constitution": 14,
            "intelligence": 12,
            "wisdom": 11,
            "charisma": 8,
        }
        npc = NPC(name="Brokk", role="blacksmith", stats=stats)
        raw = npc.model_dump_json()
        restored = NPC.model_validate_json(raw)
        assert restored.stats == stats

    def test_json_round_trip_preserves_inventory(self):
        npc = NPC(name="Brokk", role="blacksmith", inventory=["Hammer", "Tongs", "Ale"])
        raw = npc.model_dump_json()
        restored = NPC.model_validate_json(raw)
        assert set(restored.inventory.unstructured) == {"Hammer", "Tongs", "Ale"}


class TestNPCRegistrySerialization:
    """AC3: NPCRegistry serializes to JSON and back with full fidelity."""

    def test_registry_to_json(self):
        registry = NPCRegistry()
        registry.add(NPC(id="npc-1", name="Brokk", role="blacksmith"))
        registry.add(NPC(id="npc-2", name="Elda", role="herbalist"))
        data = registry.model_dump()
        assert "npcs" in data
        assert len(data["npcs"]) == 2

    def test_registry_json_round_trip(self):
        registry = NPCRegistry()
        registry.add(NPC(id="npc-1", name="Brokk", role="blacksmith", disposition=25))
        registry.add(NPC(id="npc-2", name="Elda", role="herbalist", disposition=50))
        raw = registry.model_dump_json()
        restored = NPCRegistry.model_validate_json(raw)
        assert len(restored) == 2
        assert restored.get("npc-1").name == "Brokk"
        assert restored.get("npc-2").disposition == 50

    def test_empty_registry_round_trip(self):
        registry = NPCRegistry()
        raw = registry.model_dump_json()
        restored = NPCRegistry.model_validate_json(raw)
        assert len(restored) == 0


# ---------------------------------------------------------------------------
# AC4: GameState integration
# ---------------------------------------------------------------------------


class TestGameStateNPCIntegration:
    """AC4: NPCRegistry integrates with GameState persistence."""

    def test_gamestate_has_npc_registry(self):
        from sidequest.game.state import GameState

        state = GameState()
        assert hasattr(state, "npc_registry")
        assert isinstance(state.npc_registry, NPCRegistry)

    def test_gamestate_default_registry_is_empty(self):
        from sidequest.game.state import GameState

        state = GameState()
        assert len(state.npc_registry) == 0

    def test_gamestate_with_npcs(self):
        from sidequest.game.state import GameState

        registry = NPCRegistry()
        registry.add(NPC(id="npc-1", name="Brokk", role="blacksmith"))
        state = GameState(npc_registry=registry)
        assert len(state.npc_registry) == 1
        assert state.npc_registry.get("npc-1").name == "Brokk"

    def test_gamestate_save_includes_npcs(self, tmp_path):
        from sidequest.game.state import GameState

        registry = NPCRegistry()
        registry.add(NPC(id="npc-1", name="Brokk", role="blacksmith", disposition=25))
        state = GameState(npc_registry=registry)
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert "npc_registry" in data
        assert len(data["npc_registry"]["npcs"]) == 1
        assert data["npc_registry"]["npcs"][0]["name"] == "Brokk"

    def test_gamestate_load_restores_npcs(self, tmp_path):
        from sidequest.game.state import GameState

        registry = NPCRegistry()
        registry.add(NPC(id="npc-1", name="Brokk", role="blacksmith", disposition=25))
        registry.add(NPC(id="npc-2", name="Elda", role="herbalist", disposition=50))
        original = GameState(npc_registry=registry, location="The forge")
        save_path = tmp_path / "state.json"
        original.save(save_path)
        restored = GameState.load(save_path)
        assert len(restored.npc_registry) == 2
        assert restored.npc_registry.get("npc-1").name == "Brokk"
        assert restored.npc_registry.get("npc-1").disposition == 25
        assert restored.npc_registry.get("npc-2").name == "Elda"

    def test_gamestate_round_trip_full(self, tmp_path):
        """Full round-trip: GameState with characters AND NPCs."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState

        registry = NPCRegistry()
        registry.add(
            NPC(
                id="npc-brokk",
                name="Brokk",
                role="blacksmith",
                description="A burly dwarf",
                personality="Gruff",
                disposition=25,
                level=5,
                hp=40,
                max_hp=40,
                stats={"strength": 16},
                inventory=["Hammer"],
            )
        )
        original = GameState(
            characters=[Character(name="Elara", char_class="Cleric")],
            npc_registry=registry,
            location="The forge",
            time_of_day="noon",
        )
        save_path = tmp_path / "state.json"
        original.save(save_path)
        restored = GameState.load(save_path)
        assert restored.location == "The forge"
        assert len(restored.characters) == 1
        assert restored.characters[0].name == "Elara"
        assert len(restored.npc_registry) == 1
        npc = restored.npc_registry.get("npc-brokk")
        assert npc.name == "Brokk"
        assert npc.disposition == 25
        assert npc.stats["strength"] == 16
        assert list(npc.inventory) == ["Hammer"]


# ---------------------------------------------------------------------------
# AC5: NPC lookup by ID and by role/type
# ---------------------------------------------------------------------------


class TestNPCLookupByID:
    """AC5: NPCs can be looked up by their unique ID."""

    def test_lookup_by_id(self):
        registry = NPCRegistry()
        registry.add(NPC(id="npc-brokk", name="Brokk", role="blacksmith"))
        registry.add(NPC(id="npc-elda", name="Elda", role="herbalist"))
        assert registry.get("npc-brokk").name == "Brokk"
        assert registry.get("npc-elda").name == "Elda"

    def test_lookup_missing_id_raises(self):
        registry = NPCRegistry()
        registry.add(NPC(id="npc-brokk", name="Brokk", role="blacksmith"))
        with pytest.raises(KeyError):
            registry.get("npc-unknown")


class TestNPCLookupByRole:
    """AC5: NPCs can be looked up by role/type."""

    def test_find_by_role_single_match(self):
        registry = NPCRegistry()
        registry.add(NPC(id="npc-1", name="Brokk", role="blacksmith"))
        registry.add(NPC(id="npc-2", name="Elda", role="herbalist"))
        results = registry.find_by_role("blacksmith")
        assert len(results) == 1
        assert results[0].name == "Brokk"

    def test_find_by_role_multiple_matches(self):
        registry = NPCRegistry()
        registry.add(NPC(id="npc-1", name="Rolf", role="guard"))
        registry.add(NPC(id="npc-2", name="Hilda", role="guard"))
        registry.add(NPC(id="npc-3", name="Elda", role="herbalist"))
        results = registry.find_by_role("guard")
        assert len(results) == 2
        names = {npc.name for npc in results}
        assert names == {"Rolf", "Hilda"}

    def test_find_by_role_no_match(self):
        registry = NPCRegistry()
        registry.add(NPC(id="npc-1", name="Brokk", role="blacksmith"))
        results = registry.find_by_role("wizard")
        assert results == []

    def test_find_by_role_case_insensitive(self):
        """Role lookup should be case-insensitive."""
        registry = NPCRegistry()
        registry.add(NPC(id="npc-1", name="Brokk", role="Blacksmith"))
        results = registry.find_by_role("blacksmith")
        assert len(results) == 1
        assert results[0].name == "Brokk"

    def test_find_by_role_empty_registry(self):
        registry = NPCRegistry()
        results = registry.find_by_role("guard")
        assert results == []


class TestNPCRegistryIteration:
    """AC5: Registry supports iteration and listing."""

    def test_list_all_npcs(self):
        registry = NPCRegistry()
        registry.add(NPC(id="npc-1", name="Brokk", role="blacksmith"))
        registry.add(NPC(id="npc-2", name="Elda", role="herbalist"))
        all_npcs = list(registry)
        assert len(all_npcs) == 2

    def test_contains_check(self):
        registry = NPCRegistry()
        npc = NPC(id="npc-brokk", name="Brokk", role="blacksmith")
        registry.add(npc)
        assert "npc-brokk" in registry
        assert "npc-unknown" not in registry

    def test_len_updates_on_add_remove(self):
        registry = NPCRegistry()
        assert len(registry) == 0
        registry.add(NPC(id="npc-1", name="Brokk", role="blacksmith"))
        assert len(registry) == 1
        registry.add(NPC(id="npc-2", name="Elda", role="herbalist"))
        assert len(registry) == 2
        registry.remove("npc-1")
        assert len(registry) == 1
