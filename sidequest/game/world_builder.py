"""WorldBuilder — materialize dense GameState for testing, development, and in medias res."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Self

from sidequest.game.character import AffinityState, Character, ProgressionState
from sidequest.game.item import Inventory
from sidequest.game.npc import NPC, derive_attitude
from sidequest.game.state import GameState, TropeState, TropeStatus
from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import (
    GenrePack,
    HistoryChapter,
    InventoryConfig,
    Maturity,
    NpcArchetype,
)

# Map maturity levels to maximum session number (inclusive)
_MATURITY_SESSION_MAX: dict[Maturity, int] = {
    Maturity.FRESH: 0,
    Maturity.EARLY: 5,
    Maturity.MID: 15,
    Maturity.VETERAN: 26,
}


class WorldBuilder:
    """Fluent builder that produces a GameState at a given campaign maturity."""

    def __init__(
        self,
        genre: str = "low_fantasy",
        genre_packs_dir: Path | None = None,
    ) -> None:
        self._genre = genre
        self._genre_packs_dir = genre_packs_dir
        self._maturity: Maturity = Maturity.FRESH
        self._extra_npcs: int = 0
        self._extra_lore: int = 0
        self._combat_enemies: list[dict] | None = None
        self._genre_pack: GenrePack | None = None

    def at_maturity(self, maturity: Maturity) -> Self:
        self._maturity = maturity
        return self

    def with_extra_npcs(self, count: int) -> Self:
        self._extra_npcs = count
        return self

    def with_extra_lore(self, count: int) -> Self:
        self._extra_lore = count
        return self

    def with_combat(self, enemies: list[dict] | None = None) -> Self:
        self._combat_enemies = enemies or [
            {"name": "Bandit", "hp": 12, "max_hp": 12},
        ]
        return self

    def build(self) -> GameState:
        loader = GenrePackLoader(self._genre_packs_dir)
        genre_pack = loader.load(self._genre)
        self._genre_pack = genre_pack

        state = GameState()

        # Seed archetypes into registry
        state.npc_registry.load_archetypes(genre_pack.archetypes)

        if self._maturity == Maturity.FRESH:
            # Default state with archetype NPCs seeded
            self._seed_archetype_npcs(state, genre_pack)
            return state

        # Apply history chapters cumulatively
        if genre_pack.history is not None:
            max_session = _MATURITY_SESSION_MAX[self._maturity]
            for chapter in genre_pack.history.chapters:
                if chapter.session_range[0] <= max_session:
                    self._apply_chapter(state, chapter, genre_pack)

        # Apply extra modifiers
        if self._extra_npcs > 0:
            self._add_extra_npcs(state, self._extra_npcs)

        if self._extra_lore > 0:
            for i in range(self._extra_lore):
                entry = f"Generated lore fact #{i + 1}"
                if entry not in state.lore_established:
                    state.lore_established.append(entry)

        if self._combat_enemies is not None:
            from sidequest.game.state import CombatState

            combatants = [state.characters[0].name] if state.characters else []
            combatants.extend(e["name"] for e in self._combat_enemies)
            state.combat = CombatState(
                in_combat=True,
                turn_order=combatants,
                current_turn=combatants[0] if combatants else "",
                available_actions=["attack", "defend", "flee"],
                enemies=self._combat_enemies,
                round_number=1,
            )

        return state

    def _seed_archetype_npcs(self, state: GameState, genre_pack: GenrePack) -> None:
        """Instantiate one NPC from each archetype in the genre pack."""
        inv_config = genre_pack.inventory
        for archetype in genre_pack.archetypes:
            npc = archetype.instantiate(inventory_config=inv_config)
            try:
                state.npc_registry.add(npc)
            except ValueError:
                pass  # Skip duplicates

    def _apply_chapter(
        self,
        state: GameState,
        chapter: HistoryChapter,
        genre_pack: GenrePack,
    ) -> None:
        """Apply a single history chapter to the game state (cumulative)."""
        inv_config = genre_pack.inventory

        # --- Character ---
        if chapter.character:
            self._apply_character(state, chapter.character, genre_pack)

        # --- NPCs ---
        for npc_data in chapter.npcs:
            self._apply_npc(state, npc_data, genre_pack)

        # --- Quests (append-only, update status) ---
        state.quest_log.update(chapter.quests)

        # --- Lore (append, deduplicated) ---
        for entry in chapter.lore:
            if entry not in state.lore_established:
                state.lore_established.append(entry)

        # --- Notes (append) ---
        state.notes.extend(chapter.notes)

        # --- Narrative log (append) ---
        state.narrative_log.extend(chapter.narrative_log)

        # --- Scene context (overwrite from latest chapter) ---
        if chapter.location:
            state.location = chapter.location
        if chapter.time_of_day:
            state.time_of_day = chapter.time_of_day
        if chapter.atmosphere:
            state.atmosphere = chapter.atmosphere
        if chapter.active_stakes:
            state.active_stakes = chapter.active_stakes
        if chapter.points_of_interest:
            state.points_of_interest = chapter.points_of_interest

        # --- Tropes ---
        for trope_data in chapter.tropes:
            self._apply_trope(state, trope_data)

    def _apply_character(
        self,
        state: GameState,
        char_data: dict[str, Any],
        genre_pack: GenrePack,
    ) -> None:
        """Build or update the player character from chapter data."""
        if not state.characters:
            # Create character
            char = Character(
                name=char_data.get("name", "Adventurer"),
                race=char_data.get("race", "Human"),
                char_class=char_data.get("class", "Fighter"),
                level=char_data.get("level", 1),
                backstory=char_data.get("backstory", ""),
                personality=char_data.get("personality", ""),
                description=char_data.get("description", ""),
            )
            state.characters.append(char)
        else:
            char = state.characters[0]

        # Update stats
        if "level" in char_data:
            char.level = char_data["level"]
        if "hp" in char_data:
            char.hp = char_data["hp"]
            char.max_hp = char_data.get("max_hp", char_data["hp"])
        if "ac" in char_data:
            char.ac = char_data["ac"]
        if "backstory" in char_data:
            char.backstory = char_data["backstory"]
        if "personality" in char_data:
            char.personality = char_data["personality"]
        if "name" in char_data:
            char.name = char_data["name"]
        if "race" in char_data:
            char.race = char_data["race"]
        if "class" in char_data:
            char.char_class = char_data["class"]

        # Inventory: resolve catalog references, add raw items
        inv_config = genre_pack.inventory
        for item_ref in char_data.get("items", []):
            if isinstance(item_ref, str):
                # Try catalog resolution
                if inv_config is not None:
                    entry = inv_config.get_catalog_item(item_ref)
                    if entry is not None:
                        char.inventory.add_item(entry.to_item())
                        continue
                char.inventory.unstructured.append(item_ref)
            elif isinstance(item_ref, dict):
                if "catalog" in item_ref:
                    if inv_config is not None:
                        entry = inv_config.get_catalog_item(item_ref["catalog"])
                        if entry is not None:
                            item = entry.to_item()
                            # Apply overrides
                            if "name" in item_ref:
                                item.name = item_ref["name"]
                            if "power_level" in item_ref:
                                item.power_level = item_ref["power_level"]
                            if "lore" in item_ref:
                                item.lore = item_ref["lore"]
                            if "narrative_weight" in item_ref:
                                item.narrative_weight = item_ref["narrative_weight"]
                            if "tags" in item_ref:
                                item.tags = item_ref["tags"]
                            char.inventory.add_item(item)
                            continue
                    char.inventory.unstructured.append(str(item_ref))
                else:
                    # Inline item as unstructured
                    char.inventory.unstructured.append(
                        item_ref.get("name", str(item_ref))
                    )

        if "gold" in char_data:
            char.inventory.gold = char_data["gold"]

        # Relationships
        from sidequest.game.narrative_character import Relationship

        for rel_data in char_data.get("relationships", []):
            existing = next(
                (r for r in char.relationships if r.target == rel_data.get("target")),
                None,
            )
            if existing:
                existing.description = rel_data.get("description", existing.description)
            else:
                char.relationships.append(
                    Relationship(
                        target=rel_data["target"],
                        description=rel_data.get("description", ""),
                    )
                )

        # Milestones
        for milestone in char_data.get("milestones", []):
            if milestone not in char.progression.milestones:
                char.progression.milestones.append(milestone)

        # Affinities — initialize from genre pack if empty, then apply chapter values
        if not char.progression.affinities and genre_pack.progression:
            char.progression.affinities = [
                AffinityState(name=a.name) for a in genre_pack.progression.affinities
            ]
        for aff_name, aff_data in char_data.get("affinities", {}).items():
            for aff in char.progression.affinities:
                if aff.name == aff_name:
                    if isinstance(aff_data, dict):
                        if "tier" in aff_data:
                            aff.tier = aff_data["tier"]
                        if "progress" in aff_data:
                            aff.progress = aff_data["progress"]
                    elif isinstance(aff_data, int):
                        aff.progress = aff_data
                    break

        # Statuses
        for status in char_data.get("statuses", []):
            if status not in char.statuses:
                char.statuses.append(status)

    def _apply_npc(
        self,
        state: GameState,
        npc_data: dict[str, Any],
        genre_pack: GenrePack,
    ) -> None:
        """Instantiate or update an NPC from chapter data."""
        name = npc_data.get("name", "")
        if not name:
            return

        # Check for existing NPC by name
        existing = next(
            (n for n in state.npc_registry.npcs if n.name == name), None
        )

        if existing is not None:
            # Update existing NPC
            if "disposition" in npc_data:
                existing.disposition = npc_data["disposition"]
                existing.attitude = derive_attitude(existing.disposition)
            if "description" in npc_data:
                existing.description = npc_data["description"]
            if "location" in npc_data:
                existing.location = npc_data["location"]
            if "role" in npc_data:
                existing.role = npc_data["role"]
            if "personality" in npc_data:
                existing.personality = npc_data["personality"]
            if "backstory" in npc_data:
                existing.backstory = npc_data["backstory"]
            return

        # Check for archetype-based instantiation
        if "archetype" in npc_data:
            archetype_name = npc_data["archetype"]
            matches = state.npc_registry.find_archetypes_by_name(archetype_name)
            if matches:
                overrides = {
                    k: v for k, v in npc_data.items() if k != "archetype"
                }
                inv_config = genre_pack.inventory
                if inv_config is not None:
                    overrides["inventory_config"] = inv_config
                npc = matches[0].instantiate(**overrides)
                try:
                    state.npc_registry.add(npc)
                except ValueError:
                    pass
                return

        # Fully custom NPC
        npc = NPC(
            name=name,
            role=npc_data.get("role", name.lower()),
            description=npc_data.get("description", ""),
            personality=npc_data.get("personality", ""),
            backstory=npc_data.get("backstory", ""),
            disposition=npc_data.get("disposition", 0),
            attitude=derive_attitude(npc_data.get("disposition", 0)),
            location=npc_data.get("location", ""),
            dialogue_quirks=npc_data.get("dialogue_quirks", []),
        )
        try:
            state.npc_registry.add(npc)
        except ValueError:
            pass

    def _apply_trope(self, state: GameState, trope_data: dict[str, Any]) -> None:
        """Set trope state from chapter data."""
        trope_id = trope_data.get("id", "")
        if not trope_id:
            return

        status_str = trope_data.get("status", "active")
        status_map = {
            "dormant": TropeStatus.DORMANT,
            "active": TropeStatus.ACTIVE,
            "progressing": TropeStatus.PROGRESSING,
            "resolved": TropeStatus.RESOLVED,
        }
        status = status_map.get(status_str, TropeStatus.ACTIVE)

        # Find existing trope state
        existing = next(
            (t for t in state.active_tropes if t.trope_definition_id == trope_id),
            None,
        )
        if existing is not None:
            existing.status = status
            existing.progression = trope_data.get("progression", existing.progression)
            for note in trope_data.get("notes", []):
                existing.notes.append(note)
        else:
            ts = TropeState(
                trope_definition_id=trope_id,
                status=status,
                progression=trope_data.get("progression", 0.0),
                notes=trope_data.get("notes", []),
            )
            state.active_tropes.append(ts)

    def _add_extra_npcs(self, state: GameState, count: int) -> None:
        """Generate extra NPCs for stress testing."""
        for i in range(count):
            npc = NPC(
                name=f"Extra NPC #{i + 1}",
                role="extra",
                description=f"Generated NPC for stress testing (#{i + 1})",
                disposition=0,
            )
            try:
                state.npc_registry.add(npc)
            except ValueError:
                pass
