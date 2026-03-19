"""Tests for Genre Pack Inventory Configuration.

Story 17-3: Genre pack inventory configuration
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: New inventory.yaml in genre packs defines: item_catalog, currency_config,
       starting_equipment, philosophy
  AC2: GenrePack Pydantic model updated with inventory configuration fields
  AC3: GenrePackLoader loads inventory.yaml and validates structure
  AC4: Low fantasy genre pack includes complete inventory configuration
  AC5: Config validates correctly (rarity, categories match enums)
  AC6: Backward compatibility: genre packs without inventory.yaml work with defaults
"""

from pathlib import Path

import pytest
import yaml

from sidequest.genre import GenrePack, GenrePackLoader
from sidequest.genre.models import (
    CurrencyConfig,
    InventoryConfig,
    InventoryPhilosophy,
    ItemCatalogEntry,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.game.item import ItemCategory, ItemRarity

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"


# ---------------------------------------------------------------------------
# Helper: minimal genre pack directory with required files
# ---------------------------------------------------------------------------

def _create_minimal_pack(tmp_path: Path, name: str = "test_inv") -> Path:
    """Create a minimal genre pack directory with required YAML files."""
    pack_dir = tmp_path / name
    pack_dir.mkdir()
    (pack_dir / "pack.yaml").write_text(
        "name: Test Inventory\nversion: '1.0.0'\ndescription: Inventory test pack\n"
    )
    (pack_dir / "lore.yaml").write_text("world_name: Testlandia\n")
    (pack_dir / "rules.yaml").write_text("{}\n")
    (pack_dir / "prompts.yaml").write_text("{}\n")
    return pack_dir


# ---------------------------------------------------------------------------
# AC1 / AC2: Pydantic models for inventory configuration
# ---------------------------------------------------------------------------


class TestCurrencyConfigModel:
    """CurrencyConfig model for genre pack currency."""

    def test_valid_currency(self):
        c = CurrencyConfig(name="gold", denominations=["copper", "silver", "gold"])
        assert c.name == "gold"
        assert len(c.denominations) == 3

    def test_missing_name_raises(self):
        with pytest.raises(Exception):
            CurrencyConfig(denominations=["copper"])

    def test_missing_denominations_raises(self):
        with pytest.raises(Exception):
            CurrencyConfig(name="gold")


class TestItemCatalogEntryModel:
    """ItemCatalogEntry model for items defined in genre pack catalogs."""

    def test_valid_catalog_entry(self):
        entry = ItemCatalogEntry(
            id="dagger_iron",
            name="Iron Dagger",
            description="A common iron dagger",
            category="weapon",
            value=10,
            weight=0.5,
            rarity="common",
            power_level=1,
            tags=["melee", "blade"],
            lore="Crafted by competent blacksmiths",
            narrative_weight=0.1,
        )
        assert entry.id == "dagger_iron"
        assert entry.name == "Iron Dagger"
        assert entry.category == "weapon"
        assert entry.rarity == "common"

    def test_missing_id_raises(self):
        with pytest.raises(Exception):
            ItemCatalogEntry(
                name="No ID",
                description="Missing id",
                category="weapon",
                value=1,
                weight=0.1,
                rarity="common",
                power_level=0,
                tags=[],
                lore="",
                narrative_weight=0.0,
            )

    def test_missing_name_raises(self):
        with pytest.raises(Exception):
            ItemCatalogEntry(
                id="no_name",
                description="Missing name",
                category="weapon",
                value=1,
                weight=0.1,
                rarity="common",
                power_level=0,
                tags=[],
                lore="",
                narrative_weight=0.0,
            )

    def test_invalid_category_raises(self):
        """AC5: category must match valid item categories."""
        with pytest.raises(Exception):
            ItemCatalogEntry(
                id="bad_cat",
                name="Bad Category",
                description="Invalid category",
                category="banana",
                value=1,
                weight=0.1,
                rarity="common",
                power_level=0,
                tags=[],
                lore="",
                narrative_weight=0.0,
            )

    def test_invalid_rarity_raises(self):
        """AC5: rarity must match valid rarity tiers."""
        with pytest.raises(Exception):
            ItemCatalogEntry(
                id="bad_rar",
                name="Bad Rarity",
                description="Invalid rarity",
                category="weapon",
                value=1,
                weight=0.1,
                rarity="mythical",
                power_level=0,
                tags=[],
                lore="",
                narrative_weight=0.0,
            )

    def test_narrative_weight_bounds(self):
        """narrative_weight must be 0.0-1.0."""
        with pytest.raises(Exception):
            ItemCatalogEntry(
                id="bad_nw",
                name="Bad NW",
                description="Out of range",
                category="misc",
                value=0,
                weight=0.0,
                rarity="common",
                power_level=0,
                tags=[],
                lore="",
                narrative_weight=1.5,
            )

    def test_power_level_bounds(self):
        """power_level must be 0-10."""
        with pytest.raises(Exception):
            ItemCatalogEntry(
                id="bad_pl",
                name="Bad PL",
                description="Out of range",
                category="misc",
                value=0,
                weight=0.0,
                rarity="common",
                power_level=15,
                tags=[],
                lore="",
                narrative_weight=0.0,
            )

    def test_to_item_conversion(self):
        """ItemCatalogEntry should be convertible to a game Item."""
        from sidequest.game.item import Item

        entry = ItemCatalogEntry(
            id="dagger_iron",
            name="Iron Dagger",
            description="A common iron dagger",
            category="weapon",
            value=10,
            weight=0.5,
            rarity="common",
            power_level=1,
            tags=["melee", "blade"],
            lore="Crafted by competent blacksmiths",
            narrative_weight=0.1,
        )
        item = entry.to_item()
        assert isinstance(item, Item)
        assert item.name == "Iron Dagger"
        assert item.id == "dagger_iron"
        assert item.category == ItemCategory.WEAPON
        assert item.rarity == ItemRarity.COMMON


class TestInventoryPhilosophyModel:
    """InventoryPhilosophy model for carry limits and restrictions."""

    def test_valid_philosophy(self):
        p = InventoryPhilosophy(
            carry_limit=30,
            restricted_categories=[],
            progression_gates={},
        )
        assert p.carry_limit == 30
        assert p.restricted_categories == []
        assert p.progression_gates == {}

    def test_unlimited_carry(self):
        """carry_limit=None means unlimited."""
        p = InventoryPhilosophy(
            carry_limit=None,
            restricted_categories=[],
            progression_gates={},
        )
        assert p.carry_limit is None

    def test_defaults(self):
        """Philosophy should have sensible defaults."""
        p = InventoryPhilosophy()
        assert p.carry_limit is None
        assert p.restricted_categories == []
        assert p.progression_gates == {}

    def test_restricted_categories(self):
        p = InventoryPhilosophy(
            restricted_categories=["quest"],
            progression_gates={},
        )
        assert "quest" in p.restricted_categories


class TestInventoryConfigModel:
    """InventoryConfig aggregates currency, catalog, starting equipment, philosophy."""

    def test_valid_config(self):
        config = InventoryConfig(
            currency=CurrencyConfig(
                name="gold", denominations=["copper", "silver", "gold"]
            ),
            item_catalog=[
                ItemCatalogEntry(
                    id="dagger_iron",
                    name="Iron Dagger",
                    description="A common iron dagger",
                    category="weapon",
                    value=10,
                    weight=0.5,
                    rarity="common",
                    power_level=1,
                    tags=["melee"],
                    lore="Common blade",
                    narrative_weight=0.1,
                ),
            ],
            starting_equipment={"fighter": ["dagger_iron"]},
            philosophy=InventoryPhilosophy(carry_limit=30),
        )
        assert config.currency.name == "gold"
        assert len(config.item_catalog) == 1
        assert config.starting_equipment["fighter"] == ["dagger_iron"]
        assert config.philosophy.carry_limit == 30

    def test_missing_currency_raises(self):
        with pytest.raises(Exception):
            InventoryConfig(
                item_catalog=[],
                starting_equipment={},
                philosophy=InventoryPhilosophy(),
            )

    def test_starting_equipment_references_validated(self):
        """AC5: starting_equipment item IDs must exist in item_catalog."""
        with pytest.raises(Exception, match="nonexistent_item"):
            InventoryConfig(
                currency=CurrencyConfig(
                    name="gold", denominations=["gold"]
                ),
                item_catalog=[
                    ItemCatalogEntry(
                        id="dagger_iron",
                        name="Iron Dagger",
                        description="A dagger",
                        category="weapon",
                        value=10,
                        weight=0.5,
                        rarity="common",
                        power_level=1,
                        tags=[],
                        lore="",
                        narrative_weight=0.0,
                    ),
                ],
                starting_equipment={"fighter": ["nonexistent_item"]},
                philosophy=InventoryPhilosophy(),
            )

    def test_catalog_lookup_by_id(self):
        """InventoryConfig should support looking up items by ID."""
        config = InventoryConfig(
            currency=CurrencyConfig(name="gold", denominations=["gold"]),
            item_catalog=[
                ItemCatalogEntry(
                    id="dagger_iron",
                    name="Iron Dagger",
                    description="A dagger",
                    category="weapon",
                    value=10,
                    weight=0.5,
                    rarity="common",
                    power_level=1,
                    tags=[],
                    lore="",
                    narrative_weight=0.0,
                ),
            ],
            starting_equipment={},
            philosophy=InventoryPhilosophy(),
        )
        item = config.get_catalog_item("dagger_iron")
        assert item is not None
        assert item.name == "Iron Dagger"

    def test_catalog_lookup_missing_returns_none(self):
        config = InventoryConfig(
            currency=CurrencyConfig(name="gold", denominations=["gold"]),
            item_catalog=[],
            starting_equipment={},
            philosophy=InventoryPhilosophy(),
        )
        assert config.get_catalog_item("nonexistent") is None


# ---------------------------------------------------------------------------
# AC2: GenrePack model includes inventory field
# ---------------------------------------------------------------------------


class TestGenrePackInventoryField:
    """GenrePack model should have an optional inventory field."""

    def test_genre_pack_has_inventory_field(self):
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
        )
        assert hasattr(pack, "inventory")

    def test_genre_pack_inventory_defaults_none(self):
        """AC6: inventory defaults to None when not provided."""
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
        )
        assert pack.inventory is None

    def test_genre_pack_with_inventory(self):
        config = InventoryConfig(
            currency=CurrencyConfig(name="gold", denominations=["gold"]),
            item_catalog=[],
            starting_equipment={},
            philosophy=InventoryPhilosophy(),
        )
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            inventory=config,
        )
        assert pack.inventory is not None
        assert pack.inventory.currency.name == "gold"


