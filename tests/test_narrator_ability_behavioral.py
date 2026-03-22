"""Behavioral tests for Story 37-11: Narrator respects ability boundaries.

Tests verify that prompt formatting functions produce the correct enforcement
language for narrator (soft, Rule-of-Cool) vs combat (strict, no partial
success), and that ability context is present/absent as expected.
"""

from __future__ import annotations

from sidequest.agents.combat import COMBAT_SYSTEM_PROMPT, format_combat_context
from sidequest.agents.narrator import (
    format_ability_failure_instructions,
    format_character_context,
)
from sidequest.game.character import Character


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_character(
    name: str = "Korra",
    known_abilities: list[str] | None = None,
) -> Character:
    return Character(
        name=name,
        race="Human",
        char_class="Channeler",
        level=1,
        hp=10,
        max_hp=10,
        known_abilities=known_abilities or [],
    )


# ---------------------------------------------------------------------------
# 1. Narrator system prompt includes ability enforcement section
#    when character has known_abilities
# ---------------------------------------------------------------------------


class TestNarratorEnforcementPresent:
    """Ability enforcement instructions appear when character has abilities."""

    def test_enforcement_section_present(self) -> None:
        """format_ability_failure_instructions returns non-empty for abilities."""
        output = format_ability_failure_instructions(["Enhanced leap", "Glide"])
        assert output != ""
        assert "ability" in output.lower()

    def test_enforcement_has_start_end_markers(self) -> None:
        """Section should have HTML comment markers for structure."""
        output = format_ability_failure_instructions(["Enhanced leap"])
        assert "<!-- START: ability-failure-instructions -->" in output
        assert "<!-- END: ability-failure-instructions -->" in output


# ---------------------------------------------------------------------------
# 2. Narrator system prompt references the actual ability list (not generic)
# ---------------------------------------------------------------------------


class TestNarratorReferencesAbilityList:
    """Narrator instructions reference the character's Abilities section."""

    def test_references_abilities_section(self) -> None:
        """Instructions should tell narrator to check the Abilities section."""
        output = format_ability_failure_instructions(["Enhanced leap", "Glide"])
        lower = output.lower()
        assert "abilities" in lower

    def test_character_context_lists_specific_abilities(self) -> None:
        """format_character_context should list actual ability names as bullets."""
        char = _make_character(known_abilities=["Enhanced leap", "Glide"])
        output = format_character_context(char)
        assert "- Enhanced leap" in output
        assert "- Glide" in output


# ---------------------------------------------------------------------------
# 3. Narrator system prompt includes Rule-of-Cool / degraded success language
# ---------------------------------------------------------------------------


class TestNarratorRuleOfCool:
    """Narrator enforcement allows degraded success for near-misses."""

    def test_rule_of_cool_language(self) -> None:
        """Instructions should mention Rule-of-Cool for near-misses."""
        output = format_ability_failure_instructions(["Fire stream"])
        lower = output.lower()
        assert "rule-of-cool" in lower or "degraded success" in lower

    def test_near_miss_language(self) -> None:
        """Instructions should describe near-miss / close-to-known behaviour."""
        output = format_ability_failure_instructions(["Fire stream"])
        lower = output.lower()
        assert "near-miss" in lower or "close" in lower or "degraded" in lower


# ---------------------------------------------------------------------------
# 4. Narrator system prompt says NO system error messages
# ---------------------------------------------------------------------------


class TestNarratorNoSystemErrors:
    """Narrator failures must be narrated in-fiction, never as system errors."""

    def test_no_system_error_instruction(self) -> None:
        """Instructions must tell narrator to avoid system-error language."""
        output = format_ability_failure_instructions(["Fire stream"])
        lower = output.lower()
        # Should explicitly forbid system-error phrasing
        assert "never" in lower or "not" in lower
        assert "system" in lower or "error" in lower or "break character" in lower

    def test_in_fiction_narration(self) -> None:
        """Instructions must say to narrate failures in-fiction."""
        output = format_ability_failure_instructions(["Fire stream"])
        lower = output.lower()
        assert "in-fiction" in lower


# ---------------------------------------------------------------------------
# 5. Narrator system prompt does NOT include ability enforcement
#    when known_abilities is empty
# ---------------------------------------------------------------------------


