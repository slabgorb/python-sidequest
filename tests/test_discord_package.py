"""Tests for Discord package skeleton.

Story 9-1: Add nextcord dependency and sidequest/discord/ package skeleton
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: nextcord dependency is added to pyproject.toml with appropriate version constraint
  AC2: sidequest/discord/ package directory exists with __init__.py, bot.py, commands/ subpackage
  AC3: No import errors when running `from sidequest.discord import SidequestBot`
  AC4: ruff check passes with no new warnings (checked separately)
  AC5: Tests exist for package imports and bot module availability
"""

from pathlib import Path

import pytest


class TestNextcordDependency:
    """AC1: nextcord dependency is in pyproject.toml."""

    def test_nextcord_in_dependencies(self):
        """pyproject.toml lists nextcord as a dependency."""
        pyproject = Path(__file__).parent.parent / "pyproject.toml"
        content = pyproject.read_text()
        assert "nextcord" in content, (
            "nextcord should be listed in pyproject.toml dependencies"
        )

    def test_nextcord_has_version_constraint(self):
        """nextcord dependency has a version constraint (not unpinned)."""
        pyproject = Path(__file__).parent.parent / "pyproject.toml"
        content = pyproject.read_text()
        # Find the nextcord line in dependencies and verify it has a version pin
        for line in content.splitlines():
            if "nextcord" in line.lower() and "dependencies" not in line:
                assert ">=" in line or "~=" in line or "==" in line, (
                    f"nextcord should have a version constraint, got: {line.strip()}"
                )
                return
        pytest.fail("nextcord dependency line not found in pyproject.toml")


class TestDiscordPackageStructure:
    """AC2: sidequest/discord/ package directory exists with required files."""

    def test_discord_package_exists(self):
        """sidequest/discord/__init__.py exists."""
        init = Path(__file__).parent.parent / "sidequest" / "discord" / "__init__.py"
        assert init.exists(), "sidequest/discord/__init__.py should exist"

    def test_bot_module_exists(self):
        """sidequest/discord/bot.py exists."""
        bot = Path(__file__).parent.parent / "sidequest" / "discord" / "bot.py"
        assert bot.exists(), "sidequest/discord/bot.py should exist"

    def test_commands_subpackage_exists(self):
        """sidequest/discord/commands/__init__.py exists."""
        commands_init = (
            Path(__file__).parent.parent
            / "sidequest"
            / "discord"
            / "commands"
            / "__init__.py"
        )
        assert commands_init.exists(), (
            "sidequest/discord/commands/__init__.py should exist"
        )


class TestDiscordImports:
    """AC3 & AC5: Package imports work without errors."""

    def test_import_sidequest_discord(self):
        """Can import the sidequest.discord package."""
        import sidequest.discord  # noqa: F401

    def test_import_sidequest_bot_class(self):
        """Can import SidequestBot from sidequest.discord."""
        from sidequest.discord import SidequestBot  # noqa: F401

    def test_sidequest_bot_is_class(self):
        """SidequestBot is a class."""
        from sidequest.discord import SidequestBot

        assert isinstance(SidequestBot, type), "SidequestBot should be a class"

    def test_import_bot_module_directly(self):
        """Can import sidequest.discord.bot directly."""
        from sidequest.discord import bot  # noqa: F401

    def test_import_commands_subpackage(self):
        """Can import sidequest.discord.commands."""
        import sidequest.discord.commands  # noqa: F401


class TestSidequestBotStub:
    """AC2: SidequestBot class definition stub exists in bot.py."""

    def test_bot_has_docstring(self):
        """SidequestBot has a docstring."""
        from sidequest.discord import SidequestBot

        assert SidequestBot.__doc__ is not None, "SidequestBot should have a docstring"

    def test_bot_module_defines_sidequest_bot(self):
        """bot.py exports SidequestBot in its namespace."""
        from sidequest.discord.bot import SidequestBot  # noqa: F401


class TestEntryPoint:
    """AC: sidequest-discord entry point is configured."""

    def test_entry_point_in_pyproject(self):
        """pyproject.toml defines a sidequest-discord console script."""
        pyproject = Path(__file__).parent.parent / "pyproject.toml"
        content = pyproject.read_text()
        assert "sidequest-discord" in content, (
            "pyproject.toml should define a sidequest-discord entry point"
        )