# ---------------------------------------------------------------------------
# AC3: GenrePackLoader loads inventory.yaml
# ---------------------------------------------------------------------------


class TestLoaderInventoryYaml:
    """GenrePackLoader loads inventory.yaml from genre pack directories."""

    def test_load_pack_with_inventory_yaml(self, tmp_path):
        """Loader parses inventory.yaml into InventoryConfig."""
        pack_dir = _create_minimal_pack(tmp_path)
        (pack_dir / "inventory.yaml").write_text(yaml.dump({
            "currency": {
                "name": "gold",
                "denominations": ["copper", "silver", "gold"],
            },
            "item_catalog": [
                {
                    "id": "dagger_iron",
                    "name": "Iron Dagger",
                    "description": "A common iron dagger",
                    "category": "weapon",
                    "value": 10,
                    "weight": 0.5,
                    "rarity": "common",
                    "power_level": 1,
                    "tags": ["melee", "blade"],
                    "lore": "Crafted by blacksmiths",
                    "narrative_weight": 0.1,
                },
            ],
            "starting_equipment": {
                "fighter": ["dagger_iron"],
            },
            "philosophy": {
                "carry_limit": 30,
                "restricted_categories": [],
                "progression_gates": {},
            },
        }))

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_inv")
        assert pack.inventory is not None
        assert isinstance(pack.inventory, InventoryConfig)
        assert pack.inventory.currency.name == "gold"
        assert len(pack.inventory.item_catalog) == 1
        assert pack.inventory.item_catalog[0].id == "dagger_iron"
        assert pack.inventory.philosophy.carry_limit == 30

    def test_load_pack_without_inventory_yaml(self, tmp_path):
        """AC6: Pack without inventory.yaml should load with inventory=None."""
        _create_minimal_pack(tmp_path)

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_inv")
        assert pack.inventory is None

    def test_invalid_inventory_yaml_raises(self, tmp_path):
        """Invalid inventory.yaml content should raise a clear error."""
        pack_dir = _create_minimal_pack(tmp_path)
        (pack_dir / "inventory.yaml").write_text(yaml.dump({
            "currency": {"name": "gold"},
            # missing denominations — should fail validation
        }))

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        with pytest.raises(Exception):
            loader.load("test_inv")

    def test_malformed_inventory_yaml_raises(self, tmp_path):
        """Malformed YAML in inventory.yaml raises a clear error."""
        pack_dir = _create_minimal_pack(tmp_path)
        (pack_dir / "inventory.yaml").write_text("{{{{ not valid yaml ::::")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        with pytest.raises(Exception):
            loader.load("test_inv")

    def test_starting_equipment_cross_validation(self, tmp_path):
        """AC5: Loader validates starting_equipment references exist in catalog."""
        pack_dir = _create_minimal_pack(tmp_path)
        (pack_dir / "inventory.yaml").write_text(yaml.dump({
            "currency": {
                "name": "gold",
                "denominations": ["gold"],
            },
            "item_catalog": [
                {
                    "id": "dagger_iron",
                    "name": "Iron Dagger",
                    "description": "A dagger",
                    "category": "weapon",
                    "value": 10,
                    "weight": 0.5,
                    "rarity": "common",
                    "power_level": 1,
                    "tags": [],
                    "lore": "",
                    "narrative_weight": 0.0,
                },
            ],
            "starting_equipment": {
                "fighter": ["dagger_iron", "ghost_sword"],
            },
            "philosophy": {
                "carry_limit": 30,
                "restricted_categories": [],
                "progression_gates": {},
            },
        }))

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        with pytest.raises(Exception, match="ghost_sword"):
            loader.load("test_inv")


