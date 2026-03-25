"""Pydantic models for genre pack YAML files."""

from __future__ import annotations

import re
import random
import uuid
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

if TYPE_CHECKING:
    from sidequest.game.item import Item
    from sidequest.game.npc import NPC


class Maturity(str, Enum):
    FRESH = "fresh"
    EARLY = "early"
    MID = "mid"
    VETERAN = "veteran"


class TropeCategory(str, Enum):
    ORIGIN = "origin"
    CONFLICT = "conflict"
    REVELATION = "revelation"
    CLIMAX = "climax"
    RESOLUTION = "resolution"
    RECURRING = "recurring"


class EscalationBeat(BaseModel):
    """A plot beat that fires when a trope crosses a progression threshold."""

    at: float = Field(ge=0.0, le=1.0)
    event: str
    npcs_involved: list[str] = []
    roles: list[str] = []
    stakes: str = ""


class PassiveProgression(BaseModel):
    """How a trope advances without player action."""

    rate_per_turn: float = Field(default=0.0, ge=0.0, le=0.1)
    rate_per_day: float = Field(default=0.0, ge=0.0)
    accelerators: list[str] = []
    decelerators: list[str] = []
    accelerator_bonus: float = Field(default=0.05, ge=0.0, le=0.2)
    decelerator_penalty: float = Field(default=0.03, ge=0.0, le=0.2)


class TropeDefinition(BaseModel):
    model_config = ConfigDict(extra="allow", use_enum_values=True)

    id: str = ""
    name: str
    description: str = ""
    category: str = "recurring"
    triggers: list[str] = []
    narrative_hints: list[str] = []
    tension_level: float = Field(default=0.5, ge=0.0, le=1.0)
    resolution_hints: list[str] = []
    resolution_patterns: list[str] = []
    tags: list[str] = []
    escalation: list[EscalationBeat] = []
    passive_progression: PassiveProgression | None = None

    # Inheritance
    extends: str | None = None
    abstract: bool = False

    # Override flags — when True, list fields replace parent instead of appending
    triggers_override: bool = False
    tags_override: bool = False
    narrative_hints_override: bool = False
    resolution_hints_override: bool = False
    resolution_patterns_override: bool = False
    escalation_override: bool = False

    def model_post_init(self, __context: object) -> None:
        if not self.id:
            self.id = self._slug_from_name(self.name)

    @staticmethod
    def _slug_from_name(name: str) -> str:
        """Derive a stable slug from the trope name."""
        import re
        slug = name.lower().strip()
        slug = re.sub(r"[^a-z0-9\s-]", "", slug)
        slug = re.sub(r"\s+", "-", slug)
        return slug


class AchievementDef(BaseModel):
    """Achievement definition within a genre pack — maps to game Achievement at runtime."""

    model_config = ConfigDict(extra="allow")

    id: str
    name: str
    description: str
    trope_id: str
    trigger_status: str  # "activated", "progressing", "resolved", "subverted"
    emoji: str = ""


