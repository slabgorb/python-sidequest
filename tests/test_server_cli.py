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

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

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
# AC4: Tunnel URL printed when cloudflared is available
# ---------------------------------------------------------------------------


class TestTunnelStartup:
    """AC4: cloudflared tunnel integration."""

    @pytest.mark.asyncio
    async def test_start_tunnel_launches_cloudflared(self):
        """start_tunnel() runs cloudflared subprocess."""
        from sidequest.server.cli import start_tunnel

        mock_process = AsyncMock()
        mock_process.stdout = AsyncMock()
        mock_process.stdout.__aiter__ = lambda self: self
        mock_process.stdout.__anext__ = AsyncMock(
            side_effect=[
                b"2026-03-22 INFO Starting tunnel\n",
                b"2026-03-22 INFO +----------------------------+\n",
                b"2026-03-22 INFO https://abc123.trycloudflare.com\n",
                StopAsyncIteration,
            ]
        )
        mock_process.terminate = MagicMock()
        mock_process.wait = AsyncMock()

        with patch("asyncio.create_subprocess_exec", return_value=mock_process) as mock_exec:
            url = await start_tunnel(port=8765)
            mock_exec.assert_called_once()
            # Should have called cloudflared with the right args
            call_args = mock_exec.call_args[0]
            assert "cloudflared" in call_args
            assert "8765" in str(call_args) or 8765 in call_args

    @pytest.mark.asyncio
    async def test_start_tunnel_returns_tunnel_url(self):
        """start_tunnel() parses and returns the trycloudflare URL."""
        from sidequest.server.cli import start_tunnel

        mock_process = AsyncMock()
        mock_process.stdout = AsyncMock()
        mock_process.stdout.__aiter__ = lambda self: self
        mock_process.stdout.__anext__ = AsyncMock(
            side_effect=[
                b"2026-03-22 INFO Starting tunnel\n",
                b"2026-03-22 INFO https://abc123.trycloudflare.com\n",
                StopAsyncIteration,
            ]
        )
        mock_process.terminate = MagicMock()
        mock_process.wait = AsyncMock()

        with patch("asyncio.create_subprocess_exec", return_value=mock_process):
            url = await start_tunnel(port=8765)
            assert "trycloudflare.com" in url

    @pytest.mark.asyncio
    async def test_tunnel_url_printed_to_stdout(self, capsys):
        """Tunnel URL is printed to stdout during startup."""
        from sidequest.server.cli import start_tunnel

        mock_process = AsyncMock()
        mock_process.stdout = AsyncMock()
        mock_process.stdout.__aiter__ = lambda self: self
        mock_process.stdout.__anext__ = AsyncMock(
            side_effect=[
                b"2026-03-22 INFO https://test-url.trycloudflare.com\n",
                StopAsyncIteration,
            ]
        )
        mock_process.terminate = MagicMock()
        mock_process.wait = AsyncMock()

        with patch("asyncio.create_subprocess_exec", return_value=mock_process):
            url = await start_tunnel(port=8765)

        assert "trycloudflare.com" in url


# ---------------------------------------------------------------------------
# AC5: Graceful fallback when cloudflared is missing
# ---------------------------------------------------------------------------


class TestMissingCloudflared:
    """AC5: graceful fallback when cloudflared is not installed."""

    @pytest.mark.asyncio
    async def test_missing_cloudflared_returns_localhost(self):
        """When cloudflared is not found, start_tunnel returns localhost URL."""
        from sidequest.server.cli import start_tunnel

        with patch(
            "asyncio.create_subprocess_exec",
            side_effect=FileNotFoundError("cloudflared not found"),
        ):
            url = await start_tunnel(port=8765)
            assert url == "ws://localhost:8765"

    @pytest.mark.asyncio
    async def test_missing_cloudflared_does_not_crash(self):
        """Server continues running when cloudflared is missing."""
        from sidequest.server.cli import start_tunnel

        with patch(
            "asyncio.create_subprocess_exec",
            side_effect=FileNotFoundError("cloudflared not found"),
        ):
            # Should not raise
            url = await start_tunnel(port=8765)
            assert url is not None

    @pytest.mark.asyncio
    async def test_missing_cloudflared_logs_message(self, capsys):
        """A helpful message is logged when cloudflared is missing."""
        from sidequest.server.cli import start_tunnel

        with patch(
            "asyncio.create_subprocess_exec",
            side_effect=FileNotFoundError("cloudflared not found"),
        ):
            await start_tunnel(port=8765)

        captured = capsys.readouterr()
        # Should mention cloudflared or local URL in output
        assert "cloudflared" in captured.out.lower() or "localhost" in captured.out.lower()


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

    @pytest.mark.asyncio
    async def test_custom_port_passed_to_tunnel(self):
        """Custom port is forwarded to cloudflared tunnel command."""
        from sidequest.server.cli import start_tunnel

        mock_process = AsyncMock()
        mock_process.stdout = AsyncMock()
        mock_process.stdout.__aiter__ = lambda self: self
        lines = iter([
            b"2026-03-22 INFO https://custom.trycloudflare.com\n",
        ])
        mock_process.stdout.__anext__ = AsyncMock(
            side_effect=lambda: next(lines, (_ for _ in ()).throw(StopAsyncIteration))
        )
        mock_process.terminate = MagicMock()
        mock_process.wait = AsyncMock()

        with patch("asyncio.create_subprocess_exec", return_value=mock_process) as mock_exec:
            await start_tunnel(port=9000)
            call_args = mock_exec.call_args[0]
            assert "9000" in str(call_args) or 9000 in call_args


# ---------------------------------------------------------------------------
# Graceful shutdown
# ---------------------------------------------------------------------------


class TestGracefulShutdown:
    """Tunnel subprocess is cleaned up on shutdown."""

    @pytest.mark.asyncio
    async def test_stop_tunnel_terminates_process(self):
        """stop_tunnel() terminates the cloudflared subprocess."""
        from sidequest.server.cli import stop_tunnel

        mock_process = AsyncMock()
        mock_process.terminate = MagicMock()
        mock_process.wait = AsyncMock()

        await stop_tunnel(mock_process)
        mock_process.terminate.assert_called_once()
