"""Shared Pydantic field validators for game models."""

from sidequest.game.item import Inventory


def migrate_inventory(v: object) -> object:
    """Convert legacy list inventory to structured Inventory."""
    if isinstance(v, list):
        return Inventory(unstructured=v)
    return v


def validate_not_blank(v: str, field_name: str = "field") -> str:
    """Strip and validate a string is not blank."""
    stripped = v.strip()
    if not stripped:
        raise ValueError(f"{field_name} must not be empty")
    return stripped
