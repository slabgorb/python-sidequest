"""Tests for story 37-10: strict ability enforcement in combat system prompt."""

from __future__ import annotations

from sidequest.agents.combat import COMBAT_SYSTEM_PROMPT, format_combat_context
from sidequest.game.character import Character


def _make_character(**overrides) -> Character:
    defaults = dict(
        name="Gorm",
        race="Human",
        char_class="Fighter",
        level=3,
        hp=25,
        max_hp=25,
        ac=16,
    )
    defaults.update(overrides)
    return Character(**defaults)


# ---- System prompt tests ----


def test_system_prompt_contains_strict_enforcement():
    """The combat system prompt must include strict ability enforcement rules."""
    assert "Strict Ability Enforcement" in COMBAT_SYSTEM_PROMPT


def test_system_prompt_no_degraded_success():
    """The prompt explicitly forbids degraded success for unknown abilities."""
    lower = COMBAT_SYSTEM_PROMPT.lower()
    assert "no degraded success" in lower or "no rule-of-cool" in lower


def test_system_prompt_references_known_abilities():
    """The prompt references known_abilities as the ability source of truth."""
    assert "known_abilities" in COMBAT_SYSTEM_PROMPT


def test_system_prompt_references_banned_spells():
    """The prompt references banned_spells list."""
    assert "banned_spells" in COMBAT_SYSTEM_PROMPT


def test_system_prompt_outright_failure():
    """Unknown abilities must result in outright failure, not partial success."""
    assert "FAILS outright" in COMBAT_SYSTEM_PROMPT or "fails outright" in COMBAT_SYSTEM_PROMPT.lower()


# ---- format_combat_context tests ----


def test_context_includes_abilities_when_present():
    """When known_abilities are set, they appear in combat context."""
    char = _make_character(known_abilities=["Shield Bash", "Second Wind"])
    ctx = format_combat_context(char)
    assert "Shield Bash" in ctx
    assert "Second Wind" in ctx
    assert "ONLY abilities" in ctx


def test_context_no_abilities_section_when_empty():
    """When known_abilities is empty, no abilities section appears."""
    char = _make_character(known_abilities=[])
    ctx = format_combat_context(char)
    assert "### Abilities" not in ctx


def test_context_includes_banned_spells_when_provided():
    """When banned_spells are passed, they appear in combat context."""
    char = _make_character(known_abilities=["Attack"])
    ctx = format_combat_context(char, banned_spells=["Fireball", "Wish"])
    assert "Fireball" in ctx
    assert "Wish" in ctx
    assert "FORBIDDEN" in ctx


def test_context_no_banned_section_when_empty():
    """When banned_spells is empty or None, no banned section appears."""
    char = _make_character()
    ctx_none = format_combat_context(char, banned_spells=None)
    ctx_empty = format_combat_context(char, banned_spells=[])
    assert "### Banned Spells" not in ctx_none
    assert "### Banned Spells" not in ctx_empty
