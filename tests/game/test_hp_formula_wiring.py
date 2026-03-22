"""Tests for wiring hp_formula from genre packs into character HP calc (Story 35-2).

Verifies that Character.apply_genre_defaults uses the genre pack's hp_formula
string instead of hardcoded math, with safe evaluation and graceful fallback.

AC:
1. Different hp_formula strings produce different HP values
2. Safe evaluation — no eval()/exec(), injection payloads raise errors
3. Graceful fallback when hp_formula is None or empty
4. Whitelisted variables only
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character
from sidequest.genre.models import GenrePack, PackMeta, Lore, RulesConfig, PromptExtensions


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rules(hp_formula: str, class_hp_bases: dict[str, int] | None = None) -> RulesConfig:
    """Create a RulesConfig with the given hp_formula."""
    bases = class_hp_bases or {"warrior": 12, "mage": 6}
    return RulesConfig(hp_formula=hp_formula, class_hp_bases=bases)


def _genre_pack(hp_formula: str, class_hp_bases: dict[str, int] | None = None) -> GenrePack:
    """Create a minimal GenrePack with the given hp_formula."""
    return GenrePack(
        meta=PackMeta(name="test", version="1.0", description="test"),
        lore=Lore(world_name="test"),
        rules=_rules(hp_formula, class_hp_bases),
        prompts=PromptExtensions(),
    )


def _char(char_class: str = "warrior", level: int = 1) -> Character:
    """Create a Character with hp/max_hp=0 so apply_genre_defaults fires."""
    return Character(name="Test", char_class=char_class, level=level, hp=0, max_hp=0)


# ===================================================================
# AC1: Different hp_formula strings produce different HP values
# ===================================================================


class TestGenreSpecificHP:
    """Different hp_formula strings should produce different HP values."""

    def test_default_formula_class_base_times_level(self) -> None:
        """'class_base * level' at level 3 with warrior(12) → 36 HP."""
        pack = _genre_pack("class_base * level")
        char = _char("warrior", level=3)
        char.apply_genre_defaults(pack)
        assert char.hp == 36
        assert char.max_hp == 36

    def test_double_hp_formula(self) -> None:
        """'class_base * level * 2' produces double the HP of the default."""
        pack_default = _genre_pack("class_base * level")
        pack_double = _genre_pack("class_base * level * 2")

        char_default = _char("warrior", level=3)
        char_double = _char("warrior", level=3)

        char_default.apply_genre_defaults(pack_default)
        char_double.apply_genre_defaults(pack_double)

        assert char_double.hp == char_default.hp * 2

    def test_additive_formula(self) -> None:
        """'class_base + level' produces class_base + level HP."""
        pack = _genre_pack("class_base + level")
        char = _char("warrior", level=5)  # class_base=12
        char.apply_genre_defaults(pack)
        assert char.hp == 17  # 12 + 5

    def test_gritty_formula_low_hp(self) -> None:
        """A gritty survival formula 'class_base + (level * 2)' produces
        much less HP than heroic formula 'class_base * level * 2'."""
        pack_gritty = _genre_pack("class_base + (level * 2)")
        pack_heroic = _genre_pack("class_base * level * 2")

        char_gritty = _char("warrior", level=5)
        char_heroic = _char("warrior", level=5)

        char_gritty.apply_genre_defaults(pack_gritty)
        char_heroic.apply_genre_defaults(pack_heroic)

        # Gritty: 12 + (5*2) = 22
        # Heroic: 12 * 5 * 2 = 120
        assert char_gritty.hp == 22
        assert char_heroic.hp == 120
        assert char_gritty.hp < char_heroic.hp

    def test_mage_class_uses_mage_base(self) -> None:
        """Formula should use the class_base for the character's class."""
        pack = _genre_pack("class_base * level")
        char = _char("mage", level=3)  # class_base=6
        char.apply_genre_defaults(pack)
        assert char.hp == 18  # 6 * 3

    def test_formula_with_parentheses(self) -> None:
        """Formulas with parentheses should evaluate correctly."""
        pack = _genre_pack("(class_base + 4) * level")
        char = _char("mage", level=2)  # class_base=6
        char.apply_genre_defaults(pack)
        assert char.hp == 20  # (6 + 4) * 2

    def test_formula_with_integer_division(self) -> None:
        """Formula with floor division should truncate to int."""
        pack = _genre_pack("class_base * level // 2")
        char = _char("warrior", level=3)  # class_base=12
        char.apply_genre_defaults(pack)
        assert char.hp == 18  # 12 * 3 // 2 = 18

    def test_hp_and_max_hp_are_equal(self) -> None:
        """Both hp and max_hp should be set to the formula result."""
        pack = _genre_pack("class_base * level + 5")
        char = _char("warrior", level=2)
        char.apply_genre_defaults(pack)
        assert char.hp == char.max_hp
        assert char.hp == 29  # 12 * 2 + 5


