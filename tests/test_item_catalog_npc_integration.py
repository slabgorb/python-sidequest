"""Tests for item catalog and NPC archetype integration.

Story 17-5: Item catalog and NPC archetype integration
TDD RED — all tests should fail until implementation exists.

Currently NpcArchetype.instantiate() populates NPC inventory with bare strings
from inventory_hints. This story integrates the item catalog (from 17-3) so
that archetypes can reference catalog item IDs and NPCs get structured Items.

Acceptance criteria:
  AC1: NpcArchetype gains catalog_items field (list of item catalog IDs)
  AC2: NpcArchetype.instantiate() accepts optional InventoryConfig, resolves
       catalog_items to structured Items on the NPC's inventory
  AC3: Unmatched inventory_hints remain as unstructured strings (hybrid model)
  AC4: instantiate_npc_from_archetype() and instantiate_npcs_from_genre_pack()
       pass the catalog through when available
  AC5: Backward compat: instantiate without catalog still works
  AC6: Low fantasy archetypes reference catalog items where appropriate
  AC7: NPC context formatting shows structured item details
"""

from pathlib import Path

import pytest

from sidequest.game.item import Inventory, Item, ItemCategory, ItemRarity
from sidequest.game.npc import NPC
from sidequest.genre.models import (
    CurrencyConfig,
    InventoryConfig,
    InventoryPhilosophy,
    ItemCatalogEntry,
    NpcArchetype,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_catalog() -> InventoryConfig:
    """Create a minimal inventory config with a few catalog items."""
    return InventoryConfig(
        currency=CurrencyConfig(name="gold", denominations=["copper", "silver", "gold"]),
        item_catalog=[
            ItemCatalogEntry(
                id="worn_sword",
                name="Worn Sword",
                description="A blade with many notches",
                category="weapon",
                value=5,
                weight=2.0,
                rarity="common",
                power_level=1,
                tags=["melee", "blade"],
                lore="Seen better days",
                narrative_weight=0.2,
            ),
            ItemCatalogEntry(
                id="dented_shield",
                name="Dented Shield",
                description="A battered wooden shield",
                category="armor",
                value=3,
                weight=4.0,
                rarity="common",
                power_level=1,
                tags=["defense"],
                lore="Held the line more than once",
                narrative_weight=0.1,
            ),
            ItemCatalogEntry(
                id="lockpicks",
                name="Lockpicks",
                description="A set of fine metal picks",
                category="tool",
                value=15,
                weight=0.1,
                rarity="uncommon",
                power_level=0,
                tags=["thief", "tool"],
                lore="Liberated from a city watchman",
                narrative_weight=0.3,
            ),
            ItemCatalogEntry(
                id="healing_herb",
                name="Healing Herb",
                description="A pouch of dried medicinal herbs",
                category="consumable",
                value=2,
                weight=0.2,
                rarity="common",
                power_level=0,
                tags=["medicine", "herb"],
                lore="Gathered at dawn by tradition",
                narrative_weight=0.05,
            ),
        ],
        starting_equipment={},
        philosophy=InventoryPhilosophy(),
    )


def _veteran_archetype(**overrides) -> NpcArchetype:
    """Create a veteran archetype with catalog_items and inventory_hints."""
    data = {
        "name": "Grizzled Veteran",
        "description": "A former soldier",
        "personality_traits": ["stoic"],
        "typical_classes": ["Fighter"],
        "stat_ranges": {"strength": (14, 18)},
        "catalog_items": ["worn_sword", "dented_shield"],
        "inventory_hints": ["flask of cheap spirits"],
        "dialogue_quirks": ["speaks in clipped sentences"],
        "disposition_default": 5,
    }
    data.update(overrides)
    return NpcArchetype(**data)


def _fence_archetype(**overrides) -> NpcArchetype:
    """Create a fence archetype with catalog_items."""
    data = {
        "name": "Nervous Fence",
        "description": "A black-market dealer",
        "personality_traits": ["anxious", "cunning"],
        "typical_classes": ["Rogue"],
        "stat_ranges": {"dexterity": (12, 16)},
        "catalog_items": ["lockpicks"],
        "inventory_hints": ["concealed coin purse", "forged trade permits"],
        "dialogue_quirks": ["eyes dart to every exit"],
        "disposition_default": -10,
    }
    data.update(overrides)
    return NpcArchetype(**data)


# ---------------------------------------------------------------------------
# AC1: NpcArchetype gains catalog_items field
# ---------------------------------------------------------------------------


class TestArchetypeCatalogItemsField:
    """NpcArchetype has a catalog_items field for item catalog IDs."""

    def test_catalog_items_field_exists(self):
        arch = _veteran_archetype()
        assert hasattr(arch, "catalog_items")

    def test_catalog_items_stores_item_ids(self):
        arch = _veteran_archetype()
        assert arch.catalog_items == ["worn_sword", "dented_shield"]

    def test_catalog_items_defaults_empty(self):
        arch = NpcArchetype(name="Minimal", description="Bare archetype")
        assert arch.catalog_items == []

    def test_catalog_items_coexists_with_inventory_hints(self):
        """Both catalog_items and inventory_hints can be present."""
        arch = _veteran_archetype()
        assert len(arch.catalog_items) > 0
        assert len(arch.inventory_hints) > 0


# ---------------------------------------------------------------------------
# AC2: instantiate() resolves catalog_items to structured Items
# ---------------------------------------------------------------------------


class TestInstantiateWithCatalog:
    """NpcArchetype.instantiate() resolves catalog IDs to structured Items."""

    def test_catalog_items_become_structured_items(self):
        """When catalog is provided, catalog_items resolve to Item objects."""
        arch = _veteran_archetype()
        catalog = _make_catalog()
        npc = arch.instantiate(inventory_config=catalog)

        # Should have structured items from catalog
        sword = npc.inventory.find_by_name("Worn Sword")
        assert sword is not None
        assert isinstance(sword, Item)
        assert sword.category == ItemCategory.WEAPON
        assert sword.rarity == ItemRarity.COMMON

    def test_catalog_items_have_correct_metadata(self):
        """Resolved items carry full catalog metadata."""
        arch = _veteran_archetype()
        catalog = _make_catalog()
        npc = arch.instantiate(inventory_config=catalog)

        shield = npc.inventory.find_by_name("Dented Shield")
        assert shield is not None
        assert shield.value == 3
        assert shield.weight == 4.0
        assert shield.power_level == 1
        assert "defense" in shield.tags

    def test_multiple_catalog_items_resolved(self):
        """All catalog_items in the archetype are resolved."""
        arch = _veteran_archetype()
        catalog = _make_catalog()
        npc = arch.instantiate(inventory_config=catalog)

        assert npc.inventory.find_by_name("Worn Sword") is not None
        assert npc.inventory.find_by_name("Dented Shield") is not None
        assert len(npc.inventory.items) >= 2

    def test_unknown_catalog_id_stays_unstructured(self):
        """If a catalog_items ID doesn't match, it becomes an unstructured string."""
        arch = NpcArchetype(
            name="Mystery NPC",
            description="Has unknown items",
            catalog_items=["nonexistent_item"],
        )
        catalog = _make_catalog()
        npc = arch.instantiate(inventory_config=catalog)

        # Should fall back to unstructured
        assert "nonexistent_item" in npc.inventory.unstructured


# ---------------------------------------------------------------------------
# AC3: Unmatched inventory_hints remain as unstructured strings
# ---------------------------------------------------------------------------


class TestHybridInventory:
    """Catalog items become structured; hints stay unstructured."""

    def test_hints_remain_unstructured(self):
        """inventory_hints that aren't catalog IDs stay as bare strings."""
        arch = _veteran_archetype()
        catalog = _make_catalog()
        npc = arch.instantiate(inventory_config=catalog)

        # "flask of cheap spirits" is not in the catalog — stays unstructured
        assert "flask of cheap spirits" in npc.inventory.unstructured

    def test_mixed_inventory_totals(self):
        """NPC has both structured items and unstructured strings."""
        arch = _veteran_archetype()
        catalog = _make_catalog()
        npc = arch.instantiate(inventory_config=catalog)

        # 2 structured (worn_sword, dented_shield) + 1 unstructured (flask)
        assert len(npc.inventory.items) >= 2
        assert len(npc.inventory.unstructured) >= 1
        assert len(npc.inventory) >= 3

    def test_fence_has_hybrid_inventory(self):
        """Fence archetype: lockpicks structured, coin purse + permits unstructured."""
        arch = _fence_archetype()
        catalog = _make_catalog()
        npc = arch.instantiate(inventory_config=catalog)

        picks = npc.inventory.find_by_name("Lockpicks")
        assert picks is not None
        assert picks.category == ItemCategory.TOOL
        assert "concealed coin purse" in npc.inventory.unstructured
        assert "forged trade permits" in npc.inventory.unstructured

    def test_all_hints_unstructured_when_no_catalog_items(self):
        """Archetype with only hints (no catalog_items) keeps everything unstructured."""
        arch = NpcArchetype(
            name="Old Timer",
            description="A storyteller",
            inventory_hints=["walking stick", "pipe"],
        )
        catalog = _make_catalog()
        npc = arch.instantiate(inventory_config=catalog)

        assert npc.inventory.items == []
        assert "walking stick" in npc.inventory.unstructured
        assert "pipe" in npc.inventory.unstructured


# ---------------------------------------------------------------------------
# AC4: Integration functions pass catalog through
# ---------------------------------------------------------------------------


class TestIntegrationFunctions:
    """instantiate_npc_from_archetype and instantiate_npcs_from_genre_pack pass catalog."""

    def test_instantiate_npc_from_archetype_with_catalog(self):
        from sidequest.agents.npc import instantiate_npc_from_archetype

        arch = _veteran_archetype()
        catalog = _make_catalog()
        npc = instantiate_npc_from_archetype(arch, inventory_config=catalog)

        assert npc.inventory.find_by_name("Worn Sword") is not None

    def test_instantiate_npcs_from_genre_pack_uses_catalog(self):
        """When genre pack has inventory config, all NPCs get catalog items."""
        from sidequest.agents.npc import instantiate_npcs_from_genre_pack
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )

        catalog = _make_catalog()
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            archetypes=[_veteran_archetype()],
            inventory=catalog,
        )
        npcs = instantiate_npcs_from_genre_pack(pack)

        assert len(npcs) == 1
        assert npcs[0].inventory.find_by_name("Worn Sword") is not None

    def test_instantiate_npcs_from_genre_pack_no_inventory(self):
        """Genre pack without inventory config still produces NPCs with hints."""
        from sidequest.agents.npc import instantiate_npcs_from_genre_pack
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )

        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            archetypes=[
                NpcArchetype(
                    name="Simple NPC",
                    description="Basic",
                    inventory_hints=["torch"],
                )
            ],
        )
        npcs = instantiate_npcs_from_genre_pack(pack)
        assert len(npcs) == 1
        assert "torch" in npcs[0].inventory


