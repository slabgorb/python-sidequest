"""Unified player character — narrative identity + mechanical stats."""

import ast
import enum
import operator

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


_SAFE_OPS: dict[type, object] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _safe_eval_formula(formula: str, variables: dict[str, int]) -> int:
    """Evaluate an arithmetic formula with only whitelisted variables.

    Supports: +, -, *, //, %, parentheses, integer literals, and
    variable names from the variables dict. Rejects everything else.
    """
    try:
        tree = ast.parse(formula, mode="eval")
    except SyntaxError as e:
        raise ValueError(f"Invalid hp_formula syntax: {formula!r}") from e

    def _eval(node: ast.expr) -> int:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return int(node.value)
        if isinstance(node, ast.Name):
            if node.id not in variables:
                raise NameError(
                    f"Unknown variable {node.id!r} in hp_formula. "
                    f"Allowed: {sorted(variables)}"
                )
            return variables[node.id]
        if isinstance(node, ast.BinOp):
            op_func = _SAFE_OPS.get(type(node.op))
            if op_func is None:
                raise ValueError(f"Unsupported operator in hp_formula: {type(node.op).__name__}")
            return int(op_func(_eval(node.left), _eval(node.right)))  # type: ignore[operator]
        if isinstance(node, ast.UnaryOp):
            op_func = _SAFE_OPS.get(type(node.op))
            if op_func is None:
                raise ValueError(f"Unsupported operator in hp_formula: {type(node.op).__name__}")
            return int(op_func(_eval(node.operand)))  # type: ignore[operator]
        raise ValueError(
            f"Unsupported expression in hp_formula: {type(node).__name__}"
        )

    try:
        return _eval(tree)
    except ZeroDivisionError:
        raise ValueError("Division by zero in hp_formula")


class KnownFact(BaseModel):
    """A play-derived fact that a character has learned during gameplay."""

    fact: str
    source: str
    session_acquired: int | None = None
    category: str = "observation"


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
    lore_anchors: list[dict[str, str]] = []

    player_name: str = ""

    # Portrait
    portrait_url: str | None = None

    # Voice
    voice_id: int | None = None

    # Mechanical stats — defaults are genre-agnostic; genre pack overrides at creation
    char_class: str = ""
    race: str = ""
    level: int = 1
    hp: int = 10
    max_hp: int = 10
    ac: int = 0
    primary_affinity: str = ""
    rig_hp: int = 0
    rig_max_hp: int = 0
    inventory: Inventory = Field(default_factory=Inventory)
    progression: ProgressionState = Field(default_factory=ProgressionState)
    known_abilities: list[str] = Field(default_factory=list)
    known_ability_details: list = Field(default_factory=list)
    known_facts: list[KnownFact] = Field(default_factory=list)

    @field_validator("inventory", mode="before")
    @classmethod
    def _migrate_inventory(cls, v: object) -> object:
        return migrate_inventory(v)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, v: str) -> str:
        return validate_not_blank(v, "name")

    def to_party_status(self) -> dict:
        """Return a dict suitable for PARTY_STATUS payload."""
        return {
            "name": self.name,
            "portrait_url": self.portrait_url,
            "current_hp": self.hp,
            "max_hp": self.max_hp,
            "status_effects": list(self.statuses),
        }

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

    def to_lore_fragments(self) -> list:
        """Convert lore anchors to LoreFragments for RAG indexing."""
        from sidequest.lore.models import LoreFragment

        _templates = {
            "faction": "{name} is connected to the faction {anchor}.",
            "npc_relationship": "{name} has a relationship with {anchor}.",
            "location": "{name} has ties to {anchor}.",
        }
        fragments = []
        for anchor in self.lore_anchors:
            anchor_type = anchor["type"]
            anchor_name = anchor["name"]
            frag_id = f"char-anchor:{self.name}:{anchor_type}:{anchor_name}"
            template = _templates.get(anchor_type, "{name} is linked to {anchor}.")
            content = template.format(name=self.name, anchor=anchor_name)
            fragments.append(
                LoreFragment(
                    id=frag_id,
                    source="character_anchor",
                    content=content,
                    token_estimate=max(1, len(content.split())),
                    metadata={"anchor_type": anchor_type, "character": self.name},
                )
            )
        return fragments

    def apply_genre_defaults(self, genre_pack: object) -> None:
        """Apply genre pack defaults for HP based on class_hp_bases and hp_formula."""
        rules = genre_pack.rules  # type: ignore[attr-defined]
        if self.hp == 0 and self.max_hp == 0 and rules.class_hp_bases:
            class_base = rules.class_hp_bases.get(
                self.char_class, rules.default_hp or 8
            )
            formula = rules.hp_formula.strip() if rules.hp_formula else "class_base * level"
            formula = formula or "class_base * level"
            variables = {"class_base": class_base, "level": self.level}
            hp = max(1, _safe_eval_formula(formula, variables))
            self.hp = hp
            self.max_hp = hp