# ===================================================================
# AC2: Safe evaluation — no eval()/exec()
# ===================================================================


class TestSafeEvaluation:
    """Formula evaluation must NOT use eval()/exec(). Injection payloads
    must raise errors, not execute."""

    def test_import_injection_raises(self) -> None:
        """__import__('os') in formula must raise, not execute."""
        pack = _genre_pack("__import__('os').system('echo pwned')")
        char = _char()
        with pytest.raises((ValueError, TypeError, SyntaxError, NameError)):
            char.apply_genre_defaults(pack)

    def test_exec_injection_raises(self) -> None:
        """exec() in formula must raise."""
        pack = _genre_pack("exec('import os')")
        char = _char()
        with pytest.raises((ValueError, TypeError, SyntaxError, NameError)):
            char.apply_genre_defaults(pack)

    def test_eval_injection_raises(self) -> None:
        """eval() in formula must raise."""
        pack = _genre_pack("eval('1+1')")
        char = _char()
        with pytest.raises((ValueError, TypeError, SyntaxError, NameError)):
            char.apply_genre_defaults(pack)

    def test_dunder_access_raises(self) -> None:
        """Accessing dunder attributes in formula must raise."""
        pack = _genre_pack("class_base.__class__.__bases__")
        char = _char()
        with pytest.raises((ValueError, TypeError, SyntaxError, AttributeError)):
            char.apply_genre_defaults(pack)

    def test_open_file_injection_raises(self) -> None:
        """open() in formula must raise."""
        pack = _genre_pack("open('/etc/passwd').read()")
        char = _char()
        with pytest.raises((ValueError, TypeError, SyntaxError, NameError)):
            char.apply_genre_defaults(pack)

    def test_lambda_injection_raises(self) -> None:
        """Lambda expressions in formula must raise."""
        pack = _genre_pack("(lambda: 999)()")
        char = _char()
        with pytest.raises((ValueError, TypeError, SyntaxError)):
            char.apply_genre_defaults(pack)

    def test_comprehension_injection_raises(self) -> None:
        """List comprehensions in formula must raise."""
        pack = _genre_pack("[x for x in range(10)]")
        char = _char()
        with pytest.raises((ValueError, TypeError, SyntaxError)):
            char.apply_genre_defaults(pack)

    def test_semicolon_multi_statement_raises(self) -> None:
        """Multiple statements separated by semicolons must raise."""
        pack = _genre_pack("class_base; __import__('os')")
        char = _char()
        with pytest.raises((ValueError, TypeError, SyntaxError)):
            char.apply_genre_defaults(pack)

    def test_division_by_zero_raises_value_error(self) -> None:
        """Division by zero in formula must raise ValueError, not
        uncaught ZeroDivisionError."""
        pack = _genre_pack("class_base // 0")
        char = _char()
        with pytest.raises(ValueError):
            char.apply_genre_defaults(pack)

    def test_zero_result_clamped_to_minimum_1(self) -> None:
        """A formula producing 0 HP should be clamped to minimum 1."""
        pack = _genre_pack("0")
        char = _char("warrior", level=3)
        char.apply_genre_defaults(pack)
        assert char.hp >= 1
        assert char.max_hp >= 1

    def test_negative_result_clamped_to_minimum_1(self) -> None:
        """A formula producing negative HP should be clamped to minimum 1."""
        pack = _genre_pack("-class_base * level")
        char = _char("warrior", level=3)  # would give -36
        char.apply_genre_defaults(pack)
        assert char.hp >= 1
        assert char.max_hp >= 1


