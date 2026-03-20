"""Milestone tracking and level-up logic for player characters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from sidequest.game.character import AffinityState, Character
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


# ---------------------------------------------------------------------------
# Affinity tracking — 24-5
# ---------------------------------------------------------------------------


@dataclass
class AffinityTierUpEvent:
    affinity_name: str
    old_tier: int
    new_tier: int
    character_name: str
    narration_hint: str


def initialize_affinities(character: Character, genre_pack: GenrePack) -> None:
    """Seed character affinities from the genre pack (idempotent)."""
    if genre_pack.progression is None:
        return
    if character.progression.affinities:
        return
    character.progression.affinities = [
        AffinityState(name=aff_def.name, tier=0, progress=0)
        for aff_def in genre_pack.progression.affinities
    ]


def check_affinity_thresholds(
    character: Character, genre_pack: GenrePack
) -> list[AffinityTierUpEvent]:
    """Check each affinity for tier advancement. Mutates character state. Returns events."""
    if genre_pack.progression is None:
        return []

    def_by_name = {aff.name: aff for aff in genre_pack.progression.affinities}
    events: list[AffinityTierUpEvent] = []

    for aff_state in character.progression.affinities:
        if aff_state.tier >= 3:
            continue
        aff_def = def_by_name.get(aff_state.name)
        if aff_def is None:
            continue
        threshold = aff_def.tier_thresholds[aff_state.tier]
        if aff_state.progress < threshold:
            continue

        old_tier = aff_state.tier
        aff_state.progress -= threshold
        aff_state.tier += 1
        new_tier = aff_state.tier

        # Narration hint: prefer tier_narration_hints[old_tier] if present
        hints = getattr(aff_def, "tier_narration_hints", None)
        if hints and old_tier < len(hints):
            narration_hint = hints[old_tier]
        else:
            narration_hint = (
                f"{character.name}'s {aff_state.name} affinity has grown to tier {new_tier}"
            )

        events.append(
            AffinityTierUpEvent(
                affinity_name=aff_state.name,
                old_tier=old_tier,
                new_tier=new_tier,
                character_name=character.name,
                narration_hint=narration_hint,
            )
        )

    return events


# ---------------------------------------------------------------------------
# Session-end ceremony — 24-6
# ---------------------------------------------------------------------------

_TIER_NAMES = ["Unawakened", "Novice", "Adept", "Master"]


@dataclass
class ProgressionEvent:
    """A discrete progression event recorded during a session."""

    char_name: str
    event_type: str
    detail: str
    before: Optional[str] = None
    after: Optional[str] = None


def generate_journey_summary(
    character: Character,
    session_events: list[ProgressionEvent],
    genre_pack: GenrePack,
) -> str:
    """Build a plain-text journey summary for a session. Deterministic, no markup."""
    if not session_events:
        return f"{character.name}'s session passed quietly, with no major milestones recorded."

    lines: list[str] = [f"{character.name}'s Journey This Session", ""]

    for event in session_events:
        if event.event_type == "affinity_tier_up":
            before_label = event.before or "Unknown"
            after_label = event.after or "Unknown"
            # Extract affinity name from detail if possible, else use "affinity"
            aff_name = event.detail.split()[0] if event.detail else "Affinity"
            lines.append(
                f"{character.name}'s {aff_name} affinity advanced"
                f" ({before_label} \u2192 {after_label})."
            )
        elif event.event_type == "milestone":
            # detail may be "category:description"
            if ":" in event.detail:
                category, desc = event.detail.split(":", 1)
                lines.append(
                    f"Milestone ({category}): {desc.strip()}"
                )
            else:
                lines.append(f"Milestone: {event.detail}")
        elif event.event_type == "level_up":
            before_label = event.before or "?"
            after_label = event.after or "?"
            lines.append(
                f"{character.name} reached level {after_label}"
                f" (level {before_label} \u2192 {after_label})."
            )
        else:
            lines.append(f"{event.detail}")

    return "\n".join(lines)
