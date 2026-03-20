"""Tests for Freeform Character Escape Hatch.

Story 2-7: Freeform Character Escape Hatch (3pts)
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Freeform character description — full prose produces a mechanically complete Character
  AC2: Standalone parse function — parse_freeform_character(text, genre_pack) callable standalone
  AC3: Claude agent interpretation — extracts name, race, class, backstory, personality, etc.
  AC4: Genre rule validation — banned class/race remapped to closest allowed alternative
  AC5: Stats from class — generated with ability priorities inferred from class
  AC6: Pydantic validation — returned Character passes model validation
  AC7: Fallback parser — regex/keyword extraction when Claude unavailable
"""

import json
from unittest.mock import MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    StatGenMethod,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_genre_pack(
    *,
    allowed_classes: list[str] | None = None,
    allowed_races: list[str] | None = None,
) -> GenrePack:
    """Build a minimal GenrePack for freeform parser testing."""
    if allowed_classes is None:
        allowed_classes = ["Fighter", "Ranger", "Rogue", "Cleric"]
    if allowed_races is None:
        allowed_races = ["Human", "Dwarf", "Elf", "Halfling"]

    return GenrePack(
        meta=PackMeta(name="test_pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(
            stat_generation=StatGenMethod.POINT_BUY,
            point_buy_budget=27,
            allowed_classes=allowed_classes,
            allowed_races=allowed_races,
            default_class="Fighter",
            default_race="Human",
            default_hp=10,
            default_ac=10,
            class_hp_bases={"Fighter": 10, "Ranger": 10, "Rogue": 8, "Cleric": 8},
            ability_score_names=["STR", "DEX", "CON", "INT", "WIS", "CHA"],
        ),
        prompts=PromptExtensions(),
        char_creation=[],
    )


def _mock_claude_response(data: dict) -> str:
    """Create a mock Claude JSON response string."""
    return json.dumps(data)


@pytest.fixture
def genre_pack() -> GenrePack:
    return _make_genre_pack()


@pytest.fixture
def low_fantasy_pack() -> GenrePack:
    return _make_genre_pack(
        allowed_classes=[
            "Fighter",
            "Ranger",
            "Rogue",
            "Cleric",
            "Druid",
            "Bard",
            "Barbarian",
            "Monk",
        ],
        allowed_races=["Human", "Dwarf", "Elf", "Halfling"],
    )


VALID_CLAUDE_RESPONSE = {
    "name": "Kael",
    "race": "Human",
    "char_class": "Ranger",
    "backstory": "Raised by wolves in the northern wastes. Scarred but resilient.",
    "personality": "Quiet, watchful, fiercely loyal",
    "relationships": [{"target": "The Wolf Mother", "description": "Adoptive parent"}],
    "goals": ["Find the pack that raised him", "Protect the wild places"],
    "emotional_state": "Haunted but determined",
}


# ---------------------------------------------------------------------------
# AC2: Standalone parse function — importable and callable
# ---------------------------------------------------------------------------


class TestParseFreeformImportable:
    """parse_freeform_character should be importable and callable standalone."""

    def test_parse_freeform_character_importable(self):
        from sidequest.game.freeform_parser import parse_freeform_character

        assert callable(parse_freeform_character)

    def test_parse_freeform_character_signature(self, genre_pack):
        """Should accept (text, genre_pack) and optional claude_session."""
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, a scarred ranger raised by wolves",
            genre_pack,
            claude_session=mock_session,
        )
        assert isinstance(result, Character)

    def test_fallback_keyword_parse_importable(self):
        from sidequest.game.freeform_parser import fallback_keyword_parse

        assert callable(fallback_keyword_parse)


# ---------------------------------------------------------------------------
# AC1/AC3: Claude interpretation — extracts fields from prose
# ---------------------------------------------------------------------------