# ---------------------------------------------------------------------------
# AC5: Backward compatibility
# ---------------------------------------------------------------------------


class TestBackwardCompatibility:
    """Existing code that calls instantiate() without catalog still works."""

    def test_instantiate_without_catalog_uses_hints(self):
        """No catalog → inventory_hints become unstructured strings as before."""
        arch = _veteran_archetype()
        npc = arch.instantiate()

        # All hints should be unstructured (legacy behavior)
        assert "flask of cheap spirits" in npc.inventory

    def test_instantiate_without_catalog_ignores_catalog_items(self):
        """Without a catalog, catalog_items can't be resolved — they become unstructured."""
        arch = _veteran_archetype()
        npc = arch.instantiate()

        # catalog_items without a catalog fall back to unstructured IDs
        assert "worn_sword" in npc.inventory.unstructured or "worn_sword" in npc.inventory

    def test_archetype_without_catalog_items_field_still_works(self):
        """Old-style archetype YAML without catalog_items still instantiates."""
        arch = NpcArchetype(
            name="Old Style",
            description="No catalog_items field",
            inventory_hints=["rusty knife"],
        )
        npc = arch.instantiate()
        assert "rusty knife" in npc.inventory

    def test_existing_archetype_yaml_still_loads(self):
        """Existing archetypes.yaml without catalog_items loads correctly."""
        from sidequest.genre import GenrePackLoader

        FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load("test_pack")
        assert len(pack.archetypes) == 1
        assert pack.archetypes[0].catalog_items == []


