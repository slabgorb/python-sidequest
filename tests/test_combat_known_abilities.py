"""Tests for Story 37-5: Inject known_abilities into combat agent context.

Combat must be STRICTER than narrator on ability enforcement.
The narrator can Rule-of-Cool a near miss; combat has mechanical stakes
(HP, death). Using an ability you don't have must fail, not succeed creatively.

Acceptance criteria:
  AC1: format_combat_context() includes strict ability list
  AC2: Explicit "ONLY these abilities" framing in combat context
  AC3: Test format combat context with/without abilities, verify output
"""

from sidequest.agents.combat import format_combat_context
from sidequest.game.character import Character


class TestCombatAbilitiesPresent:
    """AC1 + AC2: When a character HAS abilities, combat context includes them
    with strict enforcement language."""

    def test_abilities_appear_in_combat_context(self) -> None:
        """Known abilities must be listed in the combat context output."""
        char = Character(
            name="Gorm",
            char_class="Fighter",
            known_abilities=["Power Attack", "Shield Bash"],
        )
        ctx = format_combat_context(char)
        assert "Power Attack" in ctx
        assert "Shield Bash" in ctx

    def test_strict_only_framing(self) -> None:
        """Combat context must explicitly state ONLY these abilities can be used.

        This is stricter than narrator (which just lists abilities).
        Combat has mechanical stakes — HP, death — so enforcement must be absolute.
        """
        char = Character(
            name="Gorm",
            char_class="Fighter",
            known_abilities=["Power Attack"],
        )
        ctx = format_combat_context(char)
        ctx_upper = ctx.upper()
        assert "ONLY" in ctx_upper, (
            "Combat ability context must include 'ONLY' to enforce strict usage. "
            f"Got:\n{ctx}"
        )

    def test_abilities_section_has_header(self) -> None:
        """Ability list should be under a clear section header for LLM parsing."""
        char = Character(
            name="Gorm",
            known_abilities=["Cleave"],
        )
        ctx = format_combat_context(char)
        ctx_lower = ctx.lower()
        assert "abilities" in ctx_lower, (
            "Combat context must have an 'Abilities' section header. "
            f"Got:\n{ctx}"
        )

    def test_each_ability_on_own_line_or_bullet(self) -> None:
        """Each ability should be individually listed (not comma-joined) for clarity."""
        char = Character(
            name="Gorm",
            known_abilities=["Power Attack", "Shield Bash", "Cleave"],
        )
        ctx = format_combat_context(char)
        # Each ability should appear, and they should not all be on one line
        lines_with_abilities = [
            line for line in ctx.splitlines()
            if any(a in line for a in char.known_abilities)
        ]
        # At minimum, abilities should not all be crammed into one line
        assert len(lines_with_abilities) >= 2, (
            "Abilities should be listed on separate lines for combat clarity, "
            f"but found {len(lines_with_abilities)} lines with abilities"
        )


class TestCombatAbilitiesAbsent:
    """AC3: When a character has NO abilities, combat context handles it correctly."""

    def test_no_abilities_no_abilities_section(self) -> None:
        """Empty known_abilities should not produce an abilities section."""
        char = Character(name="Gorm", char_class="Fighter")
        assert char.known_abilities == []
        ctx = format_combat_context(char)
        # Should not contain an explicit abilities header when there are none
        # (but the core context — name, HP, AC — should still be there)
        assert "Gorm" in ctx
        # The word "ONLY" (strict enforcement) should NOT appear if no abilities
        assert "ONLY" not in ctx.upper() or "abilities" not in ctx.lower(), (
            "Should not include strict ability enforcement when character has no abilities"
        )

    def test_combat_context_still_valid_without_abilities(self) -> None:
        """Core combat context (name, HP, AC) should work fine without abilities."""
        char = Character(
            name="Elara",
            char_class="Cleric",
            race="Elf",
            hp=20,
            max_hp=20,
            ac=16,
        )
        ctx = format_combat_context(char)
        assert "Elara" in ctx
        assert "Cleric" in ctx
        assert "20" in ctx  # HP value
        assert "16" in ctx  # AC value


class TestCombatAbilityStrictness:
    """Verify combat is STRICTER than narrator on ability enforcement.

    The narrator pattern (from 37-4) simply lists abilities under a header.
    Combat must go further: explicit 'ONLY these abilities' instruction.
    """

    def test_combat_context_forbids_unlisted_abilities(self) -> None:
        """Context should instruct the LLM that unlisted abilities are forbidden."""
        char = Character(
            name="Gorm",
            known_abilities=["Power Attack"],
        )
        ctx = format_combat_context(char)
        ctx_lower = ctx.lower()
        # Must contain language that forbids using anything not listed
        has_restriction = any(phrase in ctx_lower for phrase in [
            "only abilities",
            "only these abilities",
            "cannot use",
            "must not use",
            "not listed",
            "forbidden",
            "no other abilities",
        ])
        assert has_restriction, (
            "Combat context must explicitly restrict abilities to only those listed. "
            "Expected restriction language like 'ONLY these abilities' or 'cannot use'. "
            f"Got:\n{ctx}"
        )

    def test_single_ability_still_gets_strict_framing(self) -> None:
        """Even a single ability should get the full strict enforcement block."""
        char = Character(
            name="Gorm",
            known_abilities=["Fire Bolt"],
        )
        ctx = format_combat_context(char)
        assert "Fire Bolt" in ctx
        assert "ONLY" in ctx.upper()
