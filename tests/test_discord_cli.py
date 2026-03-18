"""Tests for Discord CLI entry point.

Story 9-2: Discord CLI entry point — sidequest --discord with token from env
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: sidequest --discord reads bot token from DISCORD_TOKEN environment variable
  AC2: CLI parses --discord flag in main.py and routes to Discord mode
  AC3: Token validation: fails gracefully if token missing or invalid
  AC4: Integration point with discord/bot.py SidequestBot class (9-1 output)
"""

import os
from unittest.mock import MagicMock, patch

import pytest


class TestDiscordFlagParsing:
    """AC2: CLI parses --discord flag and routes to Discord mode."""

    def test_parse_args_accepts_discord_flag(self):
        """parse_args() recognizes --discord without error."""
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest", "--discord"]):
            args = parse_args()
            assert args.discord is True

    def test_parse_args_discord_default_false(self):
        """--discord defaults to False when not provided."""
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest"]):
            args = parse_args()
            assert args.discord is False

    def test_discord_and_genre_coexist(self):
        """--discord and --genre can be specified together."""
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest", "--discord", "--genre", "low_fantasy"]):
            args = parse_args()
            assert args.discord is True
            assert args.genre == "low_fantasy"


class TestDiscordTokenReading:
    """AC1: sidequest --discord reads bot token from DISCORD_TOKEN env var."""

    def test_reads_token_from_env(self):
        """Discord mode reads DISCORD_TOKEN from environment."""
        from sidequest.main import get_discord_token

        with patch.dict(os.environ, {"DISCORD_TOKEN": "test-token-123"}):
            token = get_discord_token()
            assert token == "test-token-123"

    def test_returns_none_when_token_missing(self):
        """Returns None when DISCORD_TOKEN is not set."""
        from sidequest.main import get_discord_token

        env = os.environ.copy()
        env.pop("DISCORD_TOKEN", None)
        with patch.dict(os.environ, env, clear=True):
            token = get_discord_token()
            assert token is None

    def test_returns_none_for_empty_token(self):
        """Returns None when DISCORD_TOKEN is empty string."""
        from sidequest.main import get_discord_token

        with patch.dict(os.environ, {"DISCORD_TOKEN": ""}):
            token = get_discord_token()
            assert token is None

    def test_strips_whitespace_from_token(self):
        """Strips leading/trailing whitespace from token."""
        from sidequest.main import get_discord_token

        with patch.dict(os.environ, {"DISCORD_TOKEN": "  token-with-spaces  "}):
            token = get_discord_token()
            assert token == "token-with-spaces"


class TestTokenValidation:
    """AC3: Fails gracefully if token is missing or invalid."""

    def test_missing_token_exits_with_error(self, capsys):
        """Discord mode exits gracefully when DISCORD_TOKEN is not set."""
        from sidequest.main import run_discord

        env = os.environ.copy()
        env.pop("DISCORD_TOKEN", None)
        with patch.dict(os.environ, env, clear=True), patch("dotenv.load_dotenv"):
            with pytest.raises(SystemExit) as exc_info:
                run_discord()
            assert exc_info.value.code != 0
            captured = capsys.readouterr()
            assert "DISCORD_TOKEN" in captured.out or "DISCORD_TOKEN" in captured.err

    def test_empty_token_exits_with_error(self, capsys):
        """Discord mode exits gracefully when DISCORD_TOKEN is empty."""
        from sidequest.main import run_discord

        with patch.dict(os.environ, {"DISCORD_TOKEN": ""}), patch("dotenv.load_dotenv"):
            with pytest.raises(SystemExit) as exc_info:
                run_discord()
            assert exc_info.value.code != 0


class TestDiscordModeRouting:
    """AC2: --discord flag routes to Discord mode instead of CLI game."""

    @pytest.mark.asyncio
    async def test_async_main_routes_to_discord(self):
        """_async_main calls run_discord when --discord flag is set."""
        from sidequest.main import _async_main

        with (
            patch("sys.argv", ["sidequest", "--discord"]),
            patch.dict(os.environ, {"DISCORD_TOKEN": "test-token"}),
            patch("sidequest.main.run_discord") as mock_run_discord,
        ):
            await _async_main()
            mock_run_discord.assert_called_once()

    @pytest.mark.asyncio
    async def test_async_main_skips_discord_without_flag(self):
        """_async_main does NOT call run_discord when --discord is absent."""
        from sidequest.main import _async_main

        with (
            patch("sys.argv", ["sidequest"]),
            patch("sidequest.main.run_discord") as mock_run_discord,
            patch("sidequest.main.welcome"),
            patch("sidequest.main.GenrePackLoader") as mock_loader,
            patch("sidequest.main.character_creation_flow", return_value=[]),
        ):
            mock_loader.return_value.load.return_value = MagicMock()
            await _async_main()
            mock_run_discord.assert_not_called()


class TestSidequestBotIntegration:
    """AC4: Integration with discord/bot.py SidequestBot class."""

    def test_run_discord_creates_sidequest_bot(self):
        """run_discord instantiates SidequestBot with the token."""
        from sidequest.main import run_discord

        with (
            patch.dict(os.environ, {"DISCORD_TOKEN": "test-token-abc"}),
            patch("sidequest.main.SidequestBot") as mock_bot_class,
        ):
            mock_bot_instance = MagicMock()
            mock_bot_instance.run = MagicMock()
            mock_bot_class.return_value = mock_bot_instance
            run_discord()
            mock_bot_class.assert_called_once()
            # Token should be passed to either constructor or run()
            all_call_args = str(mock_bot_class.call_args) + str(
                mock_bot_instance.run.call_args
            )
            assert "test-token-abc" in all_call_args

    def test_run_discord_calls_bot_run(self):
        """run_discord calls run() on the SidequestBot instance."""
        from sidequest.main import run_discord

        with (
            patch.dict(os.environ, {"DISCORD_TOKEN": "test-token-abc"}),
            patch("sidequest.main.SidequestBot") as mock_bot_class,
        ):
            mock_bot_instance = MagicMock()
            mock_bot_class.return_value = mock_bot_instance
            run_discord()
            mock_bot_instance.run.assert_called_once()

    def test_sidequest_bot_import_in_main(self):
        """main.py imports SidequestBot from sidequest.discord."""
        import sidequest.main as main_module

        assert hasattr(main_module, "SidequestBot") or hasattr(
            main_module, "run_discord"
        ), "main.py should import SidequestBot or define run_discord that uses it"
        # Specifically check that SidequestBot is importable via main
        assert hasattr(main_module, "SidequestBot"), (
            "main.py should import SidequestBot from sidequest.discord"
        )
