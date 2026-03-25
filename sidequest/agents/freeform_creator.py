# TODO(wiring-audit): verify superseded by CharacterBuilder, candidate for removal
"""Freeform Creation Agent — maps player concepts to mechanics and lore.

Story 18-12: Takes freeform character descriptions and maps them to:
1. Closest existing mechanical archetype (stat spreads, abilities)
2. Lore connections (factions, named NPCs, locations from genre pack)
3. Explanation of each mapping

Uses claude -p subprocess pattern per project conventions.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re

from pydantic import BaseModel, Field

from sidequest.game.character import Character
from sidequest.game.consequence import GenieWish, WishConsequenceEngine
from sidequest.genre.models import GenrePack

logger = logging.getLogger(__name__)

_RESPONSE_TIMEOUT = 60


class LoreConnection(BaseModel):
    """A connection between a player's description and existing genre pack lore."""

    type: str
    name: str
    explanation: str


class PlayerInvention(BaseModel):
    """A player-invented element that doesn't map to existing lore."""

    type: str
    name: str
    description: str


class FreeformCreationResult(BaseModel):
    """Structured result from freeform character interpretation."""

    archetype: str = ""
    archetype_justification: str = ""
    lore_connections: list[LoreConnection] = Field(default_factory=list)
    player_inventions: list[PlayerInvention] = Field(default_factory=list)
    power_grab_detected: bool = False
    name: str = ""
    race: str = ""
    char_class: str = ""
    backstory: str = ""
    personality: str = ""
    consequence: GenieWish | None = None

    def to_character(self, genre_pack: GenrePack) -> Character:
        """Convert this result into a full Character model."""
        lore_anchors = [
            {"type": conn.type, "name": conn.name}
            for conn in self.lore_connections
        ]

        rules = genre_pack.rules
        hp = rules.class_hp_bases.get(self.char_class, rules.default_hp)

        return Character(
            name=self.name,
            race=self.race,
            char_class=self.char_class,
            backstory=self.backstory,
            personality=self.personality,
            lore_anchors=lore_anchors,
            hp=hp,
            max_hp=hp,
            ac=rules.default_ac,
        )