class Faction(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    description: str
    disposition: str = "neutral"


class Lore(BaseModel):
    model_config = ConfigDict(extra="allow")

    world_name: str
    setting_anchor: str = ""
    history: str = ""
    factions: list[Faction] = []
    cosmology: str = ""
    geography: str = ""

    @model_validator(mode="after")
    def _auto_setting_anchor(self) -> Lore:
        """Auto-generate setting_anchor from world_name + first sentence of history."""
        if not self.setting_anchor and self.world_name:
            anchor = self.world_name
            if self.history:
                first_sentence = re.split(r"(?<=[.!?])\s+", self.history.strip())[0]
                if first_sentence:
                    anchor = f"{anchor}. {first_sentence}"
            self.setting_anchor = anchor
        return self


class StatGenMethod(str, Enum):
    POINT_BUY = "point_buy"
    FOUR_D6_DROP = "4d6_drop_lowest"
    STANDARD_ARRAY = "standard_array"


class RulesConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    stat_generation: StatGenMethod = StatGenMethod.POINT_BUY
    point_buy_budget: int = 27
    allowed_classes: list[str] = []
    allowed_races: list[str] = []
    banned_spells: list[str] = []
    magic_level: str = "low"
    hp_formula: str = "class_base * level"
    custom_rules: dict[str, str] = {}
    class_hp_bases: dict[str, int] = Field(default_factory=dict)
    default_class: str = ""
    default_race: str = ""
    default_hp: int = 0
    default_ac: int = 0
    ability_score_names: list[str] = Field(default_factory=list)
    default_location: str = ""
    default_time_of_day: str = ""
    stat_display_fields: list[str] = Field(default_factory=lambda: ["hp", "max_hp"])
    encounter_base_tension: dict[str, float] = Field(
        default_factory=lambda: {
            "random": 0.10,
            "ambush": 0.30,
            "boss": 0.40,
            "final": 0.50,
        }
    )

    @model_validator(mode="after")
    def _validate_class_hp_bases(self) -> RulesConfig:
        for cls_name, hp_val in self.class_hp_bases.items():
            if hp_val < 0:
                raise ValueError(
                    f"class_hp_bases[{cls_name!r}] must be non-negative, got {hp_val}"
                )
        return self


# Alias for backward compatibility in tests and external consumers
Rules = RulesConfig


class PackMeta(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    version: str
    description: str
    min_sidequest_version: str = "0.1.0"


class RuleDefinition(BaseModel):
    """A single rule with a name identifier and text body."""

    model_config = ConfigDict(extra="allow")

    name: str
    text: str


class RuleTierConfig(BaseModel):
    """Holds lists of RuleDefinition for critical/firm/coherence tiers."""

    model_config = ConfigDict(extra="allow")

    critical: list[RuleDefinition] = []
    firm: list[RuleDefinition] = []
    coherence: list[RuleDefinition] = []


class PromptExtensions(BaseModel):
    model_config = ConfigDict(extra="allow")

    narrator: str = ""
    combat: str = ""
    npc: str = ""
    world_state: str = ""
    chase: str = ""
    rule_tiers: dict[str, RuleTierConfig] = {}
    genie_wish_examples: list[dict[str, str]] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Beat Vocabulary — cinematic flavor library for chase beats (Story 59-9)
# ---------------------------------------------------------------------------


class ChaseObstacle(BaseModel):
    """A genre-specific chase obstacle with mechanical effects.

    Obstacles carry stat modifiers — they're not just flavor. An "oil slick"
    is a Grip check; failure means a Speed penalty. The chase agent picks
    from the genre's obstacle list to build beats with genre-appropriate
    texture and real mechanical consequences.
    """

    model_config = ConfigDict(extra="allow")

    name: str
    description: str = ""
    stat_check: str = ""
    failure_penalty: str = ""
    tags: list[str] = []

    @field_validator("name")
    @classmethod
    def _name_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Obstacle name must not be empty")
        return v


class ChaseEventFlavor(BaseModel):
    """Genre-specific narrative phrasings for a chase event type.

    Maps a ChaseEvent (e.g., gap_widens, near_catch) to 3-5 genre-appropriate
    descriptions the narrator can sample from.
    """

    model_config = ConfigDict(extra="allow")

    event: str
    descriptions: list[str] = []

    @field_validator("event")
    @classmethod
    def _event_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Event name must not be empty")
        return v


class BeatVocabulary(BaseModel):
    """Genre-specific beat vocabulary for chase sequences (Story 59-9).

    Each genre pack provides its own obstacles, event flavor, and decision
    framings so the chase agent produces genre-appropriate cinematic beats.
    """

    model_config = ConfigDict(extra="allow")

    obstacles: list[ChaseObstacle] = []
    event_flavor: list[ChaseEventFlavor] = []
    decision_framings: list[str] = []
    chase_modes: list[str] = []


class NpcDepthLayer(BaseModel):
    """Progressive NPC revelation layer — depth 0 is always available."""

    depth: int
    facts: list[str]
    dialogue_style: str = ""


class NpcArchetype(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = ""
    name: str
    description: str
    role: str = "generic"
    personality_traits: list[str] = []
    typical_classes: list[str] = []
    typical_races: list[str] = []
    stat_ranges: dict[str, tuple[int, int]] = {}
    inventory_hints: list[str] = []
    catalog_items: list[str] = []
    dialogue_quirks: list[str] = []
    disposition_default: int = 0
    voice_id: int | None = None
    layers: list[NpcDepthLayer] = []

    def model_post_init(self, __context: object) -> None:
        if not self.id:
            self.id = str(uuid.uuid4())

    def validate_stat_ranges(self) -> None:
        for stat, (lo, hi) in self.stat_ranges.items():
            if lo > hi:
                raise ValueError(f"stat_ranges[{stat}]: min {lo} > max {hi}")

    def instantiate(self, **overrides: Any) -> NPC:
        from sidequest.game.item import Inventory
        from sidequest.game.npc import NPC

        inventory_config: InventoryConfig | None = overrides.pop("inventory_config", None)

        # Generate stats from ranges
        generated_stats: dict[str, int] = {}
        for stat, (lo, hi) in self.stat_ranges.items():
            generated_stats[stat] = random.randint(lo, hi)

        # Apply stat overrides (partial override keeps generated values)
        if "stats" in overrides:
            generated_stats.update(overrides.pop("stats"))

        # Build inventory: resolve catalog_items to structured Items,
        # keep inventory_hints as unstructured strings
        inv = Inventory(unstructured=list(self.inventory_hints))
        if inventory_config is not None:
            for item_id in self.catalog_items:
                entry = inventory_config.get_catalog_item(item_id)
                if entry is not None:
                    inv.add_item(entry.to_item())
                else:
                    inv.unstructured.append(item_id)
        else:
            # No catalog available — catalog_items fall back to unstructured
            inv.unstructured.extend(self.catalog_items)

        data: dict[str, Any] = {
            "name": self.name,
            "role": self.role if self.role != "generic" else self.name.lower(),
            "description": self.description,
            "personality": ", ".join(self.personality_traits),
            "dialogue_quirks": list(self.dialogue_quirks),
            "disposition": self.disposition_default,
            "voice_id": self.voice_id,
            "inventory": inv,
            "stats": generated_stats,
        }
        data.update(overrides)
        return NPC(**data)


class ChoicePreview(BaseModel):
    """Mechanical transparency preview for a character creation choice."""

    model_config = ConfigDict(extra="allow")

    archetype: str
    stat_tendency: str = ""
    key_abilities: list[str] = Field(default_factory=list)


class CharCreationChoice(BaseModel):
    model_config = ConfigDict(extra="allow")

    label: str
    description: str
    mechanical_effects: dict[str, Any] = {}
    preview: ChoicePreview | None = None


class CharCreationScene(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    title: str
    narration: str
    choices: list[CharCreationChoice] = []
    allows_freeform: bool = True
    hook_type: str | None = None
    hook_prompt: str | None = None

    @model_validator(mode="after")
    def _validate_hook_type(self) -> CharCreationScene:
        if self.hook_type is not None:
            from sidequest.game.character import HookType

            valid_values = {ht.value for ht in HookType}
            if self.hook_type not in valid_values:
                msg = f"Invalid hook_type '{self.hook_type}'. Must be one of: {sorted(valid_values)}"
                raise ValueError(msg)
        return self


class VisualStyle(BaseModel):
    model_config = ConfigDict(extra="allow")

    positive_suffix: str = ""
    negative_prompt: str = ""
    preferred_model: str = "flux"
    base_seed: int = 0
    visual_tag_overrides: dict[str, str] = {}


class GenreTheme(BaseModel):
    model_config = ConfigDict(extra="allow")

    primary: str = "#8B7355"
    secondary: str = "#6B4423"
    accent: str = "#CD853F"
    background: str = "#1a1a1a"
    surface: str = "#2d2d2d"
    text: str = "#d4c5a9"
    border_style: str = "solid"
    panel_overrides: dict[str, dict[str, str]] = {}


class IntentRoutingConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    agent_overrides: dict[str, str] = {}
    confidence_threshold: float = 0.4
    disabled_intents: list[str] = []


class CurrencyConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    denominations: list[str]


class ItemCatalogEntry(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    name: str
    description: str
    category: str
    value: int
    weight: float
    rarity: str
    power_level: int = Field(ge=0, le=10)
    tags: list[str] = []
    lore: str = ""
    narrative_weight: float = Field(default=0.0, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _validate_enums(self) -> ItemCatalogEntry:
        from sidequest.game.item import ItemCategory, ItemRarity

        valid_categories = {e.value for e in ItemCategory}
        if self.category not in valid_categories:
            msg = f"Invalid category '{self.category}'. Must be one of: {valid_categories}"
            raise ValueError(msg)
        valid_rarities = {e.value for e in ItemRarity}
        if self.rarity not in valid_rarities:
            msg = f"Invalid rarity '{self.rarity}'. Must be one of: {valid_rarities}"
            raise ValueError(msg)
        return self

    def to_item(self) -> Item:
        """Convert this catalog entry to a game Item."""
        from sidequest.game.item import Item, ItemCategory, ItemRarity

        return Item(
            id=self.id,
            name=self.name,
            description=self.description,
            category=ItemCategory(self.category),
            value=self.value,
            weight=self.weight,
            rarity=ItemRarity(self.rarity),
            power_level=self.power_level,
            tags=list(self.tags),
            lore=self.lore,
            narrative_weight=self.narrative_weight,
        )


class InventoryPhilosophy(BaseModel):
    model_config = ConfigDict(extra="allow")

    carry_limit: int | None = None
    restricted_categories: list[str] = []
    progression_gates: dict[str, str] = {}


class InventoryConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    currency: CurrencyConfig
    item_catalog: list[ItemCatalogEntry] = []
    starting_equipment: dict[str, list[str]] = {}
    starting_gold: dict[str, int] = {}
    philosophy: InventoryPhilosophy = InventoryPhilosophy()

    def validate_references(self) -> None:
        """Validate that all starting_equipment item IDs exist in item_catalog.

        Called by GenrePackLoader after loading, not at model construction time,
        so that runtime mutation (e.g., CharacterBuilder) can handle unknown IDs gracefully.
        """
        catalog_ids = {entry.id for entry in self.item_catalog}
        for class_name, item_ids in self.starting_equipment.items():
            for item_id in item_ids:
                if item_id not in catalog_ids:
                    msg = (
                        f"Starting equipment for '{class_name}' references "
                        f"unknown item '{item_id}'"
                    )
                    raise ValueError(msg)

    def get_catalog_item(self, item_id: str) -> ItemCatalogEntry | None:
        """Look up an item catalog entry by ID."""
        for entry in self.item_catalog:
            if entry.id == item_id:
                return entry
        return None


class MoodTrack(BaseModel):
    model_config = ConfigDict(extra="allow")

    path: str
    title: str = ""
    bpm: int = 0


class MixerSettings(BaseModel):
    model_config = ConfigDict(extra="allow")

    music_volume: float = 0.4
    sfx_volume: float = 0.7
    voice_volume: float = 1.0
    duck_music_for_voice: bool = True
    duck_amount_db: float = -12.0
    crossfade_default_ms: int = 3000
    loudnorm_target_lufs: float = -16.0


class AIGenerationConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    enabled: bool = True
    model: str = "musicgen_small"
    max_generation_time_s: int = 15
    cache_generated: bool = True


class CreatureVoicePreset(BaseModel):
    model_config = ConfigDict(extra="allow")

    creature_type: str = ""
    description: str = ""
    pitch: float = Field(default=1.0, ge=0.1, le=3.0)
    rate: float = Field(default=1.0, ge=0.1, le=3.0)
    effects: list[dict[str, Any]] = []


class Variation(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str
    path: str


class ThemeFamily(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    base_prompt: str
    mood: str
    variations: list[Variation] = []


class AudioConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    mood_tracks: dict[str, list[MoodTrack]] = {}
    mood_keywords: dict[str, list[str]] = {}  # genre-specific mood→keywords mapping
    sfx_library: dict[str, list[str]] = {}
    creature_voice_presets: dict[str, CreatureVoicePreset] = {}
    mixer: MixerSettings = MixerSettings()
    ai_generation: AIGenerationConfig = AIGenerationConfig()
    themes: list[ThemeFamily] = []
    variation_types: list[str] = []


class AbilityDefinition(BaseModel):
    """Rich ability description — how it feels to use and where it breaks down."""

    name: str
    experience: str = ""
    limits: str = ""

    @field_validator("name")
    @classmethod
    def _name_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Ability name must not be empty")
        return v


class TierUnlock(BaseModel):
    """Abilities and flavor unlocked at a specific affinity tier."""

    name: str
    description: str = ""
    abilities: list[str | AbilityDefinition] = Field(default_factory=list)

    @field_validator("abilities", mode="before")
    @classmethod
    def _coerce_abilities(cls, v: list) -> list:
        """Accept plain strings, dicts, or AbilityDefinition objects."""
        result = []
        for item in v:
            if isinstance(item, str):
                result.append(item)
            elif isinstance(item, dict):
                result.append(AbilityDefinition(**item))
            else:
                result.append(item)
        return result


class AffinityDefinition(BaseModel):
    """A genre-pack-defined affinity category (e.g., Iron, Shadow, Lore)."""

    model_config = ConfigDict(extra="allow")

    name: str
    description: str
    triggers: list[str] = []
    tier_thresholds: list[int] = []
    unlocks: dict[str, TierUnlock] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_tier_thresholds(self) -> AffinityDefinition:
        if len(self.tier_thresholds) != 3:
            msg = f"tier_thresholds must have exactly 3 elements (for tiers 1, 2, 3), got {len(self.tier_thresholds)}"
            raise ValueError(msg)
        return self


class WealthTier(BaseModel):
    """A wealth descriptor tier — max_gold=None means uncapped top tier."""

    model_config = ConfigDict(extra="allow")

    max_gold: int | None = None
    label: str


class ItemEvolutionConfig(BaseModel):
    """Thresholds controlling when items gain names and power-level bumps."""

    model_config = ConfigDict(extra="allow")

    naming_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    power_up_threshold: float = Field(default=0.8, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _naming_before_power_up(self) -> ItemEvolutionConfig:
        if self.naming_threshold > self.power_up_threshold:
            raise ValueError(
                f"naming_threshold ({self.naming_threshold}) must not exceed "
                f"power_up_threshold ({self.power_up_threshold})"
            )
        return self


class ProgressionConfig(BaseModel):
    """Genre-pack progression configuration — affinities, milestones, leveling, wealth."""

    model_config = ConfigDict(extra="allow")

    affinities: list[AffinityDefinition] = []
    milestone_categories: list[str] = []
    milestones_per_level: int = 3
    max_level: int = 10
    level_bonuses: dict[str, Any] = {}
    wealth_tiers: list[WealthTier] = []
    item_evolution: ItemEvolutionConfig = Field(default_factory=ItemEvolutionConfig)


class TravelDistance(str, Enum):
    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


class DangerLevel(str, Enum):
    SAFE = "safe"
    MODERATE = "moderate"
    DANGEROUS = "dangerous"
    DEADLY = "deadly"


class Settlement(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    type: str = "town"  # city, town, village, outpost, ruin
    description: str = ""


class Landmark(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    type: str = "monument"  # monument, ruin, crater, shrine, tower, etc.
    description: str = ""


class RegionDef(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    description: str
    origin: str | None = None
    adjacent: list[str] = []
    settlements: list[Settlement] = []
    landmarks: list[Landmark] = []
    rivers: list[str] = []


class RouteDef(BaseModel):
    model_config = ConfigDict(extra="allow", use_enum_values=True)

    from_id: str
    to_id: str
    name: str
    distance: TravelDistance
    danger: DangerLevel
    description: str | None = None


class CartographyConfig(BaseModel):
    model_config = ConfigDict(extra="allow", use_enum_values=True)

    world_name: str
    starting_region: str
    map_style: str | None = None
    map_resolution: list[int] | None = None
    regions: dict[str, RegionDef] = {}
    routes: list[RouteDef] = []

    def validate_references(
        self, char_creation_ids: set[str] | None = None
    ) -> None:
        """Validate region adjacency, route endpoints, origins, and duplicates."""
        if not self.regions:
            raise ValueError("Cartography has no regions (empty regions dict)")

        region_ids = set(self.regions.keys())

        # Check region adjacent references
        for region_id, region in self.regions.items():
            for adj in region.adjacent:
                if adj not in region_ids:
                    raise ValueError(
                        f"Region '{region_id}' adjacent list references "
                        f"unknown region '{adj}'. Valid regions: {sorted(region_ids)}"
                    )

        # Check route endpoints and duplicates
        seen_routes: set[tuple[str, str]] = set()
        for route in self.routes:
            if route.from_id == route.to_id:
                raise ValueError(
                    f"Route '{route.name}' is a self-loop "
                    f"(from_id and to_id are both '{route.from_id}')"
                )
            if route.from_id not in region_ids:
                raise ValueError(
                    f"Route '{route.name}' from_id '{route.from_id}' "
                    f"references unknown region. Valid regions: {sorted(region_ids)}"
                )
            if route.to_id not in region_ids:
                raise ValueError(
                    f"Route '{route.name}' to_id '{route.to_id}' "
                    f"references unknown region. Valid regions: {sorted(region_ids)}"
                )
            pair = (route.from_id, route.to_id)
            if pair in seen_routes:
                raise ValueError(
                    f"Duplicate route from '{route.from_id}' to '{route.to_id}' "
                    f"(route '{route.name}')"
                )
            seen_routes.add(pair)

        # Check origin references
        if char_creation_ids is not None:
            for region_id, region in self.regions.items():
                if region.origin is not None and region.origin not in char_creation_ids:
                    raise ValueError(
                        f"Region '{region_id}' origin '{region.origin}' "
                        f"references unknown char_creation scene. "
                        f"Valid scenes: {sorted(char_creation_ids)}"
                    )


class HistoryChapter(BaseModel):
    """One chapter of campaign history — the shared primitive."""

    id: str
    label: str
    session_range: list[int]
    character: dict[str, Any] = {}
    npcs: list[dict[str, Any]] = []
    quests: dict[str, str] = {}
    lore: list[str] = []
    notes: list[str] = []
    narrative_log: list[dict[str, str]] = []
    location: str = ""
    time_of_day: str = ""
    atmosphere: str = ""
    active_stakes: str = ""
    points_of_interest: list[dict[str, Any]] = []
    tropes: list[dict[str, Any]] = []


class WorldHistory(BaseModel):
    """Root model for history.yaml."""

    chapters: list[HistoryChapter] = []


class AxisDefinition(BaseModel):
    """A single genre alignment axis (e.g., gravity, whimsy)."""

    model_config = ConfigDict(extra="allow")

    id: str
    name: str
    description: str
    poles: list[str]
    default: float = Field(default=0.5, ge=0.0, le=1.0)
    genre_specific: bool = False

    @model_validator(mode="after")
    def _validate_poles(self) -> AxisDefinition:
        if len(self.poles) != 2:
            raise ValueError(
                f"poles must contain exactly 2 strings, got {len(self.poles)}"
            )
        return self


class AxisValue(BaseModel):
    """A single axis value — pairs an axis_id with its current float value."""

    model_config = ConfigDict(validate_assignment=True)

    axis_id: str
    value: float = Field(ge=0.0, le=1.0)


class AxisPreset(BaseModel):
    """A named preset with axis values."""

    model_config = ConfigDict(extra="allow")

    name: str
    description: str
    values: dict[str, float] = {}

    @model_validator(mode="after")
    def _validate_values_bounds(self) -> AxisPreset:
        for axis_id, val in self.values.items():
            if val < 0.0 or val > 1.0:
                raise ValueError(
                    f"preset value for '{axis_id}' must be between 0.0 and 1.0, got {val}"
                )
        return self


class AxisConfig(BaseModel):
    """Container for axis definitions, modifiers, and presets."""

    model_config = ConfigDict(extra="allow")

    definitions: list[AxisDefinition] = []
    modifiers: dict[str, dict[str, str]] = {}
    presets: list[AxisPreset] = []

    @model_validator(mode="after")
    def _validate_axes(self) -> AxisConfig:
        # Build lookup of defined axis ids → poles
        axis_map: dict[str, list[str]] = {}
        seen_ids: set[str] = set()
        for defn in self.definitions:
            if defn.id in seen_ids:
                raise ValueError(f"duplicate axis id '{defn.id}'")
            seen_ids.add(defn.id)
            axis_map[defn.id] = defn.poles

        # Validate modifier keys match pole names
        for axis_id, pole_modifiers in self.modifiers.items():
            if axis_id not in axis_map:
                raise ValueError(
                    f"modifiers reference undefined axis '{axis_id}'"
                )
            expected_poles = set(axis_map[axis_id])
            actual_keys = set(pole_modifiers.keys())
            if actual_keys != expected_poles:
                raise ValueError(
                    f"axis '{axis_id}' modifiers have keys {actual_keys}, "
                    f"but poles are {axis_map[axis_id]}"
                )

        # Validate preset axis ids exist in definitions
        for preset in self.presets:
            for axis_id in preset.values:
                if axis_id not in axis_map:
                    raise ValueError(
                        f"preset '{preset.name}' references undefined axis '{axis_id}'"
                    )

        return self


class CorpusRef(BaseModel):
    """Reference to a corpus file with blend weight."""

    model_config = ConfigDict(extra="allow")

    corpus: str
    weight: float = 1.0


class NamingSlot(BaseModel):
    """Configuration for one naming slot (e.g., given_name, place_noun)."""

    model_config = ConfigDict(extra="allow")

    corpora: list[CorpusRef] = []
    word_list: list[str] = []
    names_file: str = ""
    lookback: int = 2
    reject_files: list[str] = []


class CultureConfig(BaseModel):
    """A named culture with naming patterns and corpus-trained word generators."""

    model_config = ConfigDict(extra="allow")

    name: str
    description: str = ""
    slots: dict[str, NamingSlot] = {}
    person_patterns: list[str] = []
    place_patterns: list[str] = []
    dictionary: dict[str, str] = {}  # word roots → meanings, e.g. "tō": "east", "kawa": "river"


class TerrainScar(BaseModel):
    """A geographic feature left by a legendary event."""

    model_config = ConfigDict(extra="allow")

    type: str
    region: str = ""
    name: str
    description: str = ""


class Legend(BaseModel):
    """A world-shaping event from deep history — cataclysms, conquests, founding myths."""

    model_config = ConfigDict(extra="allow")

    name: str
    era: str
    summary: str
    cultural_impact: str = ""
    affected_cultures: list[str] = []
    faction_grudges: list[dict[str, str]] = []
    lost_arts: list[str] = []
    monuments: list[str] = []
    terrain_scars: list[TerrainScar] = []


class WorldMeta(BaseModel):
    """Metadata for a world within a genre pack."""

    model_config = ConfigDict(extra="allow")

    name: str
    slug: str
    description: str = ""
    created_at: datetime | None = None
    axis_snapshot: dict[str, float] = {}


class WorldConfig(BaseModel):
    """A campaign setting within a genre — geography, factions, NPCs, history."""

    model_config = ConfigDict(extra="allow")

    meta: WorldMeta
    lore: Lore
    cartography: CartographyConfig | None = None
    history: WorldHistory | None = None
    legends: list[Legend] = []
    cultures: list[CultureConfig] = []
    archetypes: list[NpcArchetype] = []
    tropes: list[TropeDefinition] = []
    visual_style: VisualStyle | None = None
    audio: AudioConfig | None = None


class GenrePack(BaseModel):
    model_config = ConfigDict(extra="allow")

    meta: PackMeta
    lore: Lore
    rules: RulesConfig
    prompts: PromptExtensions = Field(default_factory=PromptExtensions)

    @model_validator(mode="before")
    @classmethod
    def _auto_meta(cls, data: Any) -> Any:
        """Auto-construct meta from flat name/description/version fields."""
        if isinstance(data, dict) and "meta" not in data:
            name = data.pop("name", "unknown")
            description = data.pop("description", "")
            version = data.pop("version", "0.0.0")
            data["meta"] = {"name": name, "version": version, "description": description}
        return data

    @property
    def name(self) -> str:
        """Shortcut to meta.name."""
        return self.meta.name

    archetypes: list[NpcArchetype] = []
    char_creation: list[CharCreationScene] = []
    visual_style: VisualStyle = VisualStyle()
    theme: GenreTheme = GenreTheme()
    intent_routing: IntentRoutingConfig = IntentRoutingConfig()
    audio: AudioConfig = AudioConfig()
    tropes: list[TropeDefinition] = []
    cultures: list[CultureConfig] = []
    inventory: InventoryConfig | None = None
    progression: ProgressionConfig | None = None
    cartography: CartographyConfig | None = None
    world_map_path: Path | None = None
    axes: AxisConfig | None = None
    achievements: list[AchievementDef] = []
    history: WorldHistory | None = None
    beat_vocabulary: BeatVocabulary | None = None
    required_voice_models: list[str] = []
    refine_hooks: bool = False


# ---------------------------------------------------------------------------
# Scenario Pack models (Story 56-1)
# ---------------------------------------------------------------------------


class ScenarioMeta(BaseModel):
    """Metadata for a replayable scenario."""

    name: str
    version: str
    description: str
    duration_minutes: int
    max_players: int


class Suspect(BaseModel):
    """A suspect in the assignment matrix."""

    id: str
    archetype_ref: str
    can_be_guilty: bool = True
    motives: list[str]
    methods: list[str]
    opportunities: list[str]


class AssignmentMatrix(BaseModel):
    """Combinatorial suspect/motive/method/opportunity matrix."""

    suspects: list[Suspect]
    motives: list[str]
    methods: list[str]
    opportunities: list[str]

    @model_validator(mode="after")
    def _validate_matrix(self) -> AssignmentMatrix:
        if not self.suspects:
            raise ValueError("AssignmentMatrix must have at least one suspect")
        if not any(s.can_be_guilty for s in self.suspects):
            raise ValueError("AssignmentMatrix must have at least one guilty-eligible suspect")
        motive_set = set(self.motives)
        method_set = set(self.methods)
        opportunity_set = set(self.opportunities)
        for s in self.suspects:
            for m in s.motives:
                if m not in motive_set:
                    raise ValueError(f"Suspect '{s.id}' references unknown motive '{m}'")
            for m in s.methods:
                if m not in method_set:
                    raise ValueError(f"Suspect '{s.id}' references unknown method '{m}'")
            for o in s.opportunities:
                if o not in opportunity_set:
                    raise ValueError(f"Suspect '{s.id}' references unknown opportunity '{o}'")
        return self


class ClueNode(BaseModel):
    """A single clue or deduction in the investigation graph."""

    id: str
    type: Literal["physical", "behavioral", "testimonial", "deduction"]
    description: str
    discovery_method: Literal["search", "interrogate", "observe", "forensic"]
    visibility: Literal["obvious", "hidden", "requires_skill"]
    locations: list[str] = []
    implicates: list[str] = []
    requires: list[str] = []
    red_herring: bool = False
    planted_by: str | None = None


class ClueEdge(BaseModel):
    """A relationship between two clue nodes."""

    from_node: str
    to_node: str
    relationship: Literal["proves", "suggests", "contradicts", "eliminates"]


class ClueGraph(BaseModel):
    """Directed acyclic graph of clues and deductions."""

    nodes: list[ClueNode]
    edges: list[ClueEdge] = []
    red_herrings: list[ClueNode] = []

    @model_validator(mode="after")
    def _validate_dag(self) -> ClueGraph:
        node_ids = {n.id for n in self.nodes}
        # Validate requires references
        for node in self.nodes:
            for req in node.requires:
                if req not in node_ids:
                    raise ValueError(
                        f"ClueNode '{node.id}' has dangling requires reference '{req}'"
                    )
        # Validate edge references
        for edge in self.edges:
            if edge.from_node not in node_ids:
                raise ValueError(
                    f"ClueEdge has dangling from_node reference '{edge.from_node}'"
                )
            if edge.to_node not in node_ids:
                raise ValueError(
                    f"ClueEdge has dangling to_node reference '{edge.to_node}'"
                )
        # Cycle detection via DFS on requires graph
        adj: dict[str, list[str]] = {n.id: list(n.requires) for n in self.nodes}
        WHITE, GRAY, BLACK = 0, 1, 2
        color: dict[str, int] = {nid: WHITE for nid in node_ids}

        def dfs(nid: str) -> None:
            color[nid] = GRAY
            for dep in adj.get(nid, []):
                if color[dep] == GRAY:
                    raise ValueError(
                        f"ClueGraph contains a cycle involving node '{dep}'"
                    )
                if color[dep] == WHITE:
                    dfs(dep)
            color[nid] = BLACK

        for nid in node_ids:
            if color[nid] == WHITE:
                dfs(nid)
        return self


class AtmosphereVariant(BaseModel):
    """One atmosphere configuration for a scenario run."""

    id: str
    weather: str
    setting_status: str
    mood_baseline: str
    concurrent_event: str | None = None
    npc_mood_overrides: dict[str, str] = {}


class AtmosphereMatrix(BaseModel):
    """Collection of atmosphere variants for randomization."""

    variants: list[AtmosphereVariant]


class PacingAct(BaseModel):
    """One act in a scenario's pacing structure."""

    id: str
    name: str
    scenes: int
    trope_range: tuple[float, float]
    narrator_tone: str


class PressureEvent(BaseModel):
    """A timed narrative injection at a specific scene."""

    at_scene: int
    event: str


class PacingEscalationBeat(BaseModel):
    """A pacing escalation beat at a trope progression threshold."""

    at: float
    inject: str


class PacingClock(BaseModel):
    """Scenario pacing structure — acts, pressure events, escalation."""

    scene_budget: int = 14
    acts: list[PacingAct]
    pressure_events: list[PressureEvent] = []
    escalation_beats: list[PacingEscalationBeat] = []


class NpcRoleOverlay(BaseModel):
    """What an NPC did when guilty."""

    truth: str
    cover_story: str
    breaking_evidence: list[str]


class NpcInnocentOverlay(BaseModel):
    """What an NPC was actually doing when innocent."""

    actual_activity: str
    suspicion: str
    secret: str


class NpcInitialSuspicion(BaseModel):
    """A suspicion entry in initial_beliefs YAML."""

    target: str
    confidence: float = Field(ge=0.0, le=1.0)
    basis: str


class NpcInitialBeliefs(BaseModel):
    """Initial beliefs loaded from NPC YAML — role-agnostic knowledge."""

    facts: list[str] = Field(default_factory=list)
    suspicions: list[NpcInitialSuspicion] = Field(default_factory=list)


class ScenarioNpc(BaseModel):
    """An NPC with scenario-specific guilty/innocent overlays."""

    id: str
    archetype_ref: str
    name: str
    initial_beliefs: NpcInitialBeliefs | None = None
    when_guilty: NpcRoleOverlay
    when_innocent: NpcInnocentOverlay


class PlayerRoleHook(BaseModel):
    """A hook question for compressed character creation."""

    type: str
    prompt: str


class PlayerRole(BaseModel):
    """A suggested player archetype for a scenario."""

    id: str
    archetype_hint: str
    narrative_position: str
    required_hooks: list[PlayerRoleHook] = []
    constraints: list[str] = []
    suggested_flavors: list[str] = []


class ScenarioPack(BaseModel):
    """A replayable scenario within a genre pack."""

    meta: ScenarioMeta
    assignment_matrix: AssignmentMatrix
    clue_graph: ClueGraph
    atmosphere: AtmosphereMatrix
    pacing: PacingClock
    npcs: list[ScenarioNpc]
    player_roles: list[PlayerRole] = []
