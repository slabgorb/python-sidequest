"""State delta computation — diff between two GameState snapshots."""

from __future__ import annotations

import copy
from typing import Any


def snapshot_state(state: Any) -> dict[str, Any]:
    """Capture a lightweight snapshot of GameState for delta computation.

    Extracts only the fields relevant for client-visible state changes:
    characters (name, hp, max_hp, statuses, inventory), location,
    quest_log, and combat status.
    """
    characters = []
    for char in getattr(state, "characters", []):
        inv = getattr(char, "inventory", None)
        inventory_items: list[str] = []
        if inv is not None:
            inventory_items = list(getattr(inv, "unstructured", []))
        characters.append({
            "name": char.name,
            "hp": char.hp,
            "max_hp": char.max_hp,
            "statuses": list(getattr(char, "statuses", [])),
            "inventory": inventory_items,
        })

    return {
        "characters": characters,
        "location": state.location,
        "quest_log": dict(state.quest_log),
    }


def compute_state_delta(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compute the difference between two GameState snapshots.

    Returns a dict describing what changed. Empty dict means no changes.
    """
    delta: dict[str, Any] = {}

    # Location
    if before.get("location") != after.get("location"):
        delta["location"] = after["location"]

    # Quest log
    before_quests = before.get("quest_log", {})
    after_quests = after.get("quest_log", {})
    quest_changes = {}
    for key in set(list(before_quests.keys()) + list(after_quests.keys())):
        bv = before_quests.get(key)
        av = after_quests.get(key)
        if bv != av:
            quest_changes[key] = av
    if quest_changes:
        delta["quests"] = quest_changes

    # Characters
    before_chars = {c["name"]: c for c in before.get("characters", [])}
    after_chars = {c["name"]: c for c in after.get("characters", [])}
    char_deltas = []
    for name in set(list(before_chars.keys()) + list(after_chars.keys())):
        bc = before_chars.get(name, {})
        ac = after_chars.get(name, {})
        if bc != ac:
            char_delta: dict[str, Any] = {"name": name}
            for field in ("hp", "max_hp", "statuses"):
                if bc.get(field) != ac.get(field):
                    char_delta[field] = ac.get(field)
            char_deltas.append(char_delta)
    if char_deltas:
        delta["characters"] = char_deltas

    # Inventory changes (across all characters)
    inventory_changes: list[dict[str, str]] = []
    for name in set(list(before_chars.keys()) + list(after_chars.keys())):
        bc = before_chars.get(name, {})
        ac = after_chars.get(name, {})
        b_inv = set(bc.get("inventory", []))
        a_inv = set(ac.get("inventory", []))
        for item in a_inv - b_inv:
            inventory_changes.append({"item": item, "action": "added", "character": name})
        for item in b_inv - a_inv:
            inventory_changes.append({"item": item, "action": "removed", "character": name})
    if inventory_changes:
        delta["inventory"] = inventory_changes

    return delta