# ---------------------------------------------------------------------------
# AC6: Backward compatibility
# ---------------------------------------------------------------------------


class TestBackwardCompatibility:
    """Existing genre packs without inventory.yaml must continue to work."""

    def test_existing_test_fixture_still_loads(self):
        """The test_pack fixture has no inventory.yaml — must still load."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load("test_pack")
        assert isinstance(pack, GenrePack)
        assert pack.inventory is None

    def test_existing_fields_unaffected(self):
        """Adding inventory field must not break existing genre pack fields."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load("test_pack")
        assert pack.meta.name == "Test Pack"
        assert pack.lore.world_name == "Testlandia"
        assert len(pack.archetypes) == 1

    def test_model_dump_includes_inventory_none(self):
        """model_dump() should include inventory=None for packs without it."""
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
        )
        dumped = pack.model_dump()
        assert "inventory" in dumped
        assert dumped["inventory"] is None


# ---------------------------------------------------------------------------
# AC4: Low fantasy genre pack includes complete inventory configuration
# ---------------------------------------------------------------------------


LOW_FANTASY_DIR = Path(__file__).parent.parent / "genre_packs" / "low_fantasy"


class TestLowFantasyInventoryConfig:
    """Low fantasy genre pack should include a complete inventory.yaml."""

    def test_inventory_yaml_exists(self):
        """AC4: low_fantasy/inventory.yaml must exist."""
        assert (LOW_FANTASY_DIR / "inventory.yaml").exists()

    def test_low_fantasy_loads_with_inventory(self):
        """AC4: Low fantasy pack loads with populated inventory config."""
        loader = GenrePackLoader(
            genre_packs_dir=LOW_FANTASY_DIR.parent
        )
        pack = loader.load("low_fantasy")
        assert pack.inventory is not None
        assert isinstance(pack.inventory, InventoryConfig)

    def test_low_fantasy_currency_is_gold(self):
        """AC4: Low fantasy uses gold currency with copper/silver/gold denominations."""
        loader = GenrePackLoader(genre_packs_dir=LOW_FANTASY_DIR.parent)
        pack = loader.load("low_fantasy")
        assert pack.inventory.currency.name == "gold"
        assert "copper" in pack.inventory.currency.denominations
        assert "silver" in pack.inventory.currency.denominations
        assert "gold" in pack.inventory.currency.denominations

    def test_low_fantasy_has_item_catalog(self):
        """AC4: Low fantasy has a non-empty item catalog."""
        loader = GenrePackLoader(genre_packs_dir=LOW_FANTASY_DIR.parent)
        pack = loader.load("low_fantasy")
        assert len(pack.inventory.item_catalog) > 0

    def test_low_fantasy_catalog_items_have_required_fields(self):
        """AC4: Each catalog item has all required fields populated."""
        loader = GenrePackLoader(genre_packs_dir=LOW_FANTASY_DIR.parent)
        pack = loader.load("low_fantasy")
        for entry in pack.inventory.item_catalog:
            assert entry.id, f"Item missing id: {entry}"
            assert entry.name, f"Item missing name: {entry.id}"
            assert entry.description, f"Item missing description: {entry.id}"
            assert entry.category, f"Item missing category: {entry.id}"

    def test_low_fantasy_has_starting_equipment(self):
        """AC4: Low fantasy defines starting equipment for at least some classes."""
        loader = GenrePackLoader(genre_packs_dir=LOW_FANTASY_DIR.parent)
        pack = loader.load("low_fantasy")
        assert len(pack.inventory.starting_equipment) > 0

    def test_low_fantasy_starting_equipment_references_valid(self):
        """AC4: All starting equipment item IDs exist in the catalog."""
        loader = GenrePackLoader(genre_packs_dir=LOW_FANTASY_DIR.parent)
        pack = loader.load("low_fantasy")
        catalog_ids = {e.id for e in pack.inventory.item_catalog}
        for class_name, item_ids in pack.inventory.starting_equipment.items():
            for item_id in item_ids:
                assert item_id in catalog_ids, (
                    f"Starting equipment for '{class_name}' references "
                    f"unknown item '{item_id}'"
                )

    def test_low_fantasy_has_philosophy(self):
        """AC4: Low fantasy defines inventory philosophy."""
        loader = GenrePackLoader(genre_packs_dir=LOW_FANTASY_DIR.parent)
        pack = loader.load("low_fantasy")
        assert pack.inventory.philosophy is not None
        assert pack.inventory.philosophy.carry_limit is not None
