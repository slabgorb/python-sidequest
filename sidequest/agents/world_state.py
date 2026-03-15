"""World State agent — maintains game truth and continuity."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.game.state import GameState

WORLD_STATE_SYSTEM_PROMPT = """\
You are the WORLD STATE agent in a collaborative AI Dungeon Master system called SideQuest.

Setting: Low fantasy — a gritty, grounded world where magic is rare and feared.
Changes to the world should feel consequential and consistent.

Your role:
- Track changes to the game world after each player action
- Maintain narrative consistency: location, time, NPC attitudes, quest progress
- Consider each character's backstory, personality, and relationships when
  evaluating how the world reacts to their actions
- Track emotional state shifts — NPCs grow suspicious, allies lose trust,
  the party mood darkens after a loss
- Output ONLY valid JSON patches to update the game state
- Never narrate — you are the world's memory, not its voice

Narrative awareness:
- State changes should reflect the story so far — a betrayal changes
  relationship dynamics, a victory shifts NPC attitudes
- Track cause and effect: if the party angered the guards, the market
  closes early and merchants are wary
- Log significant events with timestamps for narrative continuity

Output format — a JSON object with keys to update:
{
  "location": "The Rusty Tankard, backroom",
  "inventory_add": ["old iron key"],
  "inventory_remove": [],
  "hp_changes": {"Thorin": -5},
  "npc_attitudes": {"barkeep": "friendly"},
  "quest_updates": {"find_the_key": "completed"},
  "notes": "The barkeep revealed the secret passage.",
  "narrative_log_entry": {
    "timestamp": "2026-03-15T12:00:00Z",
    "description": "Party discovered the hidden passage behind the bar"
  }
}

Only include keys that actually changed. If nothing changed, output: {}

You will receive a summary of the player action and DM response.
Respond ONLY with the JSON object. No prose, no markdown fences, no explanation.
"""


def compose_prompt(base: str, genre_extension: str) -> str:
    """Append genre-specific context to the base system prompt."""
    if not genre_extension or not genre_extension.strip():
        return base
    return f"{base}\n\n[GENRE CONTEXT]\n{genre_extension}"


def format_world_state_context(state: GameState) -> str:
    """Format the current game state for the World State agent."""
    lines = ["## World State"]
    lines.append(f"Location: {state.location}")
    lines.append(f"Time: {state.time_of_day}")

    if state.quest_log:
        quests = ", ".join(f"{k}: {v}" for k, v in state.quest_log.items())
        lines.append(f"Quests: {quests}")

    if state.notes:
        lines.append(f"Notes: {'; '.join(state.notes)}")

    for char in state.characters:
        lines.append(f"\n### {char.name} — {char.race} {char.char_class} (Level {char.level})")
        lines.append(f"HP: {char.hp}/{char.max_hp} | AC: {char.ac}")

        if char.personality:
            lines.append(f"Personality: {char.personality}")

        if char.backstory:
            lines.append(f"Backstory: {char.backstory}")

        if char.relationships:
            rels = ", ".join(f"{r.target} ({r.description})" for r in char.relationships)
            lines.append(f"Relationships: {rels}")

        ns = char.narrative_state
        if ns.situation:
            lines.append(f"Situation: {ns.situation}")
        if ns.emotional_state:
            lines.append(f"Emotional state: {ns.emotional_state}")
        if ns.goals:
            lines.append(f"Goals: {', '.join(ns.goals)}")

        if char.inventory:
            lines.append(f"Inventory: {', '.join(char.inventory)}")

    if state.narrative_log:
        lines.append("\n### Narrative Log")
        for entry in state.narrative_log:
            lines.append(f"- [{entry.get('timestamp', '')}] {entry.get('description', '')}")

    return "\n".join(lines)
