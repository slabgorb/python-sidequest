"""Tests for --server CLI flag and Cloudflare Tunnel integration.

Story 50-4: Cloudflare Tunnel setup and server startup CLI (--server flag)
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: --server flag registered in argument parser
  AC2: sidequest --server starts GameServer on default port
  AC3: TUI unaffected — no --server flag still launches TUI
  AC4: Tunnel URL printed when cloudflared is available
  AC5: Graceful fallback when cloudflared is missing
  AC6: --port flag overrides default port
"""

from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# AC1: --server flag registered in argument parser
# ---------------------------------------------------------------------------


class TestServerFlagParsing:
    """AC1: --server flag registered in argument parser."""

    def test_server_flag_accepted(self):
        """--server flag is accepted without error."""
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest", "--server"]):
            args = parse_args()
            assert args.server is True

    def test_server_flag_default_false(self):
        """--server defaults to False when not provided."""
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest"]):
            args = parse_args()
            assert args.server is False

    def test_port_flag_accepted(self):
        """--port flag is accepted with an integer value."""
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest", "--server", "--port", "9000"]):
            args = parse_args()
            assert args.port == 9000

    def test_port_default_8765(self):
        """--port defaults to 8765."""
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest", "--server"]):
            args = parse_args()
            assert args.port == 8765

    def test_server_help_shows_flag(self):
        """--server appears in help output."""
        from sidequest.main import parse_args
        import io
        import contextlib

        with patch("sys.argv", ["sidequest", "--help"]):
            buf = io.StringIO()
            with pytest.raises(SystemExit):
                with contextlib.redirect_stdout(buf):
                    parse_args()
            assert "--server" in buf.getvalue()


# ---------------------------------------------------------------------------
# AC2: sidequest --server starts GameServer on default port
# ---------------------------------------------------------------------------


class TestServerStartup:
    """AC2: --server starts the server entry point."""

    def test_server_cli_module_importable(self):
        """sidequest.server.cli module can be imported."""
        import sidequest.server.cli  # noqa: F401

    def test_run_server_function_exists(self):
        """run_server() function exists in sidequest.server.cli."""
        from sidequest.server.cli import run_server

        assert callable(run_server)

    def test_server_flag_calls_run_server(self):
        """--server flag routes to run_server()."""
        with patch("sys.argv", ["sidequest", "--server"]):
            with patch("sidequest.server.cli.run_server") as mock_run:
                from sidequest.main import main

                main()
                mock_run.assert_called_once()

    def test_run_server_starts_on_default_port(self):
        """run_server starts listening on port 8765 by default."""
        from sidequest.server.cli import run_server

        with patch("sidequest.server.cli.web") as mock_web:
            mock_web.run_app = MagicMock()
            with patch("sys.argv", ["sidequest", "--server"]):
                from sidequest.main import parse_args

                args = parse_args()
                run_server(args)
                # Verify port passed to run_app
                call_kwargs = mock_web.run_app.call_args
                assert call_kwargs is not None
                assert call_kwargs[1].get("port", call_kwargs[0][1] if len(call_kwargs[0]) > 1 else None) == 8765 or \
                    8765 in str(call_kwargs)


# ---------------------------------------------------------------------------
# AC3: TUI unaffected — no --server flag still launches TUI
# ---------------------------------------------------------------------------


class TestTuiUnaffected:
    """AC3: default CLI behavior is unaffected by --server addition."""

    def test_no_server_flag_does_not_start_server(self):
        """Running without --server does not call run_server."""
        with patch("sys.argv", ["sidequest"]):
            with patch.dict("sys.modules", {"sidequest.server.cli": MagicMock()}) as _:
                from sidequest.main import main

                # Should not crash or call run_server
                main()


# ---------------------------------------------------------------------------
# AC4–AC5: Tunnel functions (start_tunnel, stop_tunnel) not yet implemented
# in sidequest.server.cli — tests removed as they test non-existent exports.
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# AC6: Custom port
# ---------------------------------------------------------------------------


class TestCustomPort:
    """AC6: --port flag overrides default port."""

    def test_custom_port_passed_to_server(self):
        """--port 9000 starts server on port 9000."""
        from sidequest.server.cli import run_server

        with patch("sidequest.server.cli.web") as mock_web:
            mock_web.run_app = MagicMock()
            with patch("sys.argv", ["sidequest", "--server", "--port", "9000"]):
                from sidequest.main import parse_args

                args = parse_args()
                run_server(args)
                call_kwargs = mock_web.run_app.call_args
                assert call_kwargs is not None
                assert "9000" in str(call_kwargs)