class TestClaudeInterpretation:
    """parse_freeform_character uses Claude to extract character fields."""

    def test_extracts_name_from_claude_response(self, genre_pack):
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, a scarred ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.name == "Kael"

    def test_extracts_race_from_claude_response(self, genre_pack):
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, a scarred ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.race == "Human"

    def test_extracts_class_from_claude_response(self, genre_pack):
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, a scarred ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.char_class == "Ranger"

    def test_extracts_backstory(self, genre_pack):
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, a scarred ranger raised by wolves",
            genre_pack,
            claude_session=mock_session,
        )
        assert "wolves" in result.backstory.lower()

    def test_extracts_personality(self, genre_pack):
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, a scarred ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.personality != ""

    def test_extracts_relationships(self, genre_pack):
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, raised by the Wolf Mother",
            genre_pack,
            claude_session=mock_session,
        )
        assert len(result.relationships) >= 1
        assert any("Wolf" in r.target for r in result.relationships)

    def test_extracts_goals(self, genre_pack):
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, seeking the pack that raised me",
            genre_pack,
            claude_session=mock_session,
        )
        assert len(result.narrative_state.goals) >= 1

    def test_extracts_emotional_state(self, genre_pack):
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, haunted by the past",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.narrative_state.emotional_state != ""

    def test_sends_prompt_to_claude(self, genre_pack):
        """Should actually call claude_session.send() with the prompt."""
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        parse_freeform_character(
            "I am Kael, a scarred ranger",
            genre_pack,
            claude_session=mock_session,
        )
        mock_session.send.assert_called_once()
        prompt_sent = mock_session.send.call_args[0][0]
        assert "Kael" in prompt_sent or "ranger" in prompt_sent.lower()


# ---------------------------------------------------------------------------
# AC4: Genre rule validation — banned class/race remapped
# ---------------------------------------------------------------------------


