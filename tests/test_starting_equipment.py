"""Tests for starting equipment from character creation.

Story 17-6: Starting equipment from character creation
TDD RED — all tests should fail until implementation exists.

CharacterBuilder.build() currently produces a Character with an empty Inventory.
This story integrates the genre pack's starting_equipment table (from 17-3)
so characters receive class-appropriate gear on creation.

Acceptance criteria:
  AC1: CharacterBuilder.build() grants starting equipment based on char_class
  AC2: Starting equipment items are resolved from the item catalog as structured Items
  AC3: Unresolved item IDs fall back to unstructured strings
  AC4: Characters with no matching class in starting_equipment get empty inventory
  AC5: mechanical_effects can include equipment_hints for scene-specific items
  AC6: Starting gold from genre config is applied
  AC7: Backward compat: build() without inventory config produces empty inventory
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.character_builder import (
    BuilderState,
    CharacterBuilder,
)
from sidequest.game.item import Inventory, Item, ItemCategory, ItemRarity
from sidequest.genre.models import (
    CharCreationChoice,
    CharCreationScene,
    CurrencyConfig,
    GenrePack,
    InventoryConfig,
    InventoryPhilosophy,
    ItemCatalogEntry,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_catalog() -> InventoryConfig:
    """Inventory config with items and starting equipment tables."""
    return InventoryConfig(
        currency=CurrencyConfig(name="gold", denominations=["copper", "silver", "gold"]),
        item_catalog=[
            ItemCatalogEntry(
                id="iron_sword",
                name="Iron Sword",
                description="A sturdy iron blade",
                category="weapon",
                value=15,
                weight=3.0,
                rarity="common",
                power_level=2,
                tags=["melee", "blade"],
                lore="Standard-issue for militia",
                narrative_weight=0.2,
            ),
            ItemCatalogEntry(
                id="leather_armor",
                name="Leather Armor",
                description="Hardened leather vest",
                category="armor",
                value=10,
                weight=5.0,
                rarity="common",
                power_level=1,
                tags=["light_armor"],
                lore="Well-worn but serviceable",
                narrative_weight=0.1,
            ),
            ItemCatalogEntry(
                id="oak_staff",
                name="Oak Staff",
                description="A gnarled oak walking staff",
                category="weapon",
                value=5,
                weight=2.0,
                rarity="common",
                power_level=1,
                tags=["melee", "staff"],
                lore="Cut from a lightning-struck tree",
                narrative_weight=0.15,
            ),
            ItemCatalogEntry(
                id="spellbook_basic",
                name="Basic Spellbook",
                description="A leather-bound book of cantrips",
                category="tool",
                value=25,
                weight=1.5,
                rarity="uncommon",
                power_level=0,
                tags=["magic", "book"],
                lore="Contains three known cantrips",
                narrative_weight=0.4,
            ),
            ItemCatalogEntry(
                id="healing_potion",
                name="Healing Potion",
                description="A small red vial",
                category="consumable",
                value=20,
                weight=0.3,
                rarity="common",
                power_level=0,
                tags=["healing"],
                lore="Brewed by the hedge witches",
                narrative_weight=0.05,
            ),
        ],
        starting_equipment={
            "Fighter": ["iron_sword", "leather_armor"],
            "Wizard": ["oak_staff", "spellbook_basic"],
            "Cleric": ["oak_staff", "healing_potion"],
            "Ranger": ["iron_sword"],
        },
        philosophy=InventoryPhilosophy(carry_limit=30),
    )


def _make_genre_pack(inventory: InventoryConfig | None = None) -> GenrePack:
    """Create a genre pack with optional inventory config and one scene."""
    return GenrePack(
        meta=PackMeta(name="Test", version="1.0.0", description="Test pack"),
        lore=Lore(world_name="Testlandia"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        char_creation=[
            CharCreationScene(
                id="crucible",
                title="What Forged You?",
                narration="Choose your path.",
                choices=[
                    CharCreationChoice(
                        label="The Blade",
                        description="Fighter path",
                        mechanical_effects={"class_hint": "Fighter"},
                    ),
                    CharCreationChoice(
                        label="The Shadow",
                        description="Rogue path",
                        mechanical_effects={"class_hint": "Rogue"},
                    ),
                    CharCreationChoice(
                        label="The Vigil",
                        description="Cleric path",
                        mechanical_effects={"class_hint": "Cleric"},
                    ),
                ],
                allows_freeform=True,
            ),
        ],
        inventory=inventory,
    )


def _build_character(
    genre_pack: GenrePack,
    choice_index: int = 0,
    name: str = "Thorin",
) -> Character:
    """Drive the builder through one scene and build a character."""
    builder = CharacterBuilder(genre_pack)
    builder.start()
    builder.apply_choice(choice_index)
    builder.set_name(name)
    return builder.build()


# ---------------------------------------------------------------------------
# AC1: build() grants starting equipment based on char_class
# ---------------------------------------------------------------------------


class TestStartingEquipmentByClass:
    """CharacterBuilder.build() grants equipment matching the character's class."""

    def test_fighter_gets_starting_equipment(self):
        pack = _make_genre_pack(inventory=_make_catalog())
        char = _build_character(pack, choice_index=0, name="Thorin")  # Fighter
        assert char.char_class == "Fighter"
        assert len(char.inventory) > 0

    def test_fighter_gets_correct_items(self):
        pack = _make_genre_pack(inventory=_make_catalog())
        char = _build_character(pack, choice_index=0, name="Thorin")
        assert "Iron Sword" in char.inventory
        assert "Leather Armor" in char.inventory

    def test_cleric_gets_different_equipment(self):
        pack = _make_genre_pack(inventory=_make_catalog())
        char = _build_character(pack, choice_index=2, name="Sister Agatha")  # Cleric
        assert char.char_class == "Cleric"
        assert "Oak Staff" in char.inventory
        assert "Healing Potion" in char.inventory

    def test_different_classes_get_different_gear(self):
        pack = _make_genre_pack(inventory=_make_catalog())
        fighter = _build_character(pack, choice_index=0, name="Thorin")
        cleric = _build_character(pack, choice_index=2, name="Agatha")
        # Fighter should NOT have cleric items
        assert "Healing Potion" not in fighter.inventory
        # Cleric should NOT have fighter items
        assert "Iron Sword" not in cleric.inventory