# ===================================================================
# AC3: Graceful fallback when hp_formula is None or empty
# ===================================================================


class TestGracefulFallback:
    """When hp_formula is empty, None-like, or missing, fall back to
    the current hardcoded math (class_base * level)."""

    def test_empty_formula_uses_default(self) -> None:
        """Empty string hp_formula falls back to hardcoded math."""
        pack = _genre_pack("")
        char = _char("warrior", level=3)  # class_base=12
        char.apply_genre_defaults(pack)
        # Default hardcoded: base * level = 12 * 3 = 36
        assert char.hp == 36

    def test_default_rules_config_formula_works(self) -> None:
        """RulesConfig default hp_formula ('class_base * level') works."""
        rules = RulesConfig(class_hp_bases={"warrior": 12})
        assert rules.hp_formula == "class_base * level"
        pack = GenrePack(
            meta=PackMeta(name="test", version="1.0", description="test"),
            lore=Lore(world_name="test"),
            rules=rules,
            prompts=PromptExtensions(),
        )
        char = _char("warrior", level=4)
        char.apply_genre_defaults(pack)
        assert char.hp == 48  # 12 * 4

    def test_unknown_class_falls_back_to_default_hp(self) -> None:
        """A character class not in class_hp_bases uses default_hp."""
        pack = _genre_pack(
            "class_base * level",
            class_hp_bases={"warrior": 12},
        )
        pack.rules.default_hp = 8
        char = _char("bard", level=2)  # "bard" not in class_hp_bases
        char.apply_genre_defaults(pack)
        # class_base falls back to default_hp=8, formula: 8 * 2 = 16
        assert char.hp == 16

    def test_nonzero_hp_skips_formula(self) -> None:
        """If character already has HP set (non-zero), formula is not applied."""
        pack = _genre_pack("class_base * level * 100")
        char = Character(name="Test", char_class="warrior", level=3, hp=25, max_hp=25)
        char.apply_genre_defaults(pack)
        # HP should not change — already set
        assert char.hp == 25
        assert char.max_hp == 25


# ===================================================================
# AC4: Whitelisted variables only
# ===================================================================


class TestWhitelistedVariables:
    """Only whitelisted variable names should be available in formulas."""

    def test_class_base_available(self) -> None:
        """'class_base' is available and resolves to class_hp_bases value."""
        pack = _genre_pack("class_base")
        char = _char("warrior", level=1)
        char.apply_genre_defaults(pack)
        assert char.hp == 12

    def test_level_available(self) -> None:
        """'level' is available and resolves to character level."""
        pack = _genre_pack("level * 10")
        char = _char("warrior", level=5)
        char.apply_genre_defaults(pack)
        assert char.hp == 50

    def test_unknown_variable_raises(self) -> None:
        """A variable not in the whitelist should raise an error."""
        pack = _genre_pack("class_base * unknown_var")
        char = _char()
        with pytest.raises((ValueError, NameError, KeyError)):
            char.apply_genre_defaults(pack)

    def test_builtin_names_not_available(self) -> None:
        """Python builtins like 'print', 'len' should not be available."""
        pack = _genre_pack("len('hello')")
        char = _char()
        with pytest.raises((ValueError, TypeError, SyntaxError, NameError)):
            char.apply_genre_defaults(pack)

    def test_formula_result_is_integer(self) -> None:
        """Formula result should be converted to int for HP."""
        pack = _genre_pack("class_base * level + 1")
        char = _char("mage", level=3)  # class_base=6
        char.apply_genre_defaults(pack)
        assert isinstance(char.hp, int)
        assert char.hp == 19  # 6 * 3 + 1