class TestNarratorEnforcementAbsentWhenEmpty:
    """No enforcement section when the character has no abilities."""

    def test_empty_list_returns_empty(self) -> None:
        output = format_ability_failure_instructions([])
        assert output == ""

    def test_none_returns_empty(self) -> None:
        output = format_ability_failure_instructions(None)
        assert output == ""

    def test_character_context_no_abilities_section(self) -> None:
        """Character context should omit Abilities heading when list is empty."""
        char = _make_character(known_abilities=[])
        output = format_character_context(char)
        assert "### Abilities" not in output


# ---------------------------------------------------------------------------
# 6. Narrator prompt includes the character's specific abilities by name
# ---------------------------------------------------------------------------


class TestNarratorSpecificAbilities:
    """Character context includes each ability by its exact name."""

    def test_specific_ability_names_present(self) -> None:
        abilities = ["Enhanced leap", "Glide", "Wind burst"]
        char = _make_character(known_abilities=abilities)
        output = format_character_context(char)
        for ability in abilities:
            assert f"- {ability}" in output

    def test_abilities_under_heading(self) -> None:
        """Abilities should appear under ### Abilities heading."""
        char = _make_character(known_abilities=["Enhanced leap", "Glide"])
        output = format_character_context(char)
        heading_pos = output.index("### Abilities")
        for ability in ["Enhanced leap", "Glide"]:
            ability_pos = output.index(f"- {ability}")
            assert ability_pos > heading_pos


# ---------------------------------------------------------------------------
# 7. Combat prompt is STRICT (no Rule-of-Cool) — contrast test
# ---------------------------------------------------------------------------


class TestCombatStrictEnforcement:
    """Combat enforcement is strict: no Rule-of-Cool, no degraded success."""

    def test_combat_system_prompt_strict(self) -> None:
        """Combat system prompt states strict enforcement, no Rule-of-Cool."""
        lower = COMBAT_SYSTEM_PROMPT.lower()
        assert "no rule-of-cool" in lower or "no degraded success" in lower

    def test_combat_context_must_fail_language(self) -> None:
        """Combat ability section uses MUST fail language."""
        char = _make_character(known_abilities=["Fire stream"])
        output = format_combat_context(char)
        assert "MUST fail" in output

    def test_combat_only_abilities_language(self) -> None:
        """Combat states these are the ONLY abilities the character can use."""
        char = _make_character(known_abilities=["Fire stream"])
        output = format_combat_context(char)
        assert "ONLY abilities" in output

    def test_narrator_does_not_use_must_fail(self) -> None:
        """Narrator enforcement should NOT use strict MUST fail language."""
        output = format_ability_failure_instructions(["Fire stream"])
        # Narrator uses softer language — no "MUST fail"
        assert "MUST fail" not in output

    def test_narrator_vs_combat_tone_differs(self) -> None:
        """Narrator allows degraded success; combat does not."""
        narrator = format_ability_failure_instructions(["Fire stream"])
        combat = format_combat_context(
            _make_character(known_abilities=["Fire stream"])
        )
        # Narrator mentions degraded/near-miss; combat does not
        narrator_lower = narrator.lower()
        combat_lower = combat.lower()
        assert "degraded" in narrator_lower or "near-miss" in narrator_lower
        assert "degraded" not in combat_lower


# ---------------------------------------------------------------------------
# 8. Banned spells appear in combat context when present
# ---------------------------------------------------------------------------


class TestCombatBannedSpells:
    """Banned spells from genre pack are injected into combat context."""

    def test_banned_spells_section_present(self) -> None:
        char = _make_character(known_abilities=["Fire stream"])
        output = format_combat_context(char, banned_spells=["Wish", "Time Stop"])
        assert "### Banned Spells" in output
        assert "- Wish" in output
        assert "- Time Stop" in output

    def test_banned_spells_forbidden_language(self) -> None:
        """Banned spells section uses FORBIDDEN language."""
        char = _make_character(known_abilities=["Fire stream"])
        output = format_combat_context(char, banned_spells=["Wish"])
        assert "FORBIDDEN" in output

    def test_no_banned_spells_no_section(self) -> None:
        """When no banned spells, section should be absent."""
        char = _make_character(known_abilities=["Fire stream"])
        output = format_combat_context(char, banned_spells=None)
        assert "### Banned Spells" not in output

    def test_empty_banned_spells_no_section(self) -> None:
        """Empty banned spells list should also omit section."""
        char = _make_character(known_abilities=["Fire stream"])
        output = format_combat_context(char, banned_spells=[])
        assert "### Banned Spells" not in output