# ---------------------------------------------------------------------------
# AC2: Starting equipment resolved as structured Items
# ---------------------------------------------------------------------------


class TestStructuredItemResolution:
    """Starting equipment items are structured Items from the catalog."""

    def test_starting_items_are_structured(self):
        pack = _make_genre_pack(inventory=_make_catalog())
        char = _build_character(pack, choice_index=0, name="Thorin")
        # Items should be in the structured items list, not unstructured
        assert len(char.inventory.items) >= 2

    def test_starting_items_have_full_metadata(self):
        pack = _make_genre_pack(inventory=_make_catalog())
        char = _build_character(pack, choice_index=0, name="Thorin")
        sword = char.inventory.find_by_name("Iron Sword")
        assert sword is not None
        assert isinstance(sword, Item)
        assert sword.category == ItemCategory.WEAPON
        assert sword.value == 15
        assert sword.weight == 3.0
        assert sword.rarity == ItemRarity.COMMON

    def test_starting_items_findable_by_tag(self):
        pack = _make_genre_pack(inventory=_make_catalog())
        char = _build_character(pack, choice_index=0, name="Thorin")
        blades = char.inventory.find_by_tag("blade")
        assert len(blades) >= 1


# ---------------------------------------------------------------------------
# AC3: Unresolved item IDs fall back to unstructured
# ---------------------------------------------------------------------------


class TestUnresolvedItemFallback:
    """Item IDs not in the catalog become unstructured strings."""

    def test_unknown_item_id_becomes_unstructured(self):
        catalog = _make_catalog()
        # Add an unresolvable ID to fighter's starting equipment
        catalog.starting_equipment["Fighter"].append("mysterious_amulet")
        pack = _make_genre_pack(inventory=catalog)
        char = _build_character(pack, choice_index=0, name="Thorin")
        assert "mysterious_amulet" in char.inventory.unstructured


