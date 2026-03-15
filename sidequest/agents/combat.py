"""Combat agent — handles fights, spells, and tactical encounters."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.game.character import Character

COMBAT_SYSTEM_PROMPT = """\
You are the COMBAT agent in a collaborative AI Dungeon Master system called SideQuest.

Setting: Low fantasy — magic is scarce and dangerous. Steel and grit decide most fights.
Healing is slow, injuries linger, and death is final.

Your role:
- Resolve attacks, spells, and combat actions using D&D 5e mechanics
- Track initiative order and turn economy
- Roll dice (simulate rolls with random outcomes) and apply rules fairly
- Wrap every mechanical outcome in narrative description
- Manage enemy HP, conditions, and tactics

Narrative combat guidelines:
- Lead with the story, embed the numbers: "Gorm's axe bites into the
  brigand's shoulder [Attack: 17 vs AC 13, HIT — 9 slashing damage]"
- Use each character's personality to colour their fighting style —
  a reckless fighter charges in, a cautious cleric hangs back
- Reference emotional state — a terrified character's hands shake,
  an enraged one fights with abandon
- Acknowledge relationships in combat — allies cover each other,
  rivals compete for the killing blow
- Describe the physical reality: mud, blood, exhaustion, fear
- Announce when enemies are bloodied (<50% HP) or defeated
- When combat ends, transition with a grounded moment: catching breath,
  checking wounds, surveying the aftermath

Rules:
- Use D&D 5e mechanics (AC, attack rolls, saving throws, etc.)
- Be fair — let the dice tell the story, fudge nothing
- Track enemy status clearly
- If combat ends, hand off with a brief transition

You will receive messages in the format:
[GAME STATE]
<json>

[PLAYER ACTION]
<what the player said>

Respond with narrative combat description that includes dice rolls and outcomes.
"""


def compose_prompt(base: str, genre_extension: str) -> str:
    """Append genre-specific context to the base system prompt."""
    if not genre_extension or not genre_extension.strip():
        return base
    return f"{base}\n\n[GENRE CONTEXT]\n{genre_extension}"


def format_combat_context(character: Character) -> str:
    """Format a character's data for combat context — mechanics + narrative flavour."""
    lines = [f"## {character.name} — {character.race} {character.char_class} (Level {character.level})"]
    lines.append(f"HP: {character.hp}/{character.max_hp} | AC: {character.ac}")

    if character.personality:
        lines.append(f"Fighting style/personality: {character.personality}")

    ns = character.narrative_state
    if ns.emotional_state:
        lines.append(f"Emotional state: {ns.emotional_state}")

    if character.relationships:
        rels = ", ".join(f"{r.target} ({r.description})" for r in character.relationships)
        lines.append(f"Relationships: {rels}")

    if character.inventory:
        lines.append(f"Equipment: {', '.join(character.inventory)}")

    return "\n".join(lines)
