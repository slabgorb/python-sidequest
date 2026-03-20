"""Milestone tracking and level-up logic for player characters."""

from __future__ import annotations

from dataclasses import dataclass, field

from sidequest.game.character import Character
from sidequest.genre.models import GenrePack

_HP_BY_CLASS = {
    "Fighter": 10,
    "Barbarian": 12,
    "Wizard": 6,
    "Rogue": 8,
    "Cleric": 8,
    "Ranger": 10,
    "Paladin": 10,
    "Bard": 8,
    "Sorcerer": 6,
    "Warlock": 8,
    "Druid": 8,
    "Monk": 8,
}


@dataclass
class LevelUpEvent:
    old_level: int
    new_level: int
    hp_delta: int
    stat_point: int = field(default=1)


def record_milestone(
    character: Character,
    category: str,
    justification: str,
    genre_pack: GenrePack,
) -> None:
    """Append a milestone to character progression after validating the category."""
    valid = genre_pack.progression.milestone_categories if genre_pack.progression else []
    if category not in valid:
        raise ValueError(
            f"Invalid milestone category '{category}'. Valid categories: {valid}"
        )
    character.progression.milestones.append(f"{category}:{justification}")
    character.progression.milestone_count += 1


def check_milestone_level_up(
    character: Character,
    genre_pack: GenrePack,
) -> LevelUpEvent | None:
    """Level up the character if milestone threshold is met. Returns event or None."""
    if genre_pack.progression is None:
        return None
    prog = genre_pack.progression
    if character.level >= prog.max_level:
        return None
    if character.progression.milestone_count < prog.milestones_per_level:
        return None

    old_level = character.level
    new_level = old_level + 1
    base = _HP_BY_CLASS.get(character.char_class, 8)
    old_max_hp = base * old_level
    new_max_hp = base * new_level
    hp_delta = new_max_hp - old_max_hp

    character.level = new_level
    character.max_hp = new_max_hp
    character.hp = min(character.hp + hp_delta, character.max_hp)
    character.progression.milestone_count = 0

    return LevelUpEvent(old_level=old_level, new_level=new_level, hp_delta=hp_delta)