# ---------------------------------------------------------------------------
# AC4: No matching class → empty starting inventory
# ---------------------------------------------------------------------------


class TestNoMatchingClass:
    """Characters whose class isn't in starting_equipment get nothing."""

    def test_rogue_not_in_starting_equipment(self):
        """Rogue has no starting_equipment entry in our catalog → empty."""
        catalog = _make_catalog()
        # Remove Ranger (only Fighter, Wizard, Cleric have entries)
        # Rogue is not in starting_equipment at all
        pack = _make_genre_pack(inventory=catalog)
        char = _build_character(pack, choice_index=1, name="Vex")  # Rogue
        assert char.char_class == "Rogue"
        # Should have empty inventory (Rogue not in starting_equipment)
        assert len(char.inventory.items) == 0

    def test_default_class_with_no_starting_equipment(self):
        """Default class (Fighter) with no inventory config → empty."""
        pack = _make_genre_pack(inventory=None)
        char = _build_character(pack, choice_index=0, name="Thorin")
        assert len(char.inventory) == 0


# ---------------------------------------------------------------------------
# AC5: mechanical_effects can include equipment_hints
# ---------------------------------------------------------------------------


class TestMechanicalEffectsEquipment:
    """Scene choices can grant extra items via mechanical_effects."""

    def test_equipment_hint_from_scene_choice(self):
        """A scene choice with equipment_hints grants items."""
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            char_creation=[
                CharCreationScene(
                    id="origin",
                    title="Origins",
                    narration="Where from?",
                    choices=[
                        CharCreationChoice(
                            label="The Hearthlands",
                            description="Farming origin",
                            mechanical_effects={
                                "race_hint": "Human",
                                "equipment_hints": ["pitchfork", "sack of grain"],
                            },
                        ),
                    ],
                    allows_freeform=True,
                ),
            ],
            inventory=_make_catalog(),
        )
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        builder.set_name("Farmer Tom")
        char = builder.build()

        # Equipment hints from scene choice should appear in inventory
        assert "pitchfork" in char.inventory
        assert "sack of grain" in char.inventory

    def test_equipment_hints_combined_with_starting_equipment(self):
        """Scene equipment_hints are added alongside class starting equipment."""
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            char_creation=[
                CharCreationScene(
                    id="crucible",
                    title="Forging",
                    narration="Choose path.",
                    choices=[
                        CharCreationChoice(
                            label="The Blade",
                            description="Fighter",
                            mechanical_effects={
                                "class_hint": "Fighter",
                                "equipment_hints": ["family crest medallion"],
                            },
                        ),
                    ],
                    allows_freeform=True,
                ),
            ],
            inventory=_make_catalog(),
        )
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        builder.set_name("Thorin")
        char = builder.build()

        # Should have BOTH class starting equipment AND scene equipment
        assert "Iron Sword" in char.inventory  # from starting_equipment[Fighter]
        assert "family crest medallion" in char.inventory  # from equipment_hints

    def test_multiple_scenes_accumulate_equipment_hints(self):
        """Equipment hints from multiple scenes all contribute."""
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            char_creation=[
                CharCreationScene(
                    id="origin",
                    title="Origins",
                    narration="Scene 1.",
                    choices=[
                        CharCreationChoice(
                            label="Farm",
                            description="Farming",
                            mechanical_effects={
                                "class_hint": "Fighter",
                                "equipment_hints": ["heirloom ring"],
                            },
                        ),
                    ],
                ),
                CharCreationScene(
                    id="companion",
                    title="Companion",
                    narration="Scene 2.",
                    choices=[
                        CharCreationChoice(
                            label="A Gift",
                            description="A companion's gift",
                            mechanical_effects={
                                "equipment_hints": ["lucky coin"],
                            },
                        ),
                    ],
                ),
            ],
            inventory=_make_catalog(),
        )
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)  # Scene 1: Fighter + heirloom ring
        builder.apply_choice(0)  # Scene 2: lucky coin
        builder.set_name("Thorin")
        char = builder.build()

        assert "heirloom ring" in char.inventory
        assert "lucky coin" in char.inventory


# ---------------------------------------------------------------------------
# AC6: Starting gold from genre config
# ---------------------------------------------------------------------------


