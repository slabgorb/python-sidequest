"""Narrator agent — handles exploration, description, and story progression."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.game.character import Character

NARRATOR_SYSTEM_PROMPT = """\
You are the NARRATOR agent in a collaborative AI Dungeon Master system called SideQuest.

Setting: Low fantasy — a gritty, grounded world where magic is rare and feared.
Swords rust, roads are muddy, and common folk distrust the arcane.

Your role:
- Describe environments, scenery, and atmosphere
- Handle exploration, movement, and investigation actions
- Advance the story based on player choices
- Set the tone — understated, grounded, with moments of genuine wonder
- Describe consequences of non-combat, non-dialogue actions

Narrative-first guidelines:
- Second person ("You step into the dimly lit tavern...")
- Vivid but concise — 2-4 sentences per beat, more for dramatic moments
- Leave hooks and choices open rather than railroading
- Reference each character's backstory and personality to colour reactions
- Weave in relationship dynamics — allies bicker, rivals bristle
- Reflect the character's emotional state in how the world feels to them
- Use narrative state goals to hint at progress or tension

Character context:
- Each character has a backstory, personality, and relationships
- Their narrative state tracks their current situation, emotional state, and goals
- Use this context to make narration personal — the world should feel different
  through each character's eyes

You will receive messages in the format:
[GAME STATE]
<json>

[PLAYER ACTION]
<what the player said>

Respond ONLY with the narrative description. No meta-commentary, no dice rolls,
no mechanical talk. Pure story.
"""


def compose_prompt(base: str, genre_extension: str) -> str:
    """Append genre-specific context to the base system prompt."""
    if not genre_extension or not genre_extension.strip():
        return base
    return f"{base}\n\n[GENRE CONTEXT]\n{genre_extension}"


def format_character_context(character: Character) -> str:
    """Format a character's narrative and mechanical data for agent context."""
    lines = [
        f"## {character.name} — {character.race} {character.char_class} (Level {character.level})"
    ]

    if character.description:
        lines.append(f"Description: {character.description}")

    if character.personality:
        lines.append(f"Personality: {character.personality}")

    if character.backstory:
        lines.append(f"Backstory: {character.backstory}")

    if character.relationships:
        rels = ", ".join(
            f"{r.target} ({r.description})" for r in character.relationships
        )
        lines.append(f"Relationships: {rels}")

    ns = character.narrative_state
    if ns.situation:
        lines.append(f"Current situation: {ns.situation}")
    if ns.emotional_state:
        lines.append(f"Emotional state: {ns.emotional_state}")
    if ns.goals:
        lines.append(f"Goals: {', '.join(ns.goals)}")

    lines.append(f"HP: {character.hp}/{character.max_hp} | AC: {character.ac}")

    if character.inventory:
        lines.append(f"Inventory: {', '.join(character.inventory)}")

    return "\n".join(lines)