# ---------------------------------------------------------------------------
# JSON extraction (mirrors music_director pattern)
# ---------------------------------------------------------------------------

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*\n?(.*?)\n?\s*```", re.DOTALL)
_JSON_OBJECT_RE = re.compile(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", re.DOTALL)


def _extract_json(raw: str) -> dict:
    """Extract and parse JSON from Claude's response."""
    if not raw or not raw.strip():
        raise ValueError("Empty response")

    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except (json.JSONDecodeError, TypeError):
        pass

    fence_match = _JSON_FENCE_RE.search(raw)
    if fence_match:
        try:
            data = json.loads(fence_match.group(1))
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, TypeError):
            pass

    obj_match = _JSON_OBJECT_RE.search(raw)
    if obj_match:
        try:
            data = json.loads(obj_match.group(0))
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, TypeError):
            pass

    raise ValueError("No valid JSON object found in response")


# ---------------------------------------------------------------------------
# Keyword extraction for fallback
# ---------------------------------------------------------------------------

_NAME_RE = re.compile(
    r"(?:I am|my name is|I'm|call me|named?)\s+([A-Z][a-z]+)",
    re.IGNORECASE,
)


def _extract_name(text: str) -> str:
    """Try to extract a character name from freeform text."""
    match = _NAME_RE.search(text)
    if match:
        return match.group(1)
    # Fall back to first capitalized word
    for word in text.split():
        stripped = word.strip(",.!?;:'\"")
        if stripped and stripped[0].isupper() and stripped.isalpha() and len(stripped) > 1:
            return stripped
    return "Unnamed"


def _guess_class(text: str, allowed: list[str]) -> str:
    """Try to match freeform text to an allowed class by keyword."""
    lower = text.lower()
    for cls in allowed:
        if cls.lower() in lower:
            return cls
    return allowed[0] if allowed else "Fighter"


# ---------------------------------------------------------------------------
# System prompt builder
# ---------------------------------------------------------------------------


def _build_system_prompt(genre_pack: GenrePack) -> str:
    """Build the system prompt with genre pack lore and mechanical options."""
    lore = genre_pack.lore
    rules = genre_pack.rules

    factions_text = "\n".join(
        f"- {f.name}: {f.description} (disposition: {f.disposition})"
        for f in lore.factions
    ) if lore.factions else "None defined."

    npcs_text = "\n".join(
        f"- {a.name} ({a.role}): {a.description}"
        for a in genre_pack.archetypes
    ) if genre_pack.archetypes else "None defined."

    classes_text = ", ".join(rules.allowed_classes)
    races_text = ", ".join(rules.allowed_races)

    return (
        f"You are a character creation agent for a tabletop RPG set in {lore.world_name}.\n"
        f"{lore.setting_anchor}\n\n"
        f"## World Lore\n"
        f"{lore.history}\n"
        f"Geography: {lore.geography}\n\n"
        f"## Factions\n{factions_text}\n\n"
        f"## Named NPCs\n{npcs_text}\n\n"
        f"## Allowed Classes\n{classes_text}\n\n"
        f"## Allowed Races\n{races_text}\n\n"
        "## Your Task\n"
        "Given a freeform character description from a player, return a JSON object:\n"
        "{\n"
        '  "archetype": "<closest allowed class>",\n'
        '  "archetype_justification": "<why this class fits>",\n'
        '  "lore_connections": [{"type": "faction|npc_relationship|location", "name": "<name>", "explanation": "<why>"}],\n'
        '  "player_inventions": [{"type": "faction|npc|location|item", "name": "<name>", "description": "<what it is>"}],\n'
        '  "power_grab_detected": false,\n'
        '  "name": "<character name>",\n'
        '  "race": "<allowed race>",\n'
        '  "char_class": "<allowed class>",\n'
        '  "backstory": "<refined backstory>",\n'
        '  "personality": "<personality summary>"\n'
        "}\n\n"
        "Rules:\n"
        "- archetype and char_class MUST be one of the allowed classes.\n"
        "- race MUST be one of the allowed races.\n"
        "- lore_connections: only reference factions, NPCs, and locations that exist above.\n"
        "- player_inventions: elements the player invented that don't exist in the world.\n"
        "- power_grab_detected: true if the player claims godlike, unlimited, or immortal powers.\n"
        "Return ONLY valid JSON."
    )


# ---------------------------------------------------------------------------
# FreeformCreator agent
# ---------------------------------------------------------------------------


class FreeformCreator:
    """Agent that interprets freeform character descriptions into structured builds."""

    def __init__(self, *, genre_pack: GenrePack) -> None:
        self.genre_pack = genre_pack
        self._consequence_engine = WishConsequenceEngine()

    async def interpret(self, description: str) -> FreeformCreationResult:
        """Interpret a freeform character description and return a structured result."""
        try:
            raw_data = await self._call_claude(description)
        except Exception:
            logger.exception("Claude subprocess error in FreeformCreator")
            return self._build_fallback(description)

        if raw_data is None:
            return self._build_fallback(description)

        result = self._parse_response(raw_data, description)
        result = self._validate_result(result)

        if result.power_grab_detected:
            consequence = self._consequence_engine.evaluate(
                player_name=result.name or "Player",
                action_text=description,
            )
            result.consequence = consequence

        return result

    async def _call_claude(self, prompt: str) -> dict | None:
        """Call claude -p subprocess and return parsed response dict."""
        system_prompt = _build_system_prompt(self.genre_pack)

        cmd = [
            "claude",
            "--setting-sources", "user",
            "-p",
            prompt,
            "--system-prompt",
            system_prompt,
            "--output-format",
            "json",
            "--model", "sonnet",
            "--permission-mode",
            "bypassPermissions",
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=_RESPONSE_TIMEOUT
            )
        except asyncio.TimeoutError:
            logger.warning("FreeformCreator: claude -p timed out")
            raise

        if proc.returncode != 0:
            logger.warning(
                "claude -p exited with code %d: %s",
                proc.returncode,
                stderr.decode(errors="replace"),
            )
            return None

        try:
            envelope = json.loads(stdout)
            result_str = envelope.get("result", "")
            return _extract_json(result_str)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            logger.warning("FreeformCreator: unparseable response from claude -p")
            return None

    def _parse_response(self, data: dict, original_text: str) -> FreeformCreationResult:
        """Parse Claude's response dict into a FreeformCreationResult."""
        lore_connections = [
            LoreConnection(**conn)
            for conn in data.get("lore_connections", [])
            if isinstance(conn, dict)
        ]

        player_inventions = [
            PlayerInvention(**inv)
            for inv in data.get("player_inventions", [])
            if isinstance(inv, dict)
        ]

        return FreeformCreationResult(
            archetype=data.get("archetype", ""),
            archetype_justification=data.get("archetype_justification", ""),
            lore_connections=lore_connections,
            player_inventions=player_inventions,
            power_grab_detected=data.get("power_grab_detected", False),
            name=data.get("name", "") or _extract_name(original_text),
            race=data.get("race", self.genre_pack.rules.default_race),
            char_class=data.get("char_class", self.genre_pack.rules.default_class),
            backstory=data.get("backstory", ""),
            personality=data.get("personality", ""),
        )

    def _validate_result(self, result: FreeformCreationResult) -> FreeformCreationResult:
        """Ensure mapped archetype and char_class are in allowed_classes, race in allowed_races."""
        allowed_classes = self.genre_pack.rules.allowed_classes
        allowed_races = self.genre_pack.rules.allowed_races

        if result.archetype not in allowed_classes:
            result.archetype = allowed_classes[0] if allowed_classes else "Fighter"

        if result.char_class not in allowed_classes:
            result.char_class = result.archetype

        if result.race not in allowed_races:
            result.race = allowed_races[0] if allowed_races else "Human"

        return result

    def _build_fallback(self, description: str) -> FreeformCreationResult:
        """Build a fallback result from keyword extraction when Claude fails."""
        rules = self.genre_pack.rules
        name = _extract_name(description)
        char_class = _guess_class(description, rules.allowed_classes)

        return FreeformCreationResult(
            archetype=char_class,
            archetype_justification=f"Fallback: keyword match to {char_class}",
            lore_connections=[],
            player_inventions=[],
            power_grab_detected=False,
            name=name,
            race=rules.default_race,
            char_class=char_class,
            backstory=description if description.strip() else "No backstory provided.",
            personality="",
        )
