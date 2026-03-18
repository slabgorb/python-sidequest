"""Tests for NPC Archetype System.

Story 2-9: NPC Archetype System
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: NPCArchetype model captures NPC template data (name, role, personality
       traits, stats, equipment templates, dialogue patterns)
  AC2: Archetype registry — list archetypes, get by ID, validate schema
  AC3: Archetype instantiation into full NPCs with customization
       (override stats, personality, equipment)
  AC4: Genre packs define archetypes in YAML (under npcs.archetypes)
  AC5: Full test coverage for definition, loading, instantiation, customization
"""

from pathlib import Path

import pytest

from sidequest.game.npc import NPC, NPCRegistry
from sidequest.genre.models import NpcArchetype


FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _veteran_archetype(**overrides) -> NpcArchetype:
    """Build a Grizzled Veteran archetype for testing."""
    data = dict(
        name="Grizzled Veteran",
        description="A former soldier who survived the civil war.",
        personality_traits=["stoic", "pragmatic", "haunted by past violence"],
        typical_classes=["Fighter"],
        typical_races=["Human", "Dwarf"],
        stat_ranges={"strength": (14, 18), "constitution": (12, 16)},
        inventory_hints=["worn sword", "dented shield", "flask of cheap spirits"],
        dialogue_quirks=[
            "speaks in short, clipped sentences",
            "pauses before answering",
        ],
        disposition_default=5,
    )
    data.update(overrides)
    return NpcArchetype(**data)


def _minimal_archetype(**overrides) -> NpcArchetype:
    """Build a minimal archetype with only required fields."""
    data = dict(name="Minimal", description="Bare-bones archetype")
    data.update(overrides)
    return NpcArchetype(**data)


# ---------------------------------------------------------------------------
# AC1: Archetype Model — template data capture
# ---------------------------------------------------------------------------


class TestArchetypeModelFields:
    """AC1: NpcArchetype captures all template data."""

    def test_archetype_has_id_field(self):
        """Archetypes need a unique identifier for registry lookup."""
        arch = _veteran_archetype()
        assert hasattr(arch, "id")
        assert arch.id  # auto-generated, non-empty

    def test_archetype_id_auto_generated(self):
        """Two archetypes get distinct auto-generated IDs."""
        a1 = _veteran_archetype()
        a2 = _veteran_archetype()
        assert a1.id != a2.id

    def test_archetype_has_role_field(self):
        """AC1: Archetypes should have a role field for NPC categorization."""
        arch = _veteran_archetype(role="warrior")
        assert arch.role == "warrior"

    def test_archetype_role_defaults_sensibly(self):
        """Role should default based on name or to a generic value."""
        arch = _minimal_archetype()
        assert hasattr(arch, "role")

    def test_archetype_stat_ranges_validated(self):
        """Stat ranges should be (min, max) tuples with min <= max."""
        arch = _veteran_archetype()
        for stat, (lo, hi) in arch.stat_ranges.items():
            assert lo <= hi, f"{stat}: min {lo} > max {hi}"


class TestArchetypeEquipmentTemplates:
    """AC1: Equipment template patterns in archetypes."""

    def test_inventory_hints_preserved(self):
        """Inventory hints from archetype are accessible."""
        arch = _veteran_archetype()
        assert "worn sword" in arch.inventory_hints

    def test_empty_inventory_hints_default(self):
        """Minimal archetype has empty inventory hints."""
        arch = _minimal_archetype()
        assert arch.inventory_hints == []


class TestArchetypeDialoguePatterns:
    """AC1: Dialogue patterns in archetypes."""

    def test_dialogue_quirks_preserved(self):
        arch = _veteran_archetype()
        assert len(arch.dialogue_quirks) == 2
        assert "clipped" in arch.dialogue_quirks[0]


# ---------------------------------------------------------------------------
# AC2: Archetype Registry — management and lookup
# ---------------------------------------------------------------------------


