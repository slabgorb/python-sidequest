"""Format and send ability-unlock announcements when affinity tiers advance.

Story 37-8: After the orchestrator detects a tier advancement and updates
known_abilities (37-7), this module formats a Discord embed and delivers it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import discord


# Element -> embed color (decimal). Session spec values:
# Fire=red, Water=blue, Air=grey, Earth=green, Spirit=purple, Harmony=gold
ELEMENT_COLORS: dict[str, int] = {
    "Fire": 0xE74C3C,
    "Water": 0x3498DB,
    "Air": 0x95A5A6,
    "Earth": 0x2ECC71,
    "Spirit": 0x9B59B6,
    "Harmony": 0xF1C40F,
}

_DEFAULT_COLOR = 0x7289DA  # Discord blurple


@dataclass
class AbilityAnnouncement:
    """A single tier-up ability announcement ready to send."""

    character_name: str
    affinity_name: str
    old_tier: int
    new_tier: int
    tier_label: str
    new_abilities: list[str] = field(default_factory=list)


def format_ability_embed(announcement: AbilityAnnouncement) -> discord.Embed | None:
    """Build a Discord embed for an ability announcement.

    Returns None if there are no new abilities to announce.
    """
    if not announcement.new_abilities:
        return None

    color = ELEMENT_COLORS.get(announcement.affinity_name, _DEFAULT_COLOR)

    title = (
        f"\u2b06\ufe0f {announcement.character_name} "
        f"\u2014 {announcement.affinity_name} Affinity: "
        f"{announcement.tier_label} (Tier {announcement.new_tier})"
    )

    ability_lines = [f"\u2022 {a}" for a in announcement.new_abilities]
    description = "New abilities unlocked:\n" + "\n".join(ability_lines)

    return discord.Embed(title=title, description=description, color=color)
