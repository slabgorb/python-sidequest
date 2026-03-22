"""Tests for map, character sheet, and inventory overlay views (story 43-5).

RED phase — these tests define the acceptance criteria for:
  AC1: MapView displays area data with fog-of-war
  AC2: CharacterSheetView displays player character stats
  AC3: InventoryView displays player's items
  AC4: Views integrated with GameMessage protocol
  AC5: Views are overlay panels with clean UX
"""

import pytest
from unittest.mock import MagicMock

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from sidequest.game.character import Character, ProgressionState, AffinityState
from sidequest.game.item import Inventory, Item, ItemCategory, ItemRarity
from sidequest.game.state import GameState
from sidequest.server.protocol import MessageType, GameMessage


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def qapp():
    """Ensure a QApplication exists for widget tests."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture()
def sample_character() -> Character:
    """A character with stats, abilities, statuses, and inventory."""
    inv = Inventory(
        items=[
            Item(
                name="Iron Helm",
                description="A sturdy iron helmet.",
                category=ItemCategory.ARMOR,
                value=25,
                weight=3.0,
                rarity=ItemRarity.COMMON,
                power_level=2,
                tags=["equipped", "head"],
            ),
            Item(
                name="Longsword",
                description="A well-balanced blade.",
                category=ItemCategory.WEAPON,
                value=50,
                weight=4.0,
                rarity=ItemRarity.UNCOMMON,
                power_level=3,
                tags=["equipped", "hands"],
            ),
            Item(
                name="Health Potion",
                description="Restores 20 HP.",
                category=ItemCategory.CONSUMABLE,
                value=10,
                weight=0.5,
                rarity=ItemRarity.COMMON,
                power_level=0,
            ),
        ],
        unstructured=["torch", "rope (50ft)"],
        gold=120,
    )
    return Character(
        name="Aldric",
        char_class="Warrior",
        race="Human",
        level=3,
        hp=28,
        max_hp=30,
        ac=15,
        description="A scarred veteran of the border wars.",
        statuses=["Blessed", "Fatigued"],
        known_abilities=["Shield Wall", "Cleave", "Second Wind"],
        inventory=inv,
        progression=ProgressionState(
            affinities=[
                AffinityState(name="Warfare", tier=2, progress=5),
                AffinityState(name="Leadership", tier=1, progress=2),
            ],
            milestones=["combat:first_blood", "social:rally_troops"],
            milestone_count=2,
        ),
    )


@pytest.fixture()
def sample_game_state(sample_character: Character) -> GameState:
    return GameState(
        genre_slug="low_fantasy",
        characters=[sample_character],
        location="The Rusty Tankard",
        current_region="heartlands",
        discovered_regions=["heartlands", "northern_marches"],
    )


@pytest.fixture()
def sample_map_data() -> dict:
    """Map payload as sent in a MAP_UPDATE GameMessage."""
    return {
        "region_id": "heartlands",
        "region_name": "The Heartlands",
        "grid": [
            [".", ".", "#", ".", "."],
            [".", "T", ".", ".", "#"],
            ["#", ".", "P", ".", "."],
            [".", ".", ".", "#", "."],
            [".", "#", ".", ".", "."],
        ],
        "legend": {"P": "Player", "T": "Town", "#": "Mountain", ".": "Plains"},
        "fog_mask": [
            [True, True, False, False, False],
            [True, True, True, False, False],
            [False, True, True, True, False],
            [False, False, True, True, False],
            [False, False, False, False, False],
        ],
        "points_of_interest": [
            {"name": "Millhaven", "x": 1, "y": 1, "discovered": True},
            {"name": "Dragon's Tooth Peak", "x": 2, "y": 0, "discovered": False},
        ],
    }


# ===========================================================================
# AC1: Map view displays area data
# ===========================================================================


class TestMapView:
    """AC1: MapView overlay displays area map with fog-of-war."""

    def test_map_view_import(self):
        """MapView widget can be imported from client views module."""
        from sidequest.client.views import MapView

    def test_map_view_creates_from_map_data(self, qapp, sample_map_data):
        """MapView instantiates with map_data dict."""
        from sidequest.client.views import MapView

        view = MapView(map_data=sample_map_data)
        assert view is not None

    def test_map_view_displays_region_name(self, qapp, sample_map_data):
        """MapView shows the region name as a title."""
        from sidequest.client.views import MapView

        view = MapView(map_data=sample_map_data)
        assert view.region_name() == "The Heartlands"

    def test_map_view_renders_grid(self, qapp, sample_map_data):
        """MapView renders the grid cells."""
        from sidequest.client.views import MapView

        view = MapView(map_data=sample_map_data)
        grid = view.rendered_grid()
        assert len(grid) == 5
        assert len(grid[0]) == 5

    def test_map_view_fog_of_war_hides_cells(self, qapp, sample_map_data):
        """Cells outside the fog mask are hidden/obscured."""
        from sidequest.client.views import MapView

        view = MapView(map_data=sample_map_data)
        grid = view.rendered_grid()
        # fog_mask[0][0] is True (revealed), fog_mask[0][2] is False (hidden)
        assert grid[0][0] != "?"  # revealed
        assert grid[0][2] == "?"  # hidden by fog

    def test_map_view_shows_discovered_poi(self, qapp, sample_map_data):
        """Discovered points of interest are listed."""
        from sidequest.client.views import MapView

        view = MapView(map_data=sample_map_data)
        poi_names = view.visible_points_of_interest()
        assert "Millhaven" in poi_names
        assert "Dragon's Tooth Peak" not in poi_names

    def test_map_view_dismiss_on_close(self, qapp, sample_map_data):
        """MapView has a close method that hides/removes the overlay."""
        from sidequest.client.views import MapView

        view = MapView(map_data=sample_map_data)
        view.show()
        view.dismiss()
        assert not view.isVisible()

    def test_map_view_dismiss_on_escape(self, qapp, sample_map_data):
        """Pressing Escape dismisses the MapView."""
        from PySide6.QtTest import QTest
        from sidequest.client.views import MapView

        view = MapView(map_data=sample_map_data)
        view.show()
        QTest.keyPress(view, Qt.Key.Key_Escape)
        assert not view.isVisible()

    def test_map_view_legend_accessible(self, qapp, sample_map_data):
        """MapView exposes the legend for display."""
        from sidequest.client.views import MapView

        view = MapView(map_data=sample_map_data)
        legend = view.legend()
        assert legend["P"] == "Player"
        assert legend["#"] == "Mountain"


# ===========================================================================
# AC2: Character sheet view displays player character stats
# ===========================================================================


class TestCharacterSheetView:
    """AC2: CharacterSheetView shows stats, abilities, effects."""

    def test_sheet_view_import(self):
        """CharacterSheetView can be imported."""
        from sidequest.client.views import CharacterSheetView

    def test_sheet_view_creates_from_character(self, qapp, sample_character):
        """CharacterSheetView instantiates with a Character."""
        from sidequest.client.views import CharacterSheetView

        view = CharacterSheetView(character=sample_character)
        assert view is not None

    def test_sheet_shows_name_and_class(self, qapp, sample_character):
        """Sheet displays character name, class, race."""
        from sidequest.client.views import CharacterSheetView

        view = CharacterSheetView(character=sample_character)
        assert view.displayed_name() == "Aldric"
        assert view.displayed_class() == "Warrior"
        assert view.displayed_race() == "Human"

    def test_sheet_shows_level(self, qapp, sample_character):
        """Sheet displays character level."""
        from sidequest.client.views import CharacterSheetView

        view = CharacterSheetView(character=sample_character)
        assert view.displayed_level() == 3

    def test_sheet_shows_hp(self, qapp, sample_character):
        """Sheet displays current and max HP."""
        from sidequest.client.views import CharacterSheetView

        view = CharacterSheetView(character=sample_character)
        assert view.displayed_hp() == (28, 30)

    def test_sheet_shows_ac(self, qapp, sample_character):
        """Sheet displays armor class."""
        from sidequest.client.views import CharacterSheetView

        view = CharacterSheetView(character=sample_character)
        assert view.displayed_ac() == 15

    def test_sheet_shows_abilities(self, qapp, sample_character):
        """Sheet lists known abilities."""
        from sidequest.client.views import CharacterSheetView

        view = CharacterSheetView(character=sample_character)
        abilities = view.displayed_abilities()
        assert "Shield Wall" in abilities
        assert "Cleave" in abilities
        assert "Second Wind" in abilities

    def test_sheet_shows_status_effects(self, qapp, sample_character):
        """Sheet lists active status effects."""
        from sidequest.client.views import CharacterSheetView

        view = CharacterSheetView(character=sample_character)
        statuses = view.displayed_statuses()
        assert "Blessed" in statuses
        assert "Fatigued" in statuses

    def test_sheet_shows_affinities(self, qapp, sample_character):
        """Sheet displays affinity tiers and progress."""
        from sidequest.client.views import CharacterSheetView

        view = CharacterSheetView(character=sample_character)
        affinities = view.displayed_affinities()
        # Returns list of (name, tier, progress) tuples
        warfare = next(a for a in affinities if a[0] == "Warfare")
        assert warfare == ("Warfare", 2, 5)

    def test_sheet_dismiss_on_close(self, qapp, sample_character):
        """CharacterSheetView dismisses on close."""
        from sidequest.client.views import CharacterSheetView

        view = CharacterSheetView(character=sample_character)
        view.show()
        view.dismiss()
        assert not view.isVisible()

    def test_sheet_dismiss_on_escape(self, qapp, sample_character):
        """Pressing Escape dismisses the sheet."""
        from PySide6.QtTest import QTest
        from sidequest.client.views import CharacterSheetView

        view = CharacterSheetView(character=sample_character)
        view.show()
        QTest.keyPress(view, Qt.Key.Key_Escape)
        assert not view.isVisible()


# ===========================================================================
# AC3: Inventory view displays player's items
# ===========================================================================


class TestInventoryView:
    """AC3: InventoryView shows equipped items, backpack, details."""

    def test_inventory_view_import(self):
        """InventoryView can be imported."""
        from sidequest.client.views import InventoryView

    def test_inventory_view_creates_from_inventory(self, qapp, sample_character):
        """InventoryView instantiates with an Inventory."""
        from sidequest.client.views import InventoryView

        view = InventoryView(inventory=sample_character.inventory)
        assert view is not None

    def test_inventory_shows_equipped_items(self, qapp, sample_character):
        """Equipped items (tagged 'equipped') are listed in equipped section."""
        from sidequest.client.views import InventoryView

        view = InventoryView(inventory=sample_character.inventory)
        equipped = view.equipped_items()
        equipped_names = [e["name"] for e in equipped]
        assert "Iron Helm" in equipped_names
        assert "Longsword" in equipped_names
        # Consumable is not equipped
        assert "Health Potion" not in equipped_names

    def test_inventory_shows_equipped_slots(self, qapp, sample_character):
        """Equipped items show their slot (from tags)."""
        from sidequest.client.views import InventoryView

        view = InventoryView(inventory=sample_character.inventory)
        equipped = view.equipped_items()
        helm = next(e for e in equipped if e["name"] == "Iron Helm")
        assert helm["slot"] == "head"

    def test_inventory_shows_backpack_items(self, qapp, sample_character):
        """Non-equipped structured items and unstructured items in backpack."""
        from sidequest.client.views import InventoryView

        view = InventoryView(inventory=sample_character.inventory)
        backpack = view.backpack_items()
        backpack_names = [b["name"] for b in backpack]
        assert "Health Potion" in backpack_names
        assert "torch" in backpack_names
        assert "rope (50ft)" in backpack_names

    def test_inventory_shows_gold(self, qapp, sample_character):
        """Inventory displays gold amount."""
        from sidequest.client.views import InventoryView

        view = InventoryView(inventory=sample_character.inventory)
        assert view.displayed_gold() == 120

    def test_inventory_item_details(self, qapp, sample_character):
        """Selecting an item shows its description and stats."""
        from sidequest.client.views import InventoryView

        view = InventoryView(inventory=sample_character.inventory)
        details = view.item_details("Longsword")
        assert details["description"] == "A well-balanced blade."
        assert details["category"] == "weapon"
        assert details["rarity"] == "uncommon"
        assert details["value"] == 50

    def test_inventory_pagination_for_large_lists(self, qapp):
        """Large inventories support pagination."""
        from sidequest.client.views import InventoryView

        items = [
            Item(name=f"Item {i}", category=ItemCategory.MISC)
            for i in range(50)
        ]
        inv = Inventory(items=items)
        view = InventoryView(inventory=inv, page_size=10)
        assert view.total_pages() == 5
        assert view.current_page() == 1
        page_items = view.current_page_items()
        assert len(page_items) == 10

    def test_inventory_pagination_navigate(self, qapp):
        """Can navigate between pages."""
        from sidequest.client.views import InventoryView

        items = [
            Item(name=f"Item {i}", category=ItemCategory.MISC)
            for i in range(25)
        ]
        inv = Inventory(items=items)
        view = InventoryView(inventory=inv, page_size=10)
        view.next_page()
        assert view.current_page() == 2
        view.next_page()
        assert view.current_page() == 3
        # Can't go past last page
        view.next_page()
        assert view.current_page() == 3
        view.prev_page()
        assert view.current_page() == 2

    def test_inventory_dismiss_on_close(self, qapp, sample_character):
        """InventoryView dismisses on close."""
        from sidequest.client.views import InventoryView

        view = InventoryView(inventory=sample_character.inventory)
        view.show()
        view.dismiss()
        assert not view.isVisible()

    def test_inventory_dismiss_on_escape(self, qapp, sample_character):
        """Pressing Escape dismisses the inventory."""
        from PySide6.QtTest import QTest
        from sidequest.client.views import InventoryView

        view = InventoryView(inventory=sample_character.inventory)
        view.show()
        QTest.keyPress(view, Qt.Key.Key_Escape)
        assert not view.isVisible()


# ===========================================================================
# AC4: Views integrated with GameMessage protocol
# ===========================================================================


class TestGameMessageIntegration:
    """AC4: Views triggered by GameMessage types."""

    def test_map_update_message_type_exists(self):
        """MessageType.MAP_UPDATE exists in the protocol."""
        assert hasattr(MessageType, "MAP_UPDATE")

    def test_character_sheet_message_type_exists(self):
        """MessageType.CHARACTER_SHEET exists in the protocol."""
        assert hasattr(MessageType, "CHARACTER_SHEET")

    def test_inventory_message_type_exists(self):
        """MessageType.INVENTORY exists in the protocol."""
        assert hasattr(MessageType, "INVENTORY")

    def test_map_update_message_round_trips(self, sample_map_data):
        """MAP_UPDATE GameMessage serializes and preserves payload."""
        msg = GameMessage(type=MessageType.MAP_UPDATE, payload=sample_map_data)
        d = msg.to_dict()
        assert d["type"] == "MAP_UPDATE"
        assert d["payload"]["region_name"] == "The Heartlands"

    def test_character_sheet_message_from_character(self, sample_character):
        """CHARACTER_SHEET message carries character data."""
        payload = {
            "name": sample_character.name,
            "char_class": sample_character.char_class,
            "level": sample_character.level,
            "hp": sample_character.hp,
            "max_hp": sample_character.max_hp,
            "ac": sample_character.ac,
            "abilities": sample_character.known_abilities,
            "statuses": sample_character.statuses,
        }
        msg = GameMessage(type=MessageType.CHARACTER_SHEET, payload=payload)
        d = msg.to_dict()
        assert d["type"] == "CHARACTER_SHEET"
        assert d["payload"]["name"] == "Aldric"

    def test_inventory_message_from_inventory(self, sample_character):
        """INVENTORY message carries inventory data."""
        inv = sample_character.inventory
        payload = {
            "items": [item.model_dump() for item in inv.items],
            "unstructured": inv.unstructured,
            "gold": inv.gold,
        }
        msg = GameMessage(type=MessageType.INVENTORY, payload=payload)
        d = msg.to_dict()
        assert d["type"] == "INVENTORY"
        assert d["payload"]["gold"] == 120


# ===========================================================================
# AC5: Overlay panel behavior
# ===========================================================================


class TestOverlayBehavior:
    """AC5: All views are overlay panels with consistent UX."""

    def test_map_view_is_overlay(self, qapp, sample_map_data):
        """MapView has overlay window flags."""
        from sidequest.client.views import MapView

        view = MapView(map_data=sample_map_data)
        # Should be a popup/tool window or have frameless hint
        flags = view.windowFlags()
        assert flags & Qt.WindowType.Popup or flags & Qt.WindowType.Tool or flags & Qt.WindowType.FramelessWindowHint

    def test_sheet_view_is_overlay(self, qapp, sample_character):
        """CharacterSheetView has overlay window flags."""
        from sidequest.client.views import CharacterSheetView

        view = CharacterSheetView(character=sample_character)
        flags = view.windowFlags()
        assert flags & Qt.WindowType.Popup or flags & Qt.WindowType.Tool or flags & Qt.WindowType.FramelessWindowHint

    def test_inventory_view_is_overlay(self, qapp, sample_character):
        """InventoryView has overlay window flags."""
        from sidequest.client.views import InventoryView

        view = InventoryView(inventory=sample_character.inventory)
        flags = view.windowFlags()
        assert flags & Qt.WindowType.Popup or flags & Qt.WindowType.Tool or flags & Qt.WindowType.FramelessWindowHint

    def test_all_views_have_close_button(self, qapp, sample_map_data, sample_character):
        """All overlay views have a close button widget."""
        from sidequest.client.views import MapView, CharacterSheetView, InventoryView

        map_view = MapView(map_data=sample_map_data)
        sheet_view = CharacterSheetView(character=sample_character)
        inv_view = InventoryView(inventory=sample_character.inventory)

        assert map_view.close_button is not None
        assert sheet_view.close_button is not None
        assert inv_view.close_button is not None

    def test_close_button_dismisses_view(self, qapp, sample_map_data):
        """Clicking close button dismisses the overlay."""
        from sidequest.client.views import MapView

        view = MapView(map_data=sample_map_data)
        view.show()
        view.close_button.click()
        assert not view.isVisible()