class TestArchetypeRegistry:
    """AC2: Extend NPCRegistry with archetype management."""

    def test_registry_has_archetype_storage(self):
        """NPCRegistry should support storing archetypes."""
        registry = NPCRegistry()
        assert hasattr(registry, "archetypes")
        assert isinstance(registry.archetypes, list)

    def test_add_archetype(self):
        """Can add an archetype to the registry."""
        registry = NPCRegistry()
        arch = _veteran_archetype()
        registry.add_archetype(arch)
        assert len(registry.archetypes) == 1

    def test_add_duplicate_archetype_raises(self):
        """Adding archetype with same ID raises ValueError."""
        registry = NPCRegistry()
        arch = _veteran_archetype()
        registry.add_archetype(arch)
        with pytest.raises(ValueError, match="already exists"):
            registry.add_archetype(arch)

    def test_get_archetype_by_id(self):
        """Can retrieve an archetype by its ID."""
        registry = NPCRegistry()
        arch = _veteran_archetype()
        registry.add_archetype(arch)
        found = registry.get_archetype(arch.id)
        assert found.name == "Grizzled Veteran"

    def test_get_archetype_missing_raises(self):
        """Getting nonexistent archetype raises KeyError."""
        registry = NPCRegistry()
        with pytest.raises(KeyError):
            registry.get_archetype("nonexistent-id")

    def test_get_archetype_by_name(self):
        """Can look up archetypes by name (case-insensitive)."""
        registry = NPCRegistry()
        registry.add_archetype(_veteran_archetype())
        results = registry.find_archetypes_by_name("grizzled veteran")
        assert len(results) == 1
        assert results[0].name == "Grizzled Veteran"

    def test_list_archetypes(self):
        """Can list all archetypes in the registry."""
        registry = NPCRegistry()
        registry.add_archetype(_veteran_archetype())
        registry.add_archetype(_minimal_archetype())
        archetypes = registry.list_archetypes()
        assert len(archetypes) == 2

    def test_remove_archetype(self):
        """Can remove an archetype by ID."""
        registry = NPCRegistry()
        arch = _veteran_archetype()
        registry.add_archetype(arch)
        removed = registry.remove_archetype(arch.id)
        assert removed.name == "Grizzled Veteran"
        assert len(registry.archetypes) == 0

    def test_remove_archetype_missing_raises(self):
        """Removing nonexistent archetype raises KeyError."""
        registry = NPCRegistry()
        with pytest.raises(KeyError):
            registry.remove_archetype("nonexistent-id")


class TestArchetypeRegistryValidation:
    """AC2: Archetype schema validation in registry."""

    def test_validate_archetype_missing_name_rejected(self):
        """Registry rejects archetypes without a name."""
        with pytest.raises(Exception):
            NpcArchetype(description="No name given")

    def test_validate_archetype_missing_description_rejected(self):
        """Registry rejects archetypes without a description."""
        with pytest.raises(Exception):
            NpcArchetype(name="No Desc")

    def test_validate_archetype_invalid_stat_range_rejected(self):
        """Stat ranges where min > max should be rejected."""
        with pytest.raises((ValueError, Exception)):
            arch = NpcArchetype(
                name="Bad Stats",
                description="Has inverted stat range",
                stat_ranges={"strength": (20, 5)},
            )
            # If validation happens lazily, force it
            arch.validate_stat_ranges()


# ---------------------------------------------------------------------------
# AC3: Archetype Instantiation — create NPCs from archetypes
# ---------------------------------------------------------------------------


