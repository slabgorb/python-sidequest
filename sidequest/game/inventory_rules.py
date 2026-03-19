"""Inventory philosophy enforcement — carry limits, restricted categories, progression gates."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.game.item import Inventory, Item
    from sidequest.genre.models import InventoryPhilosophy


class CarryLimitExceededError(Exception):
    """Raised when adding an item would exceed the carry weight limit."""


class RestrictedCategoryError(Exception):
    """Raised when adding an item of a restricted category."""


class ProgressionGateError(Exception):
    """Raised when adding a gated item whose condition is not met."""


class InventoryRules:
    """Enforces genre pack InventoryPhilosophy rules on inventory operations."""

    def __init__(self, philosophy: InventoryPhilosophy) -> None:
        self.philosophy = philosophy

    def validate_add(
        self,
        inventory: Inventory,
        item: Item,
        *,
        fulfilled_gates: set[str] | None = None,
    ) -> None:
        """Validate that adding an item doesn't violate philosophy rules.

        Raises CarryLimitExceededError, RestrictedCategoryError, or
        ProgressionGateError on violation.
        """
        # Check restricted categories first
        category_value = item.category.value if hasattr(item.category, "value") else str(item.category)
        if category_value in self.philosophy.restricted_categories:
            raise RestrictedCategoryError(
                f"Category '{category_value}' is restricted by genre philosophy"
            )

        # Check progression gates
        if item.id in self.philosophy.progression_gates:
            required = self.philosophy.progression_gates[item.id]
            gates = fulfilled_gates or set()
            if required not in gates:
                raise ProgressionGateError(
                    f"Item '{item.name}' requires gate '{required}' to be fulfilled"
                )

        # Check carry limit
        if self.philosophy.carry_limit is not None and item.weight > 0:
            current_weight = inventory.total_weight()
            new_weight = current_weight + item.weight
            if new_weight > self.philosophy.carry_limit:
                raise CarryLimitExceededError(
                    f"Adding '{item.name}' (weight {item.weight}) would exceed "
                    f"carry limit of {self.philosophy.carry_limit} "
                    f"(current weight: {current_weight})"
                )
