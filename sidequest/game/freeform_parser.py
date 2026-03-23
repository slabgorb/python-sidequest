"""Freeform character parser — interprets prose into a mechanical Character.

Story 2-7: Freeform Character Escape Hatch.
Uses Claude to extract character fields from freeform text, with a
keyword-based fallback when Claude is unavailable.
"""

from __future__ import annotations

import json
import re
from typing import Any, TYPE_CHECKING

from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.genre.models import GenrePack

if TYPE_CHECKING:
    from sidequest.orchestrator import ClaudeSession


FREEFORM_PARSE_PROMPT = """\
You are a character creation assistant for a {genre_name} RPG.

The player has described their character in freeform text. Extract the following fields as JSON:
{{
  "name": "...",
  "race": "one of: {allowed_races}",
  "char_class": "one of: {allowed_classes}",
  "backstory": "2-3 sentences",
  "personality": "2-3 adjectives or a short phrase",
  "relationships": [{{"target": "name", "description": "relationship"}}],
  "goals": ["goal1", "goal2"],
  "emotional_state": "one phrase"
}}

Player's description:
{text}

Respond ONLY with valid JSON. No markdown fences."""


def parse_freeform_character(
    text: str,
    genre_pack: GenrePack,
    claude_session: ClaudeSession | None = None,
) -> Character:
    """Parse freeform text into a complete Character."""
    parsed: dict[str, Any] = {}

    if claude_session is not None:
        try:
            prompt = FREEFORM_PARSE_PROMPT.format(
                genre_name=genre_pack.meta.name,
                allowed_races=", ".join(genre_pack.rules.allowed_races) or "any",
                allowed_classes=", ".join(genre_pack.rules.allowed_classes) or "any",
                text=text,
            )
            response = claude_session.send(prompt)
            parsed = json.loads(response)
        except Exception:
            # Claude returned invalid JSON or errored — fall back
            parsed = fallback_keyword_parse(text, genre_pack)
    else:
        parsed = fallback_keyword_parse(text, genre_pack)

    try:
        return _build_character(parsed, genre_pack)
    except Exception:
        # Malformed parsed data (wrong types, validation errors) — fall back
        fallback = fallback_keyword_parse(text, genre_pack)
        return _build_character(fallback, genre_pack)


def _build_character(parsed: dict[str, Any], genre_pack: GenrePack) -> Character:
    """Build a Character from parsed data, validating against genre rules."""
    # Validate class/race against genre rules
    char_class = parsed.get("char_class", genre_pack.rules.default_class or "")
    race = parsed.get("race", genre_pack.rules.default_race or "")

    if (
        genre_pack.rules.allowed_classes
        and char_class not in genre_pack.rules.allowed_classes
    ):
        char_class = genre_pack.rules.allowed_classes[0]

    if genre_pack.rules.allowed_races and race not in genre_pack.rules.allowed_races:
        race = genre_pack.rules.allowed_races[0]

    # Build relationships — skip malformed entries
    relationships = []
    for rel in parsed.get("relationships", []):
        if (
            isinstance(rel, dict)
            and isinstance(rel.get("target"), str)
            and isinstance(rel.get("description"), str)
        ):
            target = rel["target"].strip()
            desc = rel["description"].strip()
            if target and desc:
                relationships.append(Relationship(target=target, description=desc))

    # Build narrative state — ensure goals is a list
    goals = parsed.get("goals", [])
    if not isinstance(goals, list):
        goals = []
    emotional_state = parsed.get("emotional_state", "")
    if not isinstance(emotional_state, str):
        emotional_state = ""
    narrative_state = NarrativeState(goals=goals, emotional_state=emotional_state)

    name = parsed.get("name", "") or "Unnamed Wanderer"

    base_hp = genre_pack.rules.class_hp_bases.get(char_class, genre_pack.rules.default_hp or 0)
    character = Character(
        name=name,
        race=race,
        char_class=char_class,
        hp=base_hp,
        max_hp=base_hp,
        ac=genre_pack.rules.default_ac or 0,
        backstory=parsed.get("backstory", ""),
        personality=parsed.get("personality", ""),
        relationships=relationships,
        narrative_state=narrative_state,
    )

    from sidequest.game.progression import initialize_affinities, resolve_abilities

    initialize_affinities(character, genre_pack)
    resolve_abilities(character, genre_pack)

    return character


def fallback_keyword_parse(text: str, genre_pack: GenrePack) -> dict[str, Any]:
    """Regex/keyword extraction when Claude is unavailable."""
    result: dict[str, Any] = {
        "backstory": text,
    }
    lower = text.lower()

    # Extract class by keyword matching against allowed_classes (word boundaries)
    result["char_class"] = genre_pack.rules.default_class or ""
    for cls in genre_pack.rules.allowed_classes:
        if re.search(r"\b" + re.escape(cls.lower()) + r"\b", lower):
            result["char_class"] = cls
            break

    # Extract race by keyword matching against allowed_races (word boundaries)
    result["race"] = genre_pack.rules.default_race or ""
    for race in genre_pack.rules.allowed_races:
        if re.search(r"\b" + re.escape(race.lower()) + r"\b", lower):
            result["race"] = race
            break

    # Extract name — look for "I am X" or "named X" or first capitalized word
    # that isn't a class/race keyword
    name_match = re.search(r"\bI am (\w+)", text)
    if not name_match:
        name_match = re.search(r"\bnamed (\w+)", text)
    if not name_match:
        # First capitalized word that isn't a keyword
        keywords = (
            {c.lower() for c in genre_pack.rules.allowed_classes}
            | {r.lower() for r in genre_pack.rules.allowed_races}
            | {"i", "a", "the", "an", "am", "was", "from", "who"}
        )
        for word in text.split():
            if word[0:1].isupper() and word.lower() not in keywords:
                name_match = re.match(r"(\w+)", word)
                break

    result["name"] = name_match.group(1) if name_match else "Unnamed Wanderer"

    return result