class TestArchetypeInstantiation:
    """AC3: Instantiate full NPCs from archetypes."""

    def test_instantiate_creates_npc(self):
        """Instantiating an archetype produces an NPC object."""
        arch = _veteran_archetype()
        npc = arch.instantiate()
        assert isinstance(npc, NPC)

    def test_instantiated_npc_has_name(self):
        """NPC inherits the archetype's name."""
        arch = _veteran_archetype()
        npc = arch.instantiate()
        assert npc.name == "Grizzled Veteran"

    def test_instantiated_npc_has_custom_name(self):
        """Can override name during instantiation."""
        arch = _veteran_archetype()
        npc = arch.instantiate(name="Borgin the Scarred")
        assert npc.name == "Borgin the Scarred"

    def test_instantiated_npc_has_role(self):
        """NPC gets role from archetype."""
        arch = _veteran_archetype(role="warrior")
        npc = arch.instantiate()
        assert npc.role == "warrior"

    def test_instantiated_npc_has_description(self):
        """NPC inherits archetype description."""
        arch = _veteran_archetype()
        npc = arch.instantiate()
        assert "former soldier" in npc.description

    def test_instantiated_npc_has_personality(self):
        """NPC personality is composed from archetype traits."""
        arch = _veteran_archetype()
        npc = arch.instantiate()
        assert "stoic" in npc.personality

    def test_instantiated_npc_has_dialogue_quirks(self):
        """NPC inherits dialogue quirks."""
        arch = _veteran_archetype()
        npc = arch.instantiate()
        assert len(npc.dialogue_quirks) == 2

    def test_instantiated_npc_has_disposition(self):
        """NPC disposition matches archetype default."""
        arch = _veteran_archetype()
        npc = arch.instantiate()
        assert npc.disposition == 5

    def test_instantiated_npc_gets_unique_id(self):
        """Each instantiation produces a unique NPC ID."""
        arch = _veteran_archetype()
        npc1 = arch.instantiate()
        npc2 = arch.instantiate()
        assert npc1.id != npc2.id

    def test_instantiated_npc_stats_in_range(self):
        """NPC stats are generated within archetype stat_ranges."""
        arch = _veteran_archetype()
        npc = arch.instantiate()
        assert 14 <= npc.stats["strength"] <= 18
        assert 12 <= npc.stats["constitution"] <= 16

    def test_instantiated_npc_inventory_from_hints(self):
        """NPC inventory is populated from archetype inventory_hints."""
        arch = _veteran_archetype()
        npc = arch.instantiate()
        assert len(npc.inventory) > 0
        assert "worn sword" in npc.inventory


class TestArchetypeInstantiationCustomization:
    """AC3: Override stats, personality, equipment during instantiation."""

    def test_override_stats(self):
        """Can override specific stats during instantiation."""
        arch = _veteran_archetype()
        npc = arch.instantiate(stats={"strength": 20, "constitution": 20})
        assert npc.stats["strength"] == 20
        assert npc.stats["constitution"] == 20

    def test_override_personality(self):
        """Can override personality during instantiation."""
        arch = _veteran_archetype()
        npc = arch.instantiate(personality="jovial and carefree")
        assert npc.personality == "jovial and carefree"

    def test_override_inventory(self):
        """Can override inventory during instantiation."""
        arch = _veteran_archetype()
        npc = arch.instantiate(inventory=["magic sword", "healing potion"])
        assert set(npc.inventory.unstructured) == {"magic sword", "healing potion"}

    def test_override_disposition(self):
        """Can override disposition during instantiation."""
        arch = _veteran_archetype()
        npc = arch.instantiate(disposition=-50)
        assert npc.disposition == -50

    def test_override_name_and_stats_together(self):
        """Can override multiple fields simultaneously."""
        arch = _veteran_archetype()
        npc = arch.instantiate(
            name="Captain Voss",
            stats={"strength": 16},
            disposition=20,
        )
        assert npc.name == "Captain Voss"
        assert npc.stats["strength"] == 16
        assert npc.disposition == 20

    def test_partial_stat_override_keeps_generated_values(self):
        """Overriding some stats preserves generated values for others."""
        arch = _veteran_archetype()
        npc = arch.instantiate(stats={"strength": 15})
        assert npc.stats["strength"] == 15
        # Constitution should still be generated from range
        assert 12 <= npc.stats["constitution"] <= 16


class TestArchetypeInstantiationEdgeCases:
    """AC3/AC5: Edge cases for instantiation."""

    def test_minimal_archetype_instantiation(self):
        """Minimal archetype produces valid NPC with defaults."""
        arch = _minimal_archetype()
        npc = arch.instantiate()
        assert isinstance(npc, NPC)
        assert npc.name == "Minimal"

    def test_instantiate_with_empty_stat_ranges(self):
        """Archetype with no stat_ranges produces NPC with empty/default stats."""
        arch = _minimal_archetype()
        npc = arch.instantiate()
        assert isinstance(npc.stats, dict)

    def test_instantiate_preserves_archetype(self):
        """Instantiation does not mutate the original archetype."""
        arch = _veteran_archetype()
        arch.instantiate(name="Modified")
        assert arch.name == "Grizzled Veteran"  # unchanged

    def test_multiple_instantiations_independent(self):
        """Multiple NPCs from same archetype are independent objects."""
        arch = _veteran_archetype()
        npc1 = arch.instantiate()
        npc2 = arch.instantiate()
        npc1.disposition = 100
        assert npc2.disposition != 100


