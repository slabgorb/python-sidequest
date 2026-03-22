"""Overlay views for map, character sheet, and inventory (story 43-5)."""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from sidequest.game.item import Inventory, Item


# ---------------------------------------------------------------------------
# Base overlay mixin
# ---------------------------------------------------------------------------

class _OverlayBase(QWidget):
    """Shared overlay behaviour: popup flags, close button, Escape dismiss."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Popup)
        self.close_button = QPushButton("Close", self)
        self.close_button.clicked.connect(self.dismiss)

    def dismiss(self) -> None:
        self.hide()

    def keyPressEvent(self, event: Any) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()
        else:
            super().keyPressEvent(event)


# ---------------------------------------------------------------------------
# MapView (AC1)
# ---------------------------------------------------------------------------

class MapView(_OverlayBase):
    """Displays an area map with fog-of-war and points of interest."""

    def __init__(self, map_data: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data = map_data
        self._grid = self._apply_fog()

    def region_name(self) -> str:
        return self._data.get("region_name", "")

    def rendered_grid(self) -> list[list[str]]:
        return self._grid

    def _apply_fog(self) -> list[list[str]]:
        raw = self._data.get("grid", [])
        fog = self._data.get("fog_mask", [])
        result: list[list[str]] = []
        for r, row in enumerate(raw):
            out_row: list[str] = []
            for c, cell in enumerate(row):
                revealed = fog[r][c] if r < len(fog) and c < len(fog[r]) else False
                out_row.append(cell if revealed else "?")
            result.append(out_row)
        return result

    def visible_points_of_interest(self) -> list[str]:
        return [
            p["name"]
            for p in self._data.get("points_of_interest", [])
            if p.get("discovered", False)
        ]

    def legend(self) -> dict[str, str]:
        return dict(self._data.get("legend", {}))


# ---------------------------------------------------------------------------
# CharacterSheetView (AC2)
# ---------------------------------------------------------------------------

class CharacterSheetView(_OverlayBase):
    """Displays character stats, abilities, statuses, and affinities."""

    def __init__(self, character: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._char = character

    def displayed_name(self) -> str:
        return self._char.name

    def displayed_class(self) -> str:
        return self._char.char_class

    def displayed_race(self) -> str:
        return self._char.race

    def displayed_level(self) -> int:
        return self._char.level

    def displayed_hp(self) -> tuple[int, int]:
        return (self._char.hp, self._char.max_hp)

    def displayed_ac(self) -> int:
        return self._char.ac

    def displayed_abilities(self) -> list[str]:
        return list(self._char.known_abilities)

    def displayed_statuses(self) -> list[str]:
        return list(self._char.statuses)

    def displayed_affinities(self) -> list[tuple[str, int, int]]:
        if self._char.progression is None:
            return []
        return [
            (a.name, a.tier, a.progress)
            for a in self._char.progression.affinities
        ]


# ---------------------------------------------------------------------------
# InventoryView (AC3)
# ---------------------------------------------------------------------------

class InventoryView(_OverlayBase):
    """Displays equipped items, backpack, gold, and item details with pagination."""

    def __init__(
        self,
        inventory: Inventory,
        parent: QWidget | None = None,
        page_size: int = 20,
    ) -> None:
        super().__init__(parent)
        self._inv = inventory
        self._page_size = page_size
        self._page = 1

    def equipped_items(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for item in self._inv.items:
            if "equipped" in item.tags:
                slot = ""
                for tag in item.tags:
                    if tag != "equipped":
                        slot = tag
                        break
                result.append({"name": item.name, "slot": slot})
        return result

    def backpack_items(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for item in self._inv.items:
            if "equipped" not in item.tags:
                result.append({"name": item.name})
        for s in self._inv.unstructured:
            result.append({"name": s})
        return result

    def displayed_gold(self) -> int:
        return self._inv.gold

    def item_details(self, name: str) -> dict[str, Any]:
        item = self._inv.find_by_name(name)
        if item is None:
            return {}
        return {
            "description": item.description,
            "category": item.category.value,
            "rarity": item.rarity.value,
            "value": item.value,
        }

    # -- Pagination --

    def _all_items(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for item in self._inv.items:
            items.append({"name": item.name})
        for s in self._inv.unstructured:
            items.append({"name": s})
        return items

    def total_pages(self) -> int:
        total = len(self._all_items())
        return max(1, math.ceil(total / self._page_size))

    def current_page(self) -> int:
        return self._page

    def current_page_items(self) -> list[dict[str, Any]]:
        all_items = self._all_items()
        start = (self._page - 1) * self._page_size
        return all_items[start : start + self._page_size]

    def next_page(self) -> None:
        if self._page < self.total_pages():
            self._page += 1

    def prev_page(self) -> None:
        if self._page > 1:
            self._page -= 1
