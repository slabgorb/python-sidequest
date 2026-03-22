"""Unified player character — narrative identity + mechanical stats."""

import enum

from pydantic import BaseModel, Field, field_validator

from sidequest.game.item import Inventory
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.validators import migrate_inventory, validate_not_blank


class HookType(str, enum.Enum):
    """Types of narrative hooks extracted during character creation."""

    ORIGIN = "origin"
    WOUND = "wound"
    RELATIONSHIP = "relationship"
    GOAL = "goal"
    TRAIT = "trait"
    DEBT = "debt"
    SECRET = "secret"
    POSSESSION = "possession"


class NarrativeHook(BaseModel):
    """A typed, player-authored fact the narrator is authorized to reference."""

    type: HookType
    source_scene: str
    text: str
    mechanical_key: str | None = None


class AffinityState(BaseModel):
    """A single affinity's tier (0–3) and progress toward next tier.

    Tier values: 0=Unawakened, 1=Novice, 2=Adept, 3=Master.
    Progress is a raw action counter; thresholds live in the genre pack.
    """

    name: str
    tier: int = 0
    progress: int = 0


class ProgressionState(BaseModel):
    """All progression data for a character.

    affinities: per-affinity tier and progress tracking.
    milestones: full history of narrative milestones (category:label strings).
    milestone_count: running counter toward next level-up (resets on level-up).
    """

    affinities: list[AffinityState] = []
    milestones: list[str] = []
    milestone_count: int = 0


class Character(BaseModel):
    """A player character combining narrative identity and mechanical stats."""

    # Narrative identity
    name: str
    description: str = ""
    backstory: str = ""
    personality: str = ""
    relationships: list[Relationship] = []
    narrative_state: NarrativeState = NarrativeState()
    statuses: list[str] = []
    hooks: list[NarrativeHook] = []

    player_name: str = ""

    # Voice
    voice_id: int | None = None

    # Mechanical stats — defaults are genre-agnostic; genre pack overrides at creation
    char_class: str = ""
    race: str = ""
    level: int = 1
    hp: int = 10
    max_hp: int = 10
    ac: int = 0
    inventory: Inventory = Field(default_factory=Inventory)
    progression: ProgressionState = Field(default_factory=ProgressionState)

    @field_validator("inventory", mode="before")
    @classmethod
    def _migrate_inventory(cls, v: object) -> object:
        return migrate_inventory(v)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, v: str) -> str:
        return validate_not_blank(v, "name")

    def wealth_descriptor(self, genre_pack: "GenrePack") -> str:
        """Return the wealth tier label for this character's current gold."""
        from sidequest.game.progression import wealth_descriptor as _wd

        return _wd(self.inventory.gold, genre_pack)

    @property
    def is_active(self) -> bool:
        """Return True if the character is alive (hp > 0) or has no HP tracking."""
        if self.hp == 0 and self.max_hp == 0:
            return True
        return self.hp > 0

    def apply_genre_defaults(self, genre_pack: object) -> None:
        """Apply genre pack defaults for HP based on class_hp_bases."""
        rules = genre_pack.rules  # type: ignore[attr-defined]
        if self.hp == 0 and self.max_hp == 0 and rules.class_hp_bases:
            base = rules.class_hp_bases.get(self.char_class, rules.default_hp or 8)
            self.hp = base * self.level
            self.max_hp = base * self.level