# ---------------------------------------------------------------------------
# AC4: Genre Pack Integration — archetypes loaded from YAML
# ---------------------------------------------------------------------------


class TestGenrePackArchetypeLoading:
    """AC4: Genre packs define archetypes in YAML."""

    def test_low_fantasy_pack_has_archetypes(self):
        """Low fantasy genre pack loads archetypes from archetypes.yaml."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        assert len(pack.archetypes) >= 6

    def test_low_fantasy_veteran_archetype(self):
        """Low fantasy pack includes Grizzled Veteran archetype."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        names = [a.name for a in pack.archetypes]
        assert "Grizzled Veteran" in names

    def test_loaded_archetypes_are_valid_models(self):
        """All loaded archetypes are valid NpcArchetype instances."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        for arch in pack.archetypes:
            assert isinstance(arch, NpcArchetype)
            assert arch.name
            assert arch.description

    def test_loaded_archetype_stat_ranges_are_tuples(self):
        """Stat ranges loaded from YAML parse as proper (min, max) tuples."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        veteran = next(a for a in pack.archetypes if a.name == "Grizzled Veteran")
        strength_range = veteran.stat_ranges["strength"]
        assert isinstance(strength_range, (list, tuple))
        assert len(strength_range) == 2
        assert strength_range[0] == 14
        assert strength_range[1] == 18


class TestGenrePackArchetypeIntegrationWithRegistry:
    """AC4/AC2: Loaded archetypes integrate with NPCRegistry."""

    def test_load_archetypes_into_registry(self):
        """Can load all genre pack archetypes into an NPCRegistry."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        assert len(registry.archetypes) == len(pack.archetypes)

    def test_instantiate_from_loaded_archetype(self):
        """Can instantiate an NPC from a genre pack archetype via registry."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        archetypes = registry.find_archetypes_by_name("Grizzled Veteran")
        assert len(archetypes) == 1
        npc = archetypes[0].instantiate(name="Old Garrick")
        assert isinstance(npc, NPC)
        assert npc.name == "Old Garrick"

    def test_instantiate_and_register_npc(self):
        """Can instantiate from archetype and add to registry's NPC list."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        archetypes = registry.find_archetypes_by_name("Weary Innkeeper")
        npc = archetypes[0].instantiate(name="Marta")
        registry.add(npc)
        assert registry.get(npc.id).name == "Marta"

    def test_all_low_fantasy_archetypes_instantiate(self):
        """Every archetype in low_fantasy pack can be instantiated."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        for arch in pack.archetypes:
            npc = arch.instantiate()
            assert isinstance(npc, NPC)
            assert npc.name == arch.name


# ---------------------------------------------------------------------------
# AC5: Additional coverage — serialization and round-trip
# ---------------------------------------------------------------------------


class TestArchetypeSerialization:
    """AC5: Archetypes serialize/deserialize correctly."""

    def test_archetype_round_trip(self):
        """Archetype survives model_dump → model_validate round-trip."""
        arch = _veteran_archetype()
        dumped = arch.model_dump()
        restored = NpcArchetype.model_validate(dumped)
        assert restored.name == arch.name
        assert restored.stat_ranges == arch.stat_ranges

    def test_instantiated_npc_round_trip(self):
        """NPC from archetype survives serialization round-trip."""
        arch = _veteran_archetype()
        npc = arch.instantiate()
        dumped = npc.model_dump()
        restored = NPC.model_validate(dumped)
        assert restored.name == npc.name
        assert restored.id == npc.id

    def test_registry_with_archetypes_round_trip(self):
        """Registry with archetypes survives serialization."""
        registry = NPCRegistry()
        registry.add_archetype(_veteran_archetype())
        registry.add_archetype(_minimal_archetype())
        dumped = registry.model_dump()
        restored = NPCRegistry.model_validate(dumped)
        assert len(restored.archetypes) == 2
