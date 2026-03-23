"""Item model and Inventory container for genre-configurable inventory."""

from __future__ import annotations

import uuid
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ItemCategory(str, Enum):
    """Item category — genre packs may extend via tags for finer classification."""

    WEAPON = "weapon"
    ARMOR = "armor"
    CONSUMABLE = "consumable"
    TOOL = "tool"
    TREASURE = "treasure"
    QUEST = "quest"
    MISC = "misc"


class ItemRarity(str, Enum):
    """Item rarity tier."""

    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    LEGENDARY = "legendary"


class Item(BaseModel):
    """A thin item model — narrative-first, not a stat engine.

    power_level (0-10) enables progression feel without encoding D&D mechanics.
    narrative_weight (0.0-1.0) signals narrator detail per SOUL.md "Diamonds and Coal".
    """

    model_config = ConfigDict(extra="allow")

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str = ""
    category: ItemCategory = ItemCategory.MISC
    value: int = 0
    weight: float = 0.0
    rarity: ItemRarity = ItemRarity.COMMON
    power_level: int = 0
    tags: list[str] = []
    lore: str = ""
    narrative_weight: float = 0.0

    @field_validator("id", mode="before")
    @classmethod
    def _auto_generate_id(cls, v: str) -> str:
        return v if v else str(uuid.uuid4())


class Inventory(BaseModel):
    """Container with structured items, bare strings, and currency.

    The dual representation enables the coal-to-diamond pattern:
    unstructured strings can be promoted to full Items when they
    become narratively significant.
    """

    model_config = ConfigDict(extra="allow")

    items: list[Item] = []
    unstructured: list[str] = []
    gold: int = 0

    def add_item(self, item: Item) -> None:
        self.items.append(item)

    def remove_item(self, name_or_id: str) -> Item | None:
        """Remove an item by name or id. Checks name first, then id."""
        for i, item in enumerate(self.items):
            if item.name == name_or_id:
                return self.items.pop(i)
        for i, item in enumerate(self.items):
            if item.id == name_or_id:
                return self.items.pop(i)
        return None

    def find_by_name(self, name: str) -> Item | None:
        for item in self.items:
            if item.name == name:
                return item
        return None

    def find_by_tag(self, tag: str) -> list[Item]:
        return [item for item in self.items if tag in item.tags]

    def items_by_category(self, category: ItemCategory) -> list[Item]:
        return [item for item in self.items if item.category == category]

    def total_weight(self) -> float:
        return sum(item.weight for item in self.items)

    def promote_unstructured(self, name: str, **kwargs: object) -> Item | None:
        """Promote a bare string to a full Item (coal-to-diamond).

        Removes the first matching string from unstructured and creates
        a structured Item with the given kwargs.
        """
        try:
            idx = self.unstructured.index(name)
        except ValueError:
            return None
        self.unstructured.pop(idx)
        item = Item(name=name, **kwargs)
        self.items.append(item)
        return item

    def __len__(self) -> int:
        return len(self.items) + len(self.unstructured)

    def __bool__(self) -> bool:
        return bool(self.items) or bool(self.unstructured) or self.gold > 0

    def __contains__(self, item_name: str) -> bool:
        return item_name in self.unstructured or any(
            i.name == item_name for i in self.items
        )

    def __iter__(self):
        for item in self.items:
            yield item.name
        yield from self.unstructured
