"""Ad-hoc item promotion — coal-to-diamond with optional catalog resolution."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sidequest.game.item import Item, ItemCategory

if TYPE_CHECKING:
    from sidequest.game.item import Inventory
    from sidequest.genre.models import InventoryConfig

# Default narrative weight for promoted items (they became significant)
_PROMOTION_DEFAULT_WEIGHT = 0.3


def _find_catalog_match(
    name: str, catalog: InventoryConfig
) -> Any | None:
    """Find a catalog entry matching the unstructured name (case-insensitive)."""
    lower = name.lower()
    for entry in catalog.item_catalog:
        if entry.name.lower() == lower:
            return entry
    return None


def promote_item(
    inventory: Inventory,
    name: str,
    *,
    catalog: InventoryConfig | None = None,
    **kwargs: Any,
) -> Item | None:
    """Promote an unstructured string to a full Item.

    Resolution order:
    1. If catalog provided and name matches an entry, use catalog metadata.
    2. Otherwise, build Item from provided kwargs with sensible defaults.
    3. If name not in unstructured, return None (no-op).
    """
    if name not in inventory.unstructured:
        return None

    # Try catalog resolution
    if catalog is not None:
        entry = _find_catalog_match(name, catalog)
        if entry is not None:
            item = entry.to_item()
            # Remove from unstructured, add structured
            inventory.unstructured.remove(name)
            inventory.items.append(item)
            return item

    # Build from kwargs with defaults
    item_kwargs: dict[str, Any] = {"name": name}
    # Set default narrative weight for promoted items
    if "narrative_weight" not in kwargs:
        item_kwargs["narrative_weight"] = _PROMOTION_DEFAULT_WEIGHT
    item_kwargs.update(kwargs)

    # Convert string category to enum if needed
    if "category" in item_kwargs and isinstance(item_kwargs["category"], str):
        item_kwargs["category"] = ItemCategory(item_kwargs["category"])

    item = Item(**item_kwargs)
    inventory.unstructured.remove(name)
    inventory.items.append(item)
    return item