class TestGenreRuleValidation:
    """Extracted class/race must be validated against genre pack rules."""

    def test_banned_class_remapped_to_allowed(self, genre_pack):
        """Wizard not in allowed_classes → should pick closest allowed."""
        from sidequest.game.freeform_parser import parse_freeform_character

        response_with_wizard = {**VALID_CLAUDE_RESPONSE, "char_class": "Wizard"}
        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(response_with_wizard)

        result = parse_freeform_character(
            "I am a powerful wizard",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.char_class in genre_pack.rules.allowed_classes
        assert result.char_class != "Wizard"

    def test_banned_race_remapped_to_allowed(self, genre_pack):
        """Tiefling not in allowed_races → should pick closest allowed."""
        from sidequest.game.freeform_parser import parse_freeform_character

        response_with_tiefling = {**VALID_CLAUDE_RESPONSE, "race": "Tiefling"}
        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(response_with_tiefling)

        result = parse_freeform_character(
            "I am a tiefling outcast",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.race in genre_pack.rules.allowed_races
        assert result.race != "Tiefling"

    def test_allowed_class_passes_through(self, genre_pack):
        """Fighter is allowed → should remain Fighter."""
        from sidequest.game.freeform_parser import parse_freeform_character

        response_fighter = {**VALID_CLAUDE_RESPONSE, "char_class": "Fighter"}
        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(response_fighter)

        result = parse_freeform_character(
            "I am a battle-hardened fighter",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.char_class == "Fighter"

    def test_allowed_race_passes_through(self, genre_pack):
        """Dwarf is allowed → should remain Dwarf."""
        from sidequest.game.freeform_parser import parse_freeform_character

        response_dwarf = {**VALID_CLAUDE_RESPONSE, "race": "Dwarf"}
        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(response_dwarf)

        result = parse_freeform_character(
            "I am a dwarven smith",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.race == "Dwarf"

    def test_empty_allowed_lists_accept_anything(self):
        """Empty allowed_classes/races means no restrictions."""
        from sidequest.game.freeform_parser import parse_freeform_character

        pack = _make_genre_pack(allowed_classes=[], allowed_races=[])
        response_exotic = {
            **VALID_CLAUDE_RESPONSE,
            "char_class": "Wizard",
            "race": "Tiefling",
        }
        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(response_exotic)

        result = parse_freeform_character(
            "I am a tiefling wizard",
            pack,
            claude_session=mock_session,
        )
        assert result.char_class == "Wizard"
        assert result.race == "Tiefling"


# ---------------------------------------------------------------------------
# AC5: Stats from class — generated with class-appropriate priorities
# ---------------------------------------------------------------------------


class TestStatsGeneration:
    """Stats should be generated using Character model's class-based HP defaults."""

    def test_stats_generated_for_character(self, genre_pack):
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, a ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.hp > 0
        assert result.max_hp > 0

    def test_ranger_hp_matches_class(self, genre_pack):
        """Ranger should get Ranger-appropriate HP (10 at level 1)."""
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, a ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.char_class == "Ranger"
        assert result.hp == 10

    def test_fighter_hp_matches_class(self, genre_pack):
        """Fighter should get Fighter-appropriate HP (10 at level 1)."""
        from sidequest.game.freeform_parser import parse_freeform_character

        response = {**VALID_CLAUDE_RESPONSE, "char_class": "Fighter"}
        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(response)

        result = parse_freeform_character(
            "I am a battle-hardened fighter",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.char_class == "Fighter"
        assert result.hp == 10

    def test_rogue_hp_matches_class(self, genre_pack):
        """Rogue should get Rogue-appropriate HP (8 at level 1)."""
        from sidequest.game.freeform_parser import parse_freeform_character

        response = {**VALID_CLAUDE_RESPONSE, "char_class": "Rogue"}
        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(response)

        result = parse_freeform_character(
            "I am a sneaky rogue",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.char_class == "Rogue"
        assert result.hp == 8


# ---------------------------------------------------------------------------
# AC6: Pydantic validation — returned Character is valid
# ---------------------------------------------------------------------------


class TestPydanticValidation:
    """Returned Character must pass Pydantic model validation."""

    def test_returned_character_is_valid_model(self, genre_pack):
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, a scarred ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert isinstance(result, Character)
        assert result.name  # not empty
        assert result.char_class  # not empty
        assert result.race  # not empty

    def test_character_has_correct_type_fields(self, genre_pack):
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, a ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert isinstance(result.name, str)
        assert isinstance(result.backstory, str)
        assert isinstance(result.personality, str)
        assert isinstance(result.relationships, list)
        assert isinstance(result.hp, int)


# ---------------------------------------------------------------------------
# AC7: Fallback parser — keyword extraction when Claude unavailable
# ---------------------------------------------------------------------------


class TestFallbackParser:
    """When Claude is unavailable, regex/keyword parser extracts what it can."""

    def test_fallback_when_no_session(self, genre_pack):
        """No claude_session → uses fallback parser."""
        from sidequest.game.freeform_parser import parse_freeform_character

        result = parse_freeform_character(
            "I am Kael the ranger from the northern wastes",
            genre_pack,
            claude_session=None,
        )
        assert isinstance(result, Character)
        assert result.name != ""

    def test_fallback_when_session_raises(self, genre_pack):
        """Claude session raises → falls back gracefully."""
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.side_effect = TimeoutError("Claude timed out")

        result = parse_freeform_character(
            "I am Kael the ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert isinstance(result, Character)

    def test_fallback_extracts_name(self, genre_pack):
        """Fallback should extract capitalized name from text."""
        from sidequest.game.freeform_parser import fallback_keyword_parse

        result = fallback_keyword_parse(
            "I am Kael, a scarred ranger",
            genre_pack,
        )
        assert result["name"] == "Kael"

    def test_fallback_extracts_class_keyword(self, genre_pack):
        """Fallback should match class keywords against allowed_classes."""
        from sidequest.game.freeform_parser import fallback_keyword_parse

        result = fallback_keyword_parse(
            "Kael the ranger from the north",
            genre_pack,
        )
        assert result["char_class"] == "Ranger"

    def test_fallback_extracts_race_keyword(self, genre_pack):
        """Fallback should match race keywords against allowed_races."""
        from sidequest.game.freeform_parser import fallback_keyword_parse

        result = fallback_keyword_parse(
            "a dwarf fighter named Thorin",
            genre_pack,
        )
        assert result["race"] == "Dwarf"

    def test_fallback_defaults_when_no_match(self, genre_pack):
        """When no keywords match, defaults to Human Fighter."""
        from sidequest.game.freeform_parser import fallback_keyword_parse

        result = fallback_keyword_parse(
            "a mysterious wanderer",
            genre_pack,
        )
        assert result["race"] in genre_pack.rules.allowed_races
        assert result["char_class"] in genre_pack.rules.allowed_classes

    def test_fallback_case_insensitive(self, genre_pack):
        """Keyword matching should be case-insensitive."""
        from sidequest.game.freeform_parser import fallback_keyword_parse

        result = fallback_keyword_parse(
            "I am a DWARF FIGHTER",
            genre_pack,
        )
        assert result["race"] == "Dwarf"
        assert result["char_class"] == "Fighter"

    def test_fallback_minimal_input(self, genre_pack):
        """Minimal input 'a dwarf fighter' should produce valid result."""
        from sidequest.game.freeform_parser import parse_freeform_character

        result = parse_freeform_character(
            "a dwarf fighter",
            genre_pack,
            claude_session=None,
        )
        assert isinstance(result, Character)
        assert result.race == "Dwarf"
        assert result.char_class == "Fighter"

    def test_fallback_stores_original_text_as_backstory(self, genre_pack):
        """Fallback should use the original text as backstory."""
        from sidequest.game.freeform_parser import fallback_keyword_parse

        text = "I grew up on the streets of Waterdeep, a halfling rogue"
        result = fallback_keyword_parse(text, genre_pack)
        assert result.get("backstory") == text or text in result.get("backstory", "")


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and error handling."""

    def test_claude_returns_invalid_json(self, genre_pack):
        """Invalid JSON from Claude → falls back to keyword parser."""
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = "This is not JSON at all"

        result = parse_freeform_character(
            "I am Kael the ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert isinstance(result, Character)

    def test_claude_returns_partial_json(self, genre_pack):
        """Partial JSON from Claude → extract what's available, default rest."""
        from sidequest.game.freeform_parser import parse_freeform_character

        partial = {"name": "Sera", "char_class": "Rogue"}
        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(partial)

        result = parse_freeform_character(
            "I am Sera, a sneaky rogue",
            genre_pack,
            claude_session=mock_session,
        )
        assert isinstance(result, Character)
        assert result.name == "Sera"
        assert result.char_class == "Rogue"

    def test_empty_text_produces_default_character(self, genre_pack):
        """Empty or whitespace-only text → produces a valid default character."""
        from sidequest.game.freeform_parser import parse_freeform_character

        result = parse_freeform_character(
            "",
            genre_pack,
            claude_session=None,
        )
        assert isinstance(result, Character)
        assert result.name != ""  # Should have a default name

    def test_very_long_text_handled(self, genre_pack):
        """Very long input text should not crash."""
        from sidequest.game.freeform_parser import parse_freeform_character

        long_text = "I am Kael the ranger. " * 500
        result = parse_freeform_character(
            long_text,
            genre_pack,
            claude_session=None,
        )
        assert isinstance(result, Character)

    def test_claude_returns_goals_as_string_falls_back(self, genre_pack):
        """Goals as string instead of list → should not crash."""
        from sidequest.game.freeform_parser import parse_freeform_character

        malformed = {**VALID_CLAUDE_RESPONSE, "goals": "find the pack"}
        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(malformed)

        result = parse_freeform_character(
            "I am Kael the ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert isinstance(result, Character)

    def test_claude_returns_whitespace_relationship_target(self, genre_pack):
        """Relationship with whitespace-only target → should not crash."""
        from sidequest.game.freeform_parser import parse_freeform_character

        malformed = {
            **VALID_CLAUDE_RESPONSE,
            "relationships": [{"target": "  ", "description": "friend"}],
        }
        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(malformed)

        result = parse_freeform_character(
            "I am Kael the ranger",
            genre_pack,
            claude_session=mock_session,
        )
        assert isinstance(result, Character)
        assert len(result.relationships) == 0  # whitespace target filtered

    def test_substring_class_not_matched(self, genre_pack):
        """'firefighter' should NOT match 'Fighter' class."""
        from sidequest.game.freeform_parser import fallback_keyword_parse

        result = fallback_keyword_parse(
            "I was a firefighter before becoming an adventurer",
            genre_pack,
        )
        # "firefighter" contains "fighter" but should not match with word boundaries
        assert (
            result["char_class"] == "Fighter"
        )  # default, not matched from "firefighter"

    def test_substring_race_not_matched(self, genre_pack):
        """'myself' should NOT match 'Elf' race."""
        from sidequest.game.freeform_parser import fallback_keyword_parse

        result = fallback_keyword_parse(
            "I kept to myself in the wilderness",
            genre_pack,
        )
        assert (
            result["race"] == "Human"
        )  # default, "elf" inside "myself" should not match


# ---------------------------------------------------------------------------
# Integration
# ---------------------------------------------------------------------------


class TestIntegration:
    """Full integration tests combining Claude + validation + stats."""

    def test_full_freeform_flow_with_claude(self, genre_pack):
        """Full flow: Claude parses → validate → generate stats → Character."""
        from sidequest.game.freeform_parser import parse_freeform_character

        mock_session = MagicMock()
        mock_session.send.return_value = _mock_claude_response(VALID_CLAUDE_RESPONSE)

        result = parse_freeform_character(
            "I am Kael, a scarred ranger who was raised by wolves in the northern wastes. "
            "Quiet and watchful, fiercely loyal to those who earn my trust. "
            "I seek the wolf pack that raised me.",
            genre_pack,
            claude_session=mock_session,
        )
        assert result.name == "Kael"
        assert result.race == "Human"
        assert result.char_class == "Ranger"
        assert "wolves" in result.backstory.lower()
        assert result.personality != ""
        assert result.hp > 0

    def test_full_freeform_flow_fallback(self, genre_pack):
        """Full fallback flow: no Claude → keyword parse → defaults → Character."""
        from sidequest.game.freeform_parser import parse_freeform_character

        result = parse_freeform_character(
            "Kael the ranger from the northern wastes",
            genre_pack,
            claude_session=None,
        )
        assert isinstance(result, Character)
        assert result.name != ""
        assert result.char_class in genre_pack.rules.allowed_classes
        assert result.race in genre_pack.rules.allowed_races
        assert result.hp > 0