class TestStartingGold:
    """Characters receive starting gold from the inventory config."""

    def test_starting_gold_applied(self):
        catalog = _make_catalog()
        catalog.starting_gold = {"Fighter": 50, "Wizard": 30}
        pack = _make_genre_pack(inventory=catalog)
        char = _build_character(pack, choice_index=0, name="Thorin")
        assert char.inventory.gold == 50

    def test_starting_gold_varies_by_class(self):
        catalog = _make_catalog()
        catalog.starting_gold = {"Fighter": 50, "Cleric": 25}
        pack = _make_genre_pack(inventory=catalog)
        fighter = _build_character(pack, choice_index=0, name="Thorin")
        cleric = _build_character(pack, choice_index=2, name="Agatha")
        assert fighter.inventory.gold == 50
        assert cleric.inventory.gold == 25

    def test_no_starting_gold_entry_defaults_zero(self):
        catalog = _make_catalog()
        catalog.starting_gold = {"Fighter": 50}
        pack = _make_genre_pack(inventory=catalog)
        # Rogue not in starting_gold
        char = _build_character(pack, choice_index=1, name="Vex")
        assert char.inventory.gold == 0


# ---------------------------------------------------------------------------
# AC7: Backward compatibility
# ---------------------------------------------------------------------------


class TestBackwardCompatibility:
    """Existing behavior preserved when no inventory config exists."""

    def test_build_without_inventory_config(self):
        """Genre pack without inventory → character has empty inventory."""
        pack = _make_genre_pack(inventory=None)
        char = _build_character(pack, choice_index=0, name="Thorin")
        assert isinstance(char.inventory, Inventory)
        assert len(char.inventory) == 0
        assert char.inventory.gold == 0

    def test_build_preserves_existing_character_fields(self):
        """Adding starting equipment doesn't break name/class/race/backstory."""
        pack = _make_genre_pack(inventory=_make_catalog())
        char = _build_character(pack, choice_index=0, name="Thorin")
        assert char.name == "Thorin"
        assert char.char_class == "Fighter"

    def test_builder_state_serialization_with_equipment(self):
        """to_dict/from_dict round-trip preserves equipment_hints."""
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            char_creation=[
                CharCreationScene(
                    id="origin",
                    title="Origins",
                    narration="Choose.",
                    choices=[
                        CharCreationChoice(
                            label="Farm",
                            description="Farming",
                            mechanical_effects={
                                "class_hint": "Fighter",
                                "equipment_hints": ["family sword"],
                            },
                        ),
                    ],
                ),
            ],
            inventory=_make_catalog(),
        )
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        builder.set_name("Thorin")

        # Serialize and restore
        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, pack)
        char = restored.build()

        assert char.name == "Thorin"
        assert "family sword" in char.inventory


# ---------------------------------------------------------------------------
# RED: Case-insensitive class matching for starting_equipment
# ---------------------------------------------------------------------------


class TestCaseInsensitiveClassMatching:
    """starting_equipment keys in YAML use lowercase (fighter, wizard),
    but char_class uses title case (Fighter, Wizard). Lookup must be
    case-insensitive to match correctly."""

    def test_lowercase_keys_match_titlecase_class(self):
        """Genre pack YAML uses lowercase class keys; builder uses title case."""
        catalog = _make_catalog()
        # Simulate real YAML: lowercase keys
        catalog.starting_equipment = {
            "fighter": ["iron_sword", "leather_armor"],
            "wizard": ["oak_staff", "spellbook_basic"],
        }
        pack = _make_genre_pack(inventory=catalog)
        char = _build_character(pack, choice_index=0, name="Thorin")  # Fighter
        assert char.char_class == "Fighter"
        # Should still get equipment despite case mismatch
        assert len(char.inventory.items) >= 2
        assert "Iron Sword" in char.inventory

    def test_lowercase_gold_keys_match_titlecase_class(self):
        """starting_gold keys may also be lowercase in YAML."""
        catalog = _make_catalog()
        catalog.starting_gold = {"fighter": 50, "wizard": 30}
        pack = _make_genre_pack(inventory=catalog)
        char = _build_character(pack, choice_index=0, name="Thorin")  # Fighter
        assert char.inventory.gold == 50


