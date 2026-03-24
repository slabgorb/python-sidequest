"""CharacterBuilder — state machine driving character creation through genre-defined scenes.

Story 2-4: CharacterBuilder Model and State Machine.
Stores raw freeform text for later interpretation. Optionally refines hooks via LLM (21-7).
"""

import asyncio
import concurrent.futures
import logging
import random
import re
from enum import Enum
from typing import Any

from sidequest.game.character import Character, HookType, NarrativeHook
from sidequest.game.item import Inventory
from sidequest.genre.models import CharCreationScene, GenrePack, StatGenMethod

logger = logging.getLogger(__name__)

# Maps mechanical_effects keys to the HookType they produce.
_EFFECT_KEY_TO_HOOK_TYPE: dict[str, HookType] = {
    "race_hint": HookType.ORIGIN,
    "class_hint": HookType.TRAIT,
    "personality_trait": HookType.TRAIT,
    "relationship": HookType.RELATIONSHIP,
    "goals": HookType.GOAL,
    "equipment_hints": HookType.POSSESSION,
}

# Maps mechanical_effects keys to lore anchor types.
_ANCHOR_EFFECT_KEYS: dict[str, str] = {
    "faction_anchor": "faction",
    "npc_anchor": "npc_relationship",
    "location_anchor": "location",
}

REQUIRED_ANCHOR_TYPES = frozenset({"faction", "npc_relationship", "location"})


class CreationMode(str, Enum):
    """Character creation mode — determines the creation experience."""

    QUICK_START = "quick_start"
    GUIDED = "guided"
    FREEFORM = "freeform"


class BuilderState(str, Enum):
    """States for the character creation state machine."""

    IDLE = "idle"
    SELECTING_MODE = "selecting_mode"
    IN_PROGRESS = "in_progress"
    AWAITING_FOLLOWUP = "awaiting_followup"
    CONFIRMATION = "confirmation"
    COMPLETE = "complete"


class BuilderIncompleteError(Exception):
    """Raised when build() is called before all required fields are set."""


class InvalidChoiceError(Exception):
    """Raised when a choice violates genre pack rules or is out of range."""


