"""Game state — the single source of truth for the current session."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field

from sidequest.game.character import Character
from sidequest.game.narrative_character import Relationship
from sidequest.game.npc import NPCRegistry

SCHEMA_VERSION = 1


class CombatState(BaseModel):
    """Tracks active combat: initiative, actions, enemies."""

    in_combat: bool = False
    turn_order: list[str] = []
    current_turn: str = ""
    available_actions: list[str] = []
    enemies: list[dict] = []
    round_number: int = 0
    active_effects: list[dict] = []


class GameState(BaseModel):
    """Everything the agents need to know about the current game."""

    model_config = ConfigDict(validate_assignment=True, arbitrary_types_allowed=True)

    schema_version: int = SCHEMA_VERSION
    saved_at: str = ""
    genre: str = ""
    entry_point: str = ""

    characters: list[Character] = []
    npc_registry: NPCRegistry = NPCRegistry()
    location: str = "The crossroads outside a small village"
    time_of_day: str = "dusk"
    quest_log: dict[str, str] = {}
    notes: list[str] = []
    narrative_log: list[dict] = []
    combat: CombatState = CombatState()
    agent_sessions: dict[str, str] = {}
    on_message: Callable | None = Field(default=None, exclude=True)

    def _emit(self, msg: Any) -> None:
        """Send a message via the on_message callback if set."""
        if self.on_message is not None:
            self.on_message(msg)

    def _stamp(self) -> dict:
        """Return model dump with saved_at stamped to current time."""
        data = json.loads(self.model_dump_json())
        data["saved_at"] = datetime.now(timezone.utc).isoformat()
        data["schema_version"] = SCHEMA_VERSION
        return data

    def to_json(self) -> str:
        return json.dumps(self._stamp(), indent=2)

    def save(self, path: Path) -> None:
        """Save game state to a JSON file."""
        path.write_text(json.dumps(self._stamp(), indent=2))

    @classmethod
    def load(cls, path: Path) -> GameState:
        """Load game state from a JSON file."""
        return cls.model_validate_json(path.read_text())

    def apply_combat_patch(self, patch: Any) -> None:
        """Apply a CombatPatch to the combat state, syncing character HP."""
        from sidequest.agents.combat import CombatPatch
        from sidequest.ui.messages import CharacterStatsChanged, CombatStateChanged

        if not isinstance(patch, CombatPatch):
            raise TypeError("Expected a CombatPatch instance")

        updates = patch.model_dump(exclude_none=True)

        # Extract hp_changes before applying to combat state
        hp_changes: dict[str, int] = updates.pop("hp_changes", {})

        # Merge into current combat state
        if updates:
            current = self.combat.model_dump()
            current.update(updates)
            self.combat = CombatState(**current)

        # Sync character HP with clamping
        for char in self.characters:
            if char.name in hp_changes:
                char.hp = max(0, min(char.max_hp, char.hp + hp_changes[char.name]))

        # Emit reactive messages
        self._emit(CombatStateChanged(self))
        if hp_changes:
            self._emit(CharacterStatsChanged(self))

    def apply_patch(self, patch: dict) -> None:
        """Apply a partial update from the world_state agent."""
        from sidequest.ui.messages import (
            CharacterStatsChanged,
            CombatStateChanged,
            QuestLogChanged,
        )

        if "location" in patch:
            self.location = patch["location"]

        if "time_of_day" in patch:
            self.time_of_day = patch["time_of_day"]

        if "quest_updates" in patch:
            self.quest_log.update(patch["quest_updates"])

        if "notes" in patch and isinstance(patch["notes"], str):
            self.notes.append(patch["notes"])

        # Per-character HP changes
        hp_changes: dict[str, int] = patch.get("hp_changes", {})
        for char in self.characters:
            if char.name in hp_changes:
                char.hp = max(0, min(char.max_hp, char.hp + hp_changes[char.name]))

        # Narrative log entry
        if "narrative_log_entry" in patch and isinstance(
            patch["narrative_log_entry"], dict
        ):
            self.narrative_log.append(patch["narrative_log_entry"])

        # Combat state updates (partial merge)
        if "combat" in patch:
            combat_data = patch["combat"]
            if isinstance(combat_data, dict):
                current = self.combat.model_dump()
                current.update(combat_data)
                self.combat = CombatState(**current)

        # Inventory changes applied to the first character (simplification)
        if self.characters:
            inv = self.characters[0].inventory
            for item in patch.get("inventory_add", []):
                inv.unstructured.append(item)
            for item in patch.get("inventory_remove", []):
                if item in inv.unstructured:
                    inv.unstructured.remove(item)
                else:
                    inv.remove_item(item)

        # Character evolution updates (relationships, emotional state, goals)
        if "character_updates" in patch:
            char_by_name = {c.name: c for c in self.characters}
            for char_name, updates in patch["character_updates"].items():
                char = char_by_name.get(char_name)
                if char is None:
                    continue

                # Relationship operations
                for rel_data in updates.get("relationships_add", []):
                    char.relationships.append(
                        Relationship(
                            target=rel_data["target"],
                            description=rel_data["description"],
                        )
                    )
                for rel_data in updates.get("relationships_update", []):
                    for rel in char.relationships:
                        if rel.target == rel_data["target"]:
                            rel.description = rel_data["description"]
                            break
                for target_name in updates.get("relationships_remove", []):
                    char.relationships = [
                        r for r in char.relationships if r.target != target_name
                    ]

                # Emotional state and situation
                if "emotional_state" in updates:
                    char.narrative_state.emotional_state = updates["emotional_state"]
                if "situation" in updates:
                    char.narrative_state.situation = updates["situation"]

                # Goal operations
                if "goals_replace" in updates:
                    char.narrative_state.goals = list(updates["goals_replace"])
                else:
                    for goal in updates.get("goals_add", []):
                        if goal not in char.narrative_state.goals:
                            char.narrative_state.goals.append(goal)
                    for goal in updates.get("goals_remove", []):
                        if goal in char.narrative_state.goals:
                            char.narrative_state.goals.remove(goal)

        # Emit reactive messages based on what changed
        if "hp_changes" in patch and patch["hp_changes"]:
            self._emit(CharacterStatsChanged(self))
        if "quest_updates" in patch and patch["quest_updates"]:
            self._emit(QuestLogChanged(self))
        if "combat" in patch:
            self._emit(CombatStateChanged(self))