# ---------------------------------------------------------------------------
# AC6: Low fantasy archetypes with catalog_items
# ---------------------------------------------------------------------------


class TestLowFantasyArchetypeCatalogItems:
    """Low fantasy archetypes reference items from the inventory catalog."""

    def test_low_fantasy_archetypes_load(self):
        """Low fantasy archetypes load successfully with catalog_items."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(
            genre_packs_dir=Path(__file__).parent.parent / "genre_packs"
        )
        pack = loader.load("low_fantasy")
        assert len(pack.archetypes) > 0

    def test_low_fantasy_veteran_has_catalog_items(self):
        """The Grizzled Veteran archetype references catalog items."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(
            genre_packs_dir=Path(__file__).parent.parent / "genre_packs"
        )
        pack = loader.load("low_fantasy")
        veteran = next(
            (a for a in pack.archetypes if "veteran" in a.name.lower()), None
        )
        assert veteran is not None
        assert len(veteran.catalog_items) > 0

    def test_low_fantasy_catalog_items_resolve(self):
        """Catalog items in low fantasy archetypes exist in the item catalog."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(
            genre_packs_dir=Path(__file__).parent.parent / "genre_packs"
        )
        pack = loader.load("low_fantasy")
        assert pack.inventory is not None

        catalog_ids = {e.id for e in pack.inventory.item_catalog}
        for arch in pack.archetypes:
            for item_id in arch.catalog_items:
                assert item_id in catalog_ids, (
                    f"Archetype '{arch.name}' references unknown catalog item "
                    f"'{item_id}'"
                )

    def test_low_fantasy_npc_instantiation_with_catalog(self):
        """Instantiating low fantasy NPCs with their catalog produces structured items."""
        from sidequest.agents.npc import instantiate_npcs_from_genre_pack
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(
            genre_packs_dir=Path(__file__).parent.parent / "genre_packs"
        )
        pack = loader.load("low_fantasy")
        npcs = instantiate_npcs_from_genre_pack(pack)

        # At least one NPC should have structured items
        has_structured = any(len(npc.inventory.items) > 0 for npc in npcs)
        assert has_structured, "No NPC got structured items from the catalog"


# ---------------------------------------------------------------------------
# AC7: NPC context formatting shows structured item details
# ---------------------------------------------------------------------------


class TestNpcContextFormattingWithItems:
    """format_npc_context shows structured item details, not just names."""

    def test_context_shows_structured_item_names(self):
        from sidequest.agents.npc import format_npc_context

        arch = _veteran_archetype()
        catalog = _make_catalog()
        npc = arch.instantiate(inventory_config=catalog)

        context = format_npc_context(npc)
        assert "Worn Sword" in context
        assert "Dented Shield" in context

    def test_context_shows_unstructured_items_too(self):
        from sidequest.agents.npc import format_npc_context

        arch = _veteran_archetype()
        catalog = _make_catalog()
        npc = arch.instantiate(inventory_config=catalog)

        context = format_npc_context(npc)
        assert "flask of cheap spirits" in context

    def test_context_includes_item_categories_for_structured(self):
        """Structured items should show category info in NPC context."""
        from sidequest.agents.npc import format_npc_context

        arch = _veteran_archetype()
        catalog = _make_catalog()
        npc = arch.instantiate(inventory_config=catalog)

        context = format_npc_context(npc)
        # Should indicate item type/category for structured items
        assert "weapon" in context.lower() or "Worn Sword" in context
