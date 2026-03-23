"""Tests for sidequest.agents.format_helpers — shared formatting helpers."""

from sidequest.agents.format_helpers import (
    append_if,
    context_boundary,
    format_backstory,
    format_bullet_list,
    format_character_header,
    format_narrative_state,
    format_personality,
    format_relationships,
    format_stat_line,
)
from sidequest.game.narrative_character import NarrativeState, Relationship


class TestFormatCharacterHeader:
    def test_basic(self):
        result = format_character_header("Arin", "Elf", "Ranger", 5)
        assert result == "## Arin — Elf Ranger (Level 5)"

    def test_custom_heading(self):
        result = format_character_header("Arin", "Elf", "Ranger", 5, heading="###")
        assert result == "### Arin — Elf Ranger (Level 5)"


class TestFormatStatLine:
    def test_with_ac(self):
        assert format_stat_line(8, 12, 15) == "HP: 8/12 | AC: 15"

    def test_without_ac(self):
        assert format_stat_line(8, 12) == "HP: 8/12"

    def test_zero_ac_omitted(self):
        assert format_stat_line(8, 12, 0) == "HP: 8/12"


class TestFormatPersonality:
    def test_with_value(self):
        assert format_personality("Brave") == "Personality: Brave"

    def test_empty_returns_none(self):
        assert format_personality("") is None

    def test_custom_label(self):
        assert format_personality("Bold", label="Fighting style") == "Fighting style: Bold"


class TestFormatBackstory:
    def test_with_value(self):
        assert format_backstory("Orphaned at 5") == "Backstory: Orphaned at 5"

    def test_empty_returns_none(self):
        assert format_backstory("") is None


class TestFormatRelationships:
    def test_with_relationships(self):
        rels = [
            Relationship(target="Gwen", description="sister"),
            Relationship(target="Bok", description="rival"),
        ]
        assert format_relationships(rels) == "Relationships: Gwen (sister), Bok (rival)"

    def test_empty_returns_none(self):
        assert format_relationships([]) is None


class TestFormatNarrativeState:
    def test_full(self):
        ns = NarrativeState(
            situation="In a cave", emotional_state="Anxious", goals=["Find treasure", "Survive"]
        )
        lines = format_narrative_state(ns)
        assert lines == [
            "Current situation: In a cave",
            "Emotional state: Anxious",
            "Goals: Find treasure, Survive",
        ]

    def test_empty(self):
        ns = NarrativeState()
        assert format_narrative_state(ns) == []

    def test_custom_situation_label(self):
        ns = NarrativeState(situation="Lost")
        lines = format_narrative_state(ns, situation_label="Situation")
        assert lines == ["Situation: Lost"]


class TestFormatBulletList:
    def test_basic(self):
        assert format_bullet_list(["Fireball", "Shield"]) == "- Fireball\n- Shield"


class TestContextBoundary:
    def test_start(self):
        assert context_boundary("character", "start") == "<!-- START: character -->"

    def test_end(self):
        assert context_boundary("combat", "end") == "<!-- END: combat -->"


class TestAppendIf:
    def test_appends_value(self):
        lines: list[str] = ["a"]
        append_if(lines, "b")
        assert lines == ["a", "b"]

    def test_skips_none(self):
        lines: list[str] = ["a"]
        append_if(lines, None)
        assert lines == ["a"]