class CharacterBuilder:
    """State machine that drives character creation through genre-defined scenes.

    Manages state transitions, validates choices against genre rules,
    accumulates mechanical effects, and produces a completed Character.
    """

    def __init__(
        self, genre_pack: GenrePack, mode: CreationMode = CreationMode.QUICK_START
    ) -> None:
        if isinstance(mode, str) and not isinstance(mode, CreationMode):
            mode = CreationMode(mode)
        self.genre_pack = genre_pack
        self.scenes: list[CharCreationScene] = list(genre_pack.char_creation)
        self.state = BuilderState.IDLE
        self._mode: CreationMode = mode
        self.fallback_message: str | None = None
        self.current_scene_index: int = 0
        self.choices_made: list[dict[str, Any]] = []
        self.freeform_inputs: list[str] = []
        self._scene_input_types: list[str] = []  # "choice" or "freeform" per scene
        self.personality_fragments: list[str] = []
        self.backstory_fragments: list[str] = []
        self.name: str = ""
        self.race: str = ""
        self.char_class: str = ""
        self.affinity_hint: str = ""
        self.stats: dict[str, int] = {}
        self.hooks: list[NarrativeHook] = []
        self._scene_hook_counts: list[int] = []
        self._lore_anchors: list[dict[str, str]] = []
        self._scene_anchor_counts: list[int] = []

    @property
    def mode(self) -> CreationMode:
        """Return the creation mode."""
        return self._mode

    @mode.setter
    def mode(self, value: CreationMode) -> None:
        if self.state != BuilderState.IDLE:
            raise AttributeError("Cannot change mode after builder has started.")
        self._mode = value

    @property
    def current_scene(self) -> CharCreationScene | None:
        """Return the current scene, or None if not started."""
        if self.state == BuilderState.IDLE:
            return None
        if self.current_scene_index < len(self.scenes):
            return self.scenes[self.current_scene_index]
        return None

    def start(self) -> CharCreationScene | None:
        """Transition from IDLE to IN_PROGRESS and return the first scene."""
        if self._mode in (CreationMode.GUIDED, CreationMode.FREEFORM):
            self.fallback_message = (
                "This mode is coming soon — using Quick Start for now."
            )
        if not self.scenes:
            self.state = BuilderState.CONFIRMATION
            return None
        self.state = BuilderState.IN_PROGRESS
        return self.scenes[self.current_scene_index]

    def _validate_state_for_action(self) -> None:
        if self.state == BuilderState.IDLE:
            raise InvalidChoiceError("Cannot apply choices before starting.")
        if self.state == BuilderState.COMPLETE:
            raise InvalidChoiceError("Builder is already complete.")
        if self.state == BuilderState.AWAITING_FOLLOWUP:
            raise InvalidChoiceError("Must answer the followup question first.")

    def _validate_choice_against_rules(self, effects: dict[str, Any]) -> None:
        """Check class_hint and race_hint against genre pack allowed lists."""
        rules = self.genre_pack.rules

        class_hint = effects.get("class_hint")
        if (
            class_hint
            and rules.allowed_classes
            and class_hint not in rules.allowed_classes
        ):
            raise InvalidChoiceError(
                f"Class '{class_hint}' is not allowed. Allowed: {rules.allowed_classes}"
            )

        race_hint = effects.get("race_hint")
        if race_hint and rules.allowed_races and race_hint not in rules.allowed_races:
            raise InvalidChoiceError(
                f"Race '{race_hint}' is not allowed. Allowed: {rules.allowed_races}"
            )

    def _apply_effects(self, effects: dict[str, Any]) -> None:
        """Extract known mechanical effects into builder fields."""
        if "race_hint" in effects:
            self.race = effects["race_hint"]
        if "class_hint" in effects:
            self.char_class = effects["class_hint"]
        if "affinity_hint" in effects:
            self.affinity_hint = effects["affinity_hint"]
        if "personality_trait" in effects:
            self.personality_fragments.append(effects["personality_trait"])

    def _extract_hooks(
        self, description: str, scene_id: str, effects: dict[str, Any]
    ) -> None:
        """Create NarrativeHook objects from mechanical_effects keys.

        Unknown keys that don't match _EFFECT_KEY_TO_HOOK_TYPE fall back to
        HookType.TRAIT. Appends the per-scene hook count to _scene_hook_counts
        for revert support.
        """
        if not effects:
            self._scene_hook_counts.append(0)
            return

        count = 0
        for key in effects:
            hook_type = _EFFECT_KEY_TO_HOOK_TYPE.get(key)
            if hook_type is not None:
                self.hooks.append(
                    NarrativeHook(
                        type=hook_type,
                        source_scene=scene_id,
                        text=description,
                        mechanical_key=key,
                    )
                )
                count += 1

        # Unknown keys that didn't match any mapping — still produce a hook
        if count == 0:
            first_key = next(iter(effects))
            self.hooks.append(
                NarrativeHook(
                    type=HookType.TRAIT,
                    source_scene=scene_id,
                    text=description,
                    mechanical_key=first_key,
                )
            )
            count = 1

        self._scene_hook_counts.append(count)

    def _advance_scene(self) -> None:
        """Move to the next scene and update state if needed."""
        self.current_scene_index += 1
        if self.current_scene_index >= len(self.scenes):
            self.state = BuilderState.CONFIRMATION
        else:
            scene = self.scenes[self.current_scene_index]
            # If we've reached the confirmation scene (no choices, not freeform),
            # transition to CONFIRMATION state
            if not scene.choices and not scene.allows_freeform:
                self.state = BuilderState.CONFIRMATION

    def revert_last_scene(self) -> CharCreationScene | None:
        """Undo the last scene's effects and move back one scene.

        Returns the scene we reverted to, or None if we can't go back further.
        """
        if self.state == BuilderState.IDLE or self.state == BuilderState.COMPLETE:
            return None

        # During AWAITING_FOLLOWUP, scene index hasn't advanced — undo the
        # current scene's choice/freeform without decrementing the index.
        if self.state == BuilderState.AWAITING_FOLLOWUP:
            self.state = BuilderState.IN_PROGRESS
            # Fall through to revert hooks and input tracking below
        else:
            if self.current_scene_index <= 0:
                return None
            # Decrement scene index
            self.current_scene_index -= 1
            self.state = BuilderState.IN_PROGRESS

        # Revert hooks added by the reverted scene
        if self._scene_hook_counts:
            hooks_to_remove = self._scene_hook_counts.pop()
            if hooks_to_remove > 0:
                self.hooks = self.hooks[:-hooks_to_remove]

        # Revert lore anchors from the reverted scene
        if self._scene_anchor_counts:
            anchors_to_remove = self._scene_anchor_counts.pop()
            if anchors_to_remove > 0:
                self._lore_anchors = self._lore_anchors[:-anchors_to_remove]

        # Pop the last accumulated entry — could be a choice or freeform
        # We track which type was used per scene via _scene_input_types
        if self._scene_input_types and self._scene_input_types[-1] == "freeform":
            if self.freeform_inputs:
                self.freeform_inputs.pop()
            if self.backstory_fragments:
                self.backstory_fragments.pop()
            self._scene_input_types.pop()
        elif self._scene_input_types and self._scene_input_types[-1] == "choice":
            if self.choices_made:
                popped = self.choices_made.pop()
                # Revert mechanical effects
                if "race_hint" in popped and self.race == popped["race_hint"]:
                    self.race = ""
                if "class_hint" in popped and self.char_class == popped["class_hint"]:
                    self.char_class = ""
                if "affinity_hint" in popped and self.affinity_hint == popped["affinity_hint"]:
                    self.affinity_hint = ""
                if (
                    "personality_trait" in popped
                    and popped["personality_trait"] in self.personality_fragments
                ):
                    self.personality_fragments.remove(popped["personality_trait"])
            # Revert backstory fragment added by structured choice
            if self.backstory_fragments:
                self.backstory_fragments.pop()
            self._scene_input_types.pop()

        return self.current_scene

    def apply_choice(self, choice_index: int) -> CharCreationScene | None:
        """Apply a structured choice and advance to the next scene."""
        self._validate_state_for_action()

        scene = self.current_scene
        if scene is None:
            raise InvalidChoiceError("No current scene.")

        if choice_index < 0 or choice_index >= len(scene.choices):
            raise InvalidChoiceError(
                f"Choice index {choice_index} out of range for scene '{scene.id}' "
                f"with {len(scene.choices)} choices."
            )

        choice = scene.choices[choice_index]
        effects = dict(choice.mechanical_effects)

        self._validate_choice_against_rules(effects)
        self._apply_effects(effects)
        self.choices_made.append(effects)
        self._scene_input_types.append("choice")
        if choice.description:
            self.backstory_fragments.append(choice.description)
        self._extract_hooks(choice.description, scene.id, effects)
        self._scene_anchor_counts.append(
            self._extract_scene_anchors(scene.id, effects)
        )

        if scene.hook_prompt:
            self.state = BuilderState.AWAITING_FOLLOWUP
        else:
            self._advance_scene()

        return self.current_scene

    def apply_freeform(self, text: str) -> dict[str, str]:
        """Store freeform text for later LLM interpretation. No LLM call here."""
        self._validate_state_for_action()

        scene = self.current_scene
        if scene is None:
            raise InvalidChoiceError("No current scene.")
        if not scene.allows_freeform:
            raise InvalidChoiceError(
                f"Scene '{scene.id}' does not allow freeform input."
            )

        self.freeform_inputs.append(text)
        self.backstory_fragments.append(text)
        self._scene_input_types.append("freeform")

        if scene.hook_type is not None:
            self.hooks.append(
                NarrativeHook(
                    type=HookType(scene.hook_type),
                    source_scene=scene.id,
                    text=text,
                    mechanical_key="freeform",
                )
            )
            self._scene_hook_counts.append(1)
        else:
            self._scene_hook_counts.append(0)

        # Extract lore anchors from freeform text
        text_anchors = self._extract_anchors_from_text(text, scene.id)
        self._lore_anchors.extend(text_anchors)
        self._scene_anchor_counts.append(len(text_anchors))

        if scene.hook_prompt:
            self.state = BuilderState.AWAITING_FOLLOWUP
        else:
            self._advance_scene()

        return {"text": text, "scene_id": scene.id}

    def apply_followup(self, text: str) -> None:
        """Deepen the existing hook for the current scene with the followup answer.

        Appends the followup text to the hook created during the initial
        choice/freeform, then advances to the next scene.
        """
        if self.state != BuilderState.AWAITING_FOLLOWUP:
            raise InvalidChoiceError("Not awaiting a followup.")

        scene = self.current_scene
        if scene is None:
            raise InvalidChoiceError("No current scene.")

        # Find the hook for this scene and append the followup
        matched = False
        for hook in self.hooks:
            if hook.source_scene == scene.id:
                hook.text = f"{hook.text} {text}"
                matched = True
                break

        if not matched:
            raise InvalidChoiceError(
                f"No hook found for scene '{scene.id}' to deepen."
            )

        self.state = BuilderState.IN_PROGRESS
        self._advance_scene()

    def set_name(self, name: str) -> None:
        """Set the character's name."""
        if not name or not name.strip():
            raise ValueError("Name must not be empty or whitespace.")
        self.name = name.strip()

    def generate_stats(self) -> dict[str, int]:
        """Generate ability scores using the genre pack's stat generation method."""
        method = self.genre_pack.rules.stat_generation
        stat_names = list(self.genre_pack.rules.ability_score_names)

        if method == StatGenMethod.POINT_BUY:
            self.stats = self._point_buy(
                stat_names, self.genre_pack.rules.point_buy_budget
            )
        elif method == StatGenMethod.FOUR_D6_DROP:
            self.stats = self._four_d6_drop(stat_names)
        else:
            # Standard array fallback
            values = [15, 14, 13, 12, 10, 8]
            self.stats = dict(zip(stat_names, values))

        return dict(self.stats)

    @staticmethod
    def _point_buy(stat_names: list[str], budget: int) -> dict[str, int]:
        """Allocate stats using point buy. All start at 8, spend up to budget.

        Cost: 8-13 = 1 pt per increment, 14 = 2 pts, 15 = 2 pts.
        Uses round-robin to distribute evenly across stats.
        """
        stats = {name: 8 for name in stat_names}
        remaining = budget

        # Round-robin: raise each stat by 1 in turn until budget exhausted
        changed = True
        while remaining > 0 and changed:
            changed = False
            for name in stat_names:
                if stats[name] >= 15 or remaining <= 0:
                    continue
                cost = 1 if stats[name] < 13 else 2
                if remaining >= cost:
                    stats[name] += 1
                    remaining -= cost
                    changed = True

        return stats

    @staticmethod
    def _four_d6_drop(stat_names: list[str]) -> dict[str, int]:
        """Roll 4d6, drop lowest, for each stat."""
        stats = {}
        for name in stat_names:
            rolls = [random.randint(1, 6) for _ in range(4)]
            rolls.sort()
            stats[name] = sum(rolls[1:])  # drop lowest
        return stats

    def build(self) -> Character:
        """Produce a validated Character from accumulated choices."""
        if self._mode in (CreationMode.GUIDED, CreationMode.FREEFORM):
            if self.state == BuilderState.IDLE:
                raise BuilderIncompleteError("Must start creation before building.")
        elif self.state not in (BuilderState.CONFIRMATION, BuilderState.COMPLETE):
            raise BuilderIncompleteError("Must complete all scenes before building.")
        if not self.name:
            raise BuilderIncompleteError("Character name is required.")

        # Parse freeform inputs to extract structured data (name/race/class/backstory)
        if self.freeform_inputs:
            from sidequest.game.freeform_parser import parse_freeform_character
            combined_text = " ".join(self.freeform_inputs)
            try:
                parsed_char = parse_freeform_character(combined_text, self.genre_pack)
                if not self.race and parsed_char.race:
                    self.race = parsed_char.race
                if not self.char_class and parsed_char.char_class:
                    self.char_class = parsed_char.char_class
                if not self.backstory_fragments and parsed_char.backstory:
                    self.backstory_fragments.append(parsed_char.backstory)
            except Exception:
                logger.warning("Freeform parsing failed — using raw inputs", exc_info=True)

        # Apply defaults from genre pack
        race = self.race or self.genre_pack.rules.default_race or ""
        char_class = self.char_class or self.genre_pack.rules.default_class or ""

        # Build starting inventory from genre pack config
        inv = Inventory()
        inv_config = self.genre_pack.inventory
        if inv_config is not None:
            # Resolve starting equipment for this class
            # Normalize to lowercase for case-insensitive matching against YAML keys
            class_key = char_class.lower()
            for item_id in inv_config.starting_equipment.get(class_key, inv_config.starting_equipment.get(char_class, [])):
                entry = inv_config.get_catalog_item(item_id)
                if entry is not None:
                    inv.add_item(entry.to_item())
                else:
                    inv.unstructured.append(item_id)
            # Apply starting gold
            inv.gold = inv_config.starting_gold.get(class_key, inv_config.starting_gold.get(char_class, 0))

        # Collect equipment_hints from scene choices
        for effects in self.choices_made:
            for hint in effects.get("equipment_hints", []):
                inv.unstructured.append(hint)

        # Optionally refine hooks via LLM when genre pack enables it
        final_hooks = list(self.hooks)
        if self.genre_pack.refine_hooks and self.hooks:
            try:
                from sidequest.agents.hook_refiner import HookRefiner

                refiner = HookRefiner(hooks=self.hooks)
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    final_hooks = pool.submit(asyncio.run, refiner.refine()).result()
            except Exception:
                logger.warning(
                    "Hook refinement failed — using raw hooks", exc_info=True
                )
                final_hooks = list(self.hooks)

        # Auto-fill missing lore anchors
        anchors = self.get_lore_anchors()
        self._auto_fill_anchors(anchors)

        # Compute HP from genre pack class_hp_bases
        base_hp = self.genre_pack.rules.class_hp_bases.get(
            char_class, self.genre_pack.rules.default_hp or 0
        )
        character = Character(
            name=self.name,
            race=race,
            char_class=char_class,
            hp=base_hp,
            max_hp=base_hp,
            ac=self.genre_pack.rules.default_ac or 0,
            primary_affinity=self.affinity_hint,
            backstory=" ".join(self.backstory_fragments)
            if self.backstory_fragments
            else "",
            personality=", ".join(self.personality_fragments)
            if self.personality_fragments
            else "",
            inventory=inv,
            hooks=final_hooks,
            lore_anchors=anchors,
        )

        from sidequest.game.progression import initialize_affinities, resolve_abilities

        initialize_affinities(character, self.genre_pack)
        resolve_abilities(character, self.genre_pack)

        self.state = BuilderState.COMPLETE
        return character

    # ------------------------------------------------------------------
    # Lore anchor methods
    # ------------------------------------------------------------------

    def _extract_scene_anchors(
        self, scene_id: str, effects: dict[str, Any]
    ) -> int:
        """Extract lore anchors from mechanical_effects. Returns count added."""
        count = 0
        for key, anchor_type in _ANCHOR_EFFECT_KEYS.items():
            if key in effects:
                self._lore_anchors.append(
                    {
                        "type": anchor_type,
                        "name": effects[key],
                        "source_scene": scene_id,
                    }
                )
                count += 1
        return count

    @staticmethod
    def _name_in_text(name: str, text: str) -> bool:
        """Check if a known entity name appears in the text (fuzzy)."""
        text_lower = text.lower()
        name_lower = name.lower()
        if name_lower in text_lower:
            return True
        # Strip articles/prepositions and check
        core = re.sub(r"\b(the|a|an|of|in)\b", "", name_lower).strip()
        core = re.sub(r"\s+", " ", core).strip()
        if len(core) >= 3 and core in text_lower:
            return True
        # Check significant words (4+ chars, originally capitalized)
        for word in name.split():
            if len(word) >= 4 and word[0].isupper() and word.lower() in text_lower:
                return True
        return False

    def _collect_known_entities(self) -> dict[str, list[str]]:
        """Collect known entity names from genre pack for text matching."""
        factions = [f.name for f in self.genre_pack.lore.factions]
        npcs = [a.name for a in self.genre_pack.archetypes]
        locations: list[str] = []

        for scene in self.genre_pack.char_creation:
            for choice in scene.choices:
                effects = choice.mechanical_effects
                if "faction_anchor" in effects:
                    val = effects["faction_anchor"]
                    if val not in factions:
                        factions.append(val)
                if "npc_anchor" in effects:
                    val = effects["npc_anchor"]
                    if val not in npcs:
                        npcs.append(val)
                if "location_anchor" in effects:
                    val = effects["location_anchor"]
                    if val not in locations:
                        locations.append(val)

        return {"faction": factions, "npc": npcs, "location": locations}

    def _extract_anchors_from_text(
        self, text: str, source: str
    ) -> list[dict[str, str]]:
        """Extract lore anchors from free text by matching known entities."""
        known = self._collect_known_entities()
        anchors: list[dict[str, str]] = []

        for name in known["faction"]:
            if self._name_in_text(name, text):
                anchors.append(
                    {"type": "faction", "name": name, "source_scene": source}
                )

        for name in known["npc"]:
            if self._name_in_text(name, text):
                anchors.append(
                    {"type": "npc_relationship", "name": name, "source_scene": source}
                )

        for name in known["location"]:
            if self._name_in_text(name, text):
                anchors.append(
                    {"type": "location", "name": name, "source_scene": source}
                )

        return anchors

    def get_lore_anchors(self) -> list[dict[str, str]]:
        """Return deduplicated lore anchors."""
        seen: set[tuple[str, str]] = set()
        result: list[dict[str, str]] = []
        for anchor in self._lore_anchors:
            key = (anchor["type"], anchor["name"])
            if key not in seen:
                seen.add(key)
                result.append(anchor)
        return result

    def get_missing_anchors(self) -> list[str]:
        """Return anchor types not yet present."""
        present = {a["type"] for a in self.get_lore_anchors()}
        return sorted(REQUIRED_ANCHOR_TYPES - present)

    def _auto_fill_anchors(self, anchors: list[dict[str, str]]) -> None:
        """Fill in missing anchors from genre pack data."""
        present = {a["type"] for a in anchors}

        if "faction" not in present:
            if self.genre_pack.lore.factions:
                name = self.genre_pack.lore.factions[0].name
            else:
                name = f"Unknown faction of {self.genre_pack.lore.world_name}"
            anchors.append(
                {"type": "faction", "name": name, "source_scene": "auto"}
            )

        if "npc_relationship" not in present:
            if self.genre_pack.archetypes:
                name = self.genre_pack.archetypes[0].name
            else:
                name = f"A mentor from {self.genre_pack.lore.world_name}"
            anchors.append(
                {"type": "npc_relationship", "name": name, "source_scene": "auto"}
            )

        if "location" not in present:
            name = self.genre_pack.lore.world_name or "Unknown lands"
            anchors.append(
                {"type": "location", "name": name, "source_scene": "auto"}
            )

    def apply_guided_turn(self, text: str) -> None:
        """Process a guided conversation turn, extracting lore anchors from text."""
        if self.state == BuilderState.IDLE:
            raise InvalidChoiceError("Cannot apply turns before starting.")

        self.backstory_fragments.append(text)
        anchors = self._extract_anchors_from_text(text, "guided")
        self._lore_anchors.extend(anchors)

    def to_dict(self) -> dict[str, Any]:
        """Serialize builder state for session save."""
        return {
            "mode": self._mode.value,
            "state": self.state.value,
            "current_scene_index": self.current_scene_index,
            "choices_made": self.choices_made,
            "freeform_inputs": self.freeform_inputs,
            "scene_input_types": self._scene_input_types,
            "personality_fragments": self.personality_fragments,
            "backstory_fragments": self.backstory_fragments,
            "name": self.name,
            "race": self.race,
            "char_class": self.char_class,
            "stats": self.stats,
            "hooks": [h.model_dump() for h in self.hooks],
            "scene_hook_counts": self._scene_hook_counts,
            "lore_anchors": self._lore_anchors,
            "scene_anchor_counts": self._scene_anchor_counts,
        }

    @classmethod
    def from_dict(
        cls, data: dict[str, Any], genre_pack: GenrePack
    ) -> "CharacterBuilder":
        """Restore a builder from serialized state."""
        mode = CreationMode(data["mode"]) if "mode" in data else CreationMode.QUICK_START
        builder = cls(genre_pack, mode=mode)
        builder.state = BuilderState(data["state"])
        builder.current_scene_index = data["current_scene_index"]
        builder.choices_made = data.get("choices_made", [])
        builder.freeform_inputs = data.get("freeform_inputs", [])
        builder._scene_input_types = data.get("scene_input_types", [])
        builder.personality_fragments = data.get("personality_fragments", [])
        builder.backstory_fragments = data.get("backstory_fragments", [])
        builder.name = data.get("name", "")
        builder.race = data.get("race", "")
        builder.char_class = data.get("char_class", "")
        builder.stats = data.get("stats", {})
        builder.hooks = [
            NarrativeHook(**h) for h in data.get("hooks", [])
        ]
        builder._scene_hook_counts = data.get("scene_hook_counts", [])
        builder._lore_anchors = data.get("lore_anchors", [])
        builder._scene_anchor_counts = data.get("scene_anchor_counts", [])
        return builder