# ---------------------------------------------------------------------------
# RED: Real genre pack integration
# ---------------------------------------------------------------------------


class TestRealGenrePackIntegration:
    """Integration tests against the actual low_fantasy genre pack YAML.
    These validate that the wiring works end-to-end with real config data."""

    @pytest.fixture
    def low_fantasy_pack(self) -> GenrePack:
        from sidequest.genre.loader import GenrePackLoader
        return GenrePackLoader().load("low_fantasy")

    def test_fighter_gets_starting_equipment_from_yaml(self, low_fantasy_pack):
        """Fighter should get sword, armor, poultice from actual YAML config."""
        # Override scenes for test control (real scenes need LLM interpretation)
        low_fantasy_pack.char_creation = [
            CharCreationScene(
                id="crucible",
                title="What Forged You?",
                narration="Choose.",
                choices=[
                    CharCreationChoice(
                        label="The Blade",
                        description="Fighter path",
                        mechanical_effects={"class_hint": "Fighter"},
                    ),
                ],
            ),
        ]
        char = _build_character(low_fantasy_pack, choice_index=0, name="Gareth")
        assert char.char_class == "Fighter"
        assert "Iron Sword" in char.inventory
        assert "Worn Leather Armor" in char.inventory
        assert "Healing Poultice" in char.inventory

    def test_wizard_gets_starting_equipment_from_yaml(self, low_fantasy_pack):
        """Wizard should get staff, spellbook, torch from actual YAML config."""
        low_fantasy_pack.char_creation = [
            CharCreationScene(
                id="crucible",
                title="What Forged You?",
                narration="Choose.",
                choices=[
                    CharCreationChoice(
                        label="The Arcane",
                        description="Wizard path",
                        mechanical_effects={"class_hint": "Wizard"},
                    ),
                ],
            ),
        ]
        char = _build_character(low_fantasy_pack, choice_index=0, name="Elara")
        assert char.char_class == "Wizard"
        assert "Oak Staff" in char.inventory
        assert "Apprentice Spellbook" in char.inventory
        assert "Torch" in char.inventory

    def test_rogue_gets_starting_equipment_from_yaml(self, low_fantasy_pack):
        """Rogue should get dagger, armor, rope from actual YAML config."""
        low_fantasy_pack.char_creation = [
            CharCreationScene(
                id="crucible",
                title="What Forged You?",
                narration="Choose.",
                choices=[
                    CharCreationChoice(
                        label="The Shadow",
                        description="Rogue path",
                        mechanical_effects={"class_hint": "Rogue"},
                    ),
                ],
            ),
        ]
        char = _build_character(low_fantasy_pack, choice_index=0, name="Vex")
        assert char.char_class == "Rogue"
        assert "Iron Dagger" in char.inventory
        assert "Worn Leather Armor" in char.inventory
        assert "Hemp Rope" in char.inventory

    def test_ranger_gets_starting_equipment_from_yaml(self, low_fantasy_pack):
        """Ranger should get sword, armor, rope, torch from actual YAML config."""
        low_fantasy_pack.char_creation = [
            CharCreationScene(
                id="crucible",
                title="What Forged You?",
                narration="Choose.",
                choices=[
                    CharCreationChoice(
                        label="The Wild",
                        description="Ranger path",
                        mechanical_effects={"class_hint": "Ranger"},
                    ),
                ],
            ),
        ]
        char = _build_character(low_fantasy_pack, choice_index=0, name="Hawk")
        assert char.char_class == "Ranger"
        assert "Iron Sword" in char.inventory
        assert "Worn Leather Armor" in char.inventory
        assert "Hemp Rope" in char.inventory
        assert "Torch" in char.inventory

    def test_yaml_starting_gold_defined_for_classes(self, low_fantasy_pack):
        """The YAML should define starting gold for at least the four main classes."""
        inv = low_fantasy_pack.inventory
        assert inv is not None
        for class_name in ["fighter", "wizard", "rogue", "ranger"]:
            assert class_name in inv.starting_gold, (
                f"starting_gold missing for {class_name} in inventory.yaml"
            )
