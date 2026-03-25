"""Milestone tracking and level-up logic for player characters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from sidequest.game.character import AffinityState, Character
from sidequest.genre.models import GenrePack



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
    base = genre_pack.rules.class_hp_bases.get(character.char_class, genre_pack.rules.default_hp or 8)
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
    """Seed character affinities from the genre pack (idempotent).

    If the character has a primary_affinity set (from chargen element choice),
    only that affinity is initialized. Otherwise all affinities are seeded.
    """
    if genre_pack.progression is None:
        return
    if character.progression.affinities:
        return
    primary = getattr(character, "primary_affinity", "")
    if primary and primary.lower() != "none":
        # Filter to chosen affinity only
        character.progression.affinities = [
            AffinityState(name=aff_def.name, tier=0, progress=0)
            for aff_def in genre_pack.progression.affinities
            if aff_def.name.lower() == primary.lower()
        ]
    else:
        # No element chosen (e.g. "none") — seed all affinities
        character.progression.affinities = [
            AffinityState(name=aff_def.name, tier=0, progress=0)
            for aff_def in genre_pack.progression.affinities
        ]


def resolve_abilities(character: Character, genre_pack: GenrePack) -> None:
    """Populate known_abilities from genre pack unlock data for current tiers."""
    from sidequest.genre.models import AbilityDefinition

    if genre_pack.progression is None:
        return

    def_by_name = {aff.name: aff for aff in genre_pack.progression.affinities}
    ability_names: list[str] = []
    ability_details: list[AbilityDefinition] = []

    for aff_state in character.progression.affinities:
        aff_def = def_by_name.get(aff_state.name)
        if aff_def is None:
            continue
        for tier in range(aff_state.tier + 1):
            tier_unlock = aff_def.unlocks.get(f"tier_{tier}")
            if tier_unlock is not None:
                for ability in tier_unlock.abilities:
                    if isinstance(ability, AbilityDefinition):
                        ability_names.append(ability.name)
                        ability_details.append(ability)
                    else:
                        ability_names.append(ability)

    character.known_abilities = sorted(set(ability_names))
    if ability_details:
        character.known_ability_details = ability_details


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


def resolve_abilities(character: Character, genre_pack: GenrePack) -> list[str]:
    """Return all abilities the character has earned based on affinity tiers."""
    from sidequest.genre.models import AbilityDefinition

    if genre_pack.progression is None:
        return []

    def_by_name = {aff.name: aff for aff in genre_pack.progression.affinities}
    abilities: list[str] = []
    ability_details: list[AbilityDefinition] = []

    for aff_state in character.progression.affinities:
        aff_def = def_by_name.get(aff_state.name)
        if aff_def is None:
            continue

        unlocks = getattr(aff_def, "unlocks", None)
        if unlocks is None:
            unlocks = aff_def.model_extra.get("unlocks") if hasattr(aff_def, "model_extra") else None
        if not unlocks:
            continue

        for tier_idx in range(aff_state.tier + 1):
            tier_key = f"tier_{tier_idx}"
            tier_data = unlocks.get(tier_key)
            if tier_data:
                # tier_data may be a TierUnlock Pydantic model or a dict
                tier_abilities = getattr(tier_data, "abilities", None) or (
                    tier_data.get("abilities", []) if isinstance(tier_data, dict) else []
                )
                for ability in tier_abilities:
                    if isinstance(ability, AbilityDefinition):
                        abilities.append(ability.name)
                        ability_details.append(ability)
                    else:
                        abilities.append(ability)

    # Populate character.known_abilities with resolved abilities
    for ability in abilities:
        if ability not in character.known_abilities:
            character.known_abilities.append(ability)

    # Populate rich ability details when available
    if ability_details:
        character.known_ability_details = ability_details

    return abilities


def update_abilities_on_tier_up(
    character: Character,
    event: AffinityTierUpEvent,
    genre_pack: GenrePack,
) -> list[str]:
    """Add new tier's abilities to character.known_abilities. Returns new abilities."""
    if genre_pack.progression is None:
        return []

    # Find the affinity definition
    aff_def = None
    for a in genre_pack.progression.affinities:
        if a.name == event.affinity_name:
            aff_def = a
            break
    if aff_def is None:
        return []

    # Get unlocks from extra fields
    unlocks = getattr(aff_def, "unlocks", None)
    if unlocks is None:
        # Try extra fields (Pydantic extra="allow")
        unlocks = aff_def.__dict__.get("unlocks") or aff_def.model_extra.get("unlocks") if hasattr(aff_def, "model_extra") else None
    if not unlocks:
        return []

    tier_key = f"tier_{event.new_tier}"
    tier_data = unlocks.get(tier_key)
    if not tier_data:
        return []

    # tier_data may be a TierUnlock Pydantic model or a dict
    abilities = getattr(tier_data, "abilities", None) or (
        tier_data.get("abilities", []) if isinstance(tier_data, dict) else []
    )
    new_abilities = [a for a in abilities if a not in character.known_abilities]
    character.known_abilities.extend(new_abilities)
    return new_abilities


# ---------------------------------------------------------------------------
# Item evolution — 24-7
# ---------------------------------------------------------------------------


@dataclass
class ItemEvolutionEvent:
    """Result of a single evolve_item() call."""

    item_name: str
    old_power: int
    new_power: int
    lore_added: str
    new_name: Optional[str] = None


@dataclass
class EvolveEvent:
    """A single phase event produced by evolve_items()."""

    phase: str          # "naming" or "power_up"
    item_id: str
    lore_entry: str
    power_delta: int = 0


def evolve_item(
    item: object,
    power_level_delta: int,
    lore_entry: str,
    new_name: Optional[str] = None,
) -> ItemEvolutionEvent:
    """Imperatively evolve a single item: bump power_level, append lore, optionally rename."""
    old_name = item.name  # type: ignore[attr-defined]
    old_power = item.power_level  # type: ignore[attr-defined]
    new_power = min(10, old_power + power_level_delta)
    item.power_level = new_power  # type: ignore[attr-defined]

    # Append lore
    existing_lore = item.lore  # type: ignore[attr-defined]
    if existing_lore:
        item.lore = existing_lore + " " + lore_entry  # type: ignore[attr-defined]
    else:
        item.lore = lore_entry  # type: ignore[attr-defined]

    # Rename if requested
    if new_name is not None:
        item.name = new_name  # type: ignore[attr-defined]

    # Bump narrative_weight
    current_nw = item.narrative_weight  # type: ignore[attr-defined]
    item.narrative_weight = min(1.0, current_nw + 0.1)  # type: ignore[attr-defined]

    return ItemEvolutionEvent(
        item_name=old_name,
        old_power=old_power,
        new_power=new_power,
        lore_added=lore_entry,
        new_name=new_name,
    )


def evolve_items(character: Character, genre_pack: GenrePack) -> list[EvolveEvent]:
    """Check all items in character's inventory against evolution thresholds.

    Fires naming phase (adds 'named' tag + lore) and power-up phase (increments
    power_level, adds 'power_up' tag) when thresholds are met. Returns events list.
    """
    if genre_pack.progression is None:
        return []

    cfg = genre_pack.progression.item_evolution
    naming_threshold = cfg.naming_threshold
    power_up_threshold = cfg.power_up_threshold

    events: list[EvolveEvent] = []

    for item in character.inventory.items:
        nw = item.narrative_weight

        # Naming phase — gate is the 'named' tag
        if nw >= naming_threshold and "named" not in item.tags:
            lore_entry = f"Proven {item.name}"
            if item.lore:
                item.lore = item.lore + " " + lore_entry
            else:
                item.lore = lore_entry
            item.tags = list(item.tags) + ["named"]
            events.append(EvolveEvent(
                phase="naming",
                item_id=item.id,
                lore_entry=lore_entry,
                power_delta=0,
            ))

        # Power-up phase — gate is the 'power_up' tag
        if nw >= power_up_threshold and "power_up" not in item.tags:
            old_power = item.power_level
            new_power = min(10, old_power + 1)
            power_delta = new_power - old_power
            item.power_level = new_power
            item.tags = list(item.tags) + ["power_up"]
            events.append(EvolveEvent(
                phase="power_up",
                item_id=item.id,
                lore_entry="",
                power_delta=power_delta,
            ))

    return events


# ---------------------------------------------------------------------------
# Wealth descriptors — 24-8
# ---------------------------------------------------------------------------

_FALLBACK_WEALTH_LABEL = "Of modest means"


def wealth_descriptor(gold: int, genre_pack: GenrePack) -> str:
    """Return the wealth tier label for a given gold amount."""
    if genre_pack.progression is None or not genre_pack.progression.wealth_tiers:
        return "unknown"
    for tier in genre_pack.progression.wealth_tiers:
        if tier.max_gold is None:
            return tier.label  # uncapped top tier
        if gold <= tier.max_gold:
            return tier.label
    # Shouldn't reach here if tiers are well-formed, but fallback to last tier
    return genre_pack.progression.wealth_tiers[-1].label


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
            aff_name = event.detail.split()[0] if event.detail and event.detail.strip() else "Affinity"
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
