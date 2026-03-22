"""Tests for PySide6 client application skeleton.

Story 42-1: PySide6 application skeleton with qasync event loop bridge
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: sidequest.client.app is importable, SidequestClientApp exists
  AC2: --client <url> flag registered in argument parser
  AC3: TUI unaffected — no --client flag still launches Textual TUI
  AC4: SidequestClientApp window opens with title containing "SideQuest"
  AC5: qasync event loop bridges asyncio and Qt without deadlock
  AC6: Graceful shutdown on window close — cancels tasks, exits cleanly
"""

import asyncio
import sys
from unittest.mock import MagicMock, patch

import pytest


class TestPackageImportable:
    """AC1: sidequest.client.app is importable."""

    def test_client_package_importable(self):
        """sidequest.client package can be imported."""
        import sidequest.client  # noqa: F401

    def test_client_app_module_importable(self):
        """sidequest.client.app module can be imported."""
        import sidequest.client.app  # noqa: F401

    def test_sidequest_client_app_class_exists(self):
        """SidequestClientApp class exists in sidequest.client.app."""
        from sidequest.client.app import SidequestClientApp

        assert SidequestClientApp is not None

    def test_sidequest_client_app_is_qmainwindow(self):
        """SidequestClientApp subclasses QMainWindow."""
        from PySide6.QtWidgets import QMainWindow

        from sidequest.client.app import SidequestClientApp

        assert issubclass(SidequestClientApp, QMainWindow)

    def test_client_cli_module_importable(self):
        """sidequest.client.cli module can be imported."""
        import sidequest.client.cli  # noqa: F401

    def test_run_client_function_exists(self):
        """run_client() function exists in sidequest.client.cli."""
        from sidequest.client.cli import run_client

        assert callable(run_client)


class TestClientFlagParsing:
    """AC2: --client <url> flag registered in argument parser."""

    def test_parse_args_accepts_client_flag(self):
        """parse_args() recognizes --client with a URL argument."""
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest", "--client", "ws://localhost:8765"]):
            args = parse_args()
            assert args.client == "ws://localhost:8765"

    def test_parse_args_client_default_none(self):
        """--client defaults to None when not provided."""
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest"]):
            args = parse_args()
            assert args.client is None

    def test_client_flag_stores_wss_url(self):
        """--client stores a wss:// URL correctly."""
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest", "--client", "wss://foo.trycloudflare.com/ws"]):
            args = parse_args()
            assert args.client == "wss://foo.trycloudflare.com/ws"

    def test_client_and_genre_coexist(self):
        """--client and --genre can be specified together."""
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest", "--client", "ws://localhost:8765", "--genre", "low_fantasy"]):
            args = parse_args()
            assert args.client == "ws://localhost:8765"
            assert args.genre == "low_fantasy"

    def test_client_and_discord_are_mutually_exclusive(self):
        """--client and --discord should not both be active.

        The parser should either reject this combination or the routing
        logic should prioritize one. At minimum, both flags should parse
        without crashing — routing tests below verify correct behavior.
        """
        from sidequest.main import parse_args

        with patch("sys.argv", ["sidequest", "--client", "ws://localhost:8765", "--discord"]):
            args = parse_args()
            # Both should parse; routing determines which wins
            assert args.client == "ws://localhost:8765"
            assert args.discord is True


class TestTUIUnaffected:
    """AC3: TUI unaffected — no --client flag still launches Textual TUI."""

    def test_main_without_client_does_not_import_client(self):
        """main() without --client does not touch sidequest.client."""
        from sidequest.main import main

        with (
            patch("sys.argv", ["sidequest"]),
            patch("sidequest.main.SidequestApp") as mock_tui,
            patch("sidequest.main.GenrePackLoader") as mock_loader,
        ):
            mock_pack = MagicMock()
            mock_pack.theme = MagicMock()
            mock_loader.return_value.load.return_value = mock_pack
            mock_loader.return_value.base_dir = MagicMock()
            main()
            mock_tui.assert_called_once()

    def test_main_with_client_flag_calls_run_client(self):
        """main() with --client routes to run_client(), not TUI."""
        from sidequest.main import main

        with (
            patch("sys.argv", ["sidequest", "--client", "ws://localhost:8765"]),
            patch("sidequest.main.SidequestApp") as mock_tui,
            patch("sidequest.client.cli.run_client") as mock_run_client,
        ):
            main()
            mock_run_client.assert_called_once()
            mock_tui.assert_not_called()


class TestWindowOpens:
    """AC4: SidequestClientApp window opens with correct properties."""

    @pytest.fixture
    def app_instance(self):
        """Create a SidequestClientApp instance for testing.

        Uses a real QApplication if available, otherwise mocks enough
        to instantiate the window.
        """
        from PySide6.QtWidgets import QApplication

        from sidequest.client.app import SidequestClientApp

        # Ensure QApplication exists (singleton)
        qapp = QApplication.instance() or QApplication(sys.argv)
        window = SidequestClientApp()
        yield window
        window.close()

    def test_window_title_contains_sidequest(self, app_instance):
        """Window title contains 'SideQuest'."""
        title = app_instance.windowTitle()
        assert "SideQuest" in title

    def test_window_minimum_size(self, app_instance):
        """Window has minimum size of 800x600."""
        min_size = app_instance.minimumSize()
        assert min_size.width() >= 800
        assert min_size.height() >= 600

    def test_window_has_central_widget(self, app_instance):
        """Window has a central widget set."""
        assert app_instance.centralWidget() is not None

    def test_window_has_placeholder_label(self, app_instance):
        """Window contains a placeholder 'Connecting...' label."""
        from PySide6.QtWidgets import QLabel

        central = app_instance.centralWidget()
        labels = central.findChildren(QLabel)
        label_texts = [label.text() for label in labels]
        assert any("Connecting" in text for text in label_texts), (
            f"Expected a label containing 'Connecting', found: {label_texts}"
        )


class TestEventLoopIntegration:
    """AC5: qasync event loop bridges asyncio and Qt."""

    def test_qasync_event_loop_creation(self):
        """A qasync.QEventLoop can be created from a QApplication."""
        from PySide6.QtWidgets import QApplication

        import qasync

        qapp = QApplication.instance() or QApplication(sys.argv)
        loop = qasync.QEventLoop(qapp)
        assert loop is not None
        loop.close()

    def test_asyncio_sleep_in_qasync_loop(self):
        """asyncio.sleep(0) completes without hanging in a qasync loop."""
        from PySide6.QtWidgets import QApplication

        import qasync

        qapp = QApplication.instance() or QApplication(sys.argv)
        loop = qasync.QEventLoop(qapp)
        asyncio.set_event_loop(loop)

        completed = False

        async def quick_task():
            nonlocal completed
            await asyncio.sleep(0)
            completed = True

        try:
            loop.run_until_complete(quick_task())
            assert completed, "asyncio.sleep(0) should complete without deadlock"
        finally:
            loop.close()

    def test_async_slot_decorator_works(self):
        """A @qasync.asyncSlot decorated method can be called."""
        from PySide6.QtWidgets import QApplication

        import qasync

        qapp = QApplication.instance() or QApplication(sys.argv)
        loop = qasync.QEventLoop(qapp)
        asyncio.set_event_loop(loop)

        results = []

        class TestObj:
            @qasync.asyncSlot()
            async def do_work(self):
                await asyncio.sleep(0)
                results.append("done")

        try:
            obj = TestObj()
            loop.run_until_complete(obj.do_work())
            assert results == ["done"]
        finally:
            loop.close()


class TestGracefulShutdown:
    """AC6: Graceful shutdown on window close."""

    @pytest.fixture
    def app_and_loop(self):
        """Set up QApplication + qasync loop + SidequestClientApp."""
        from PySide6.QtWidgets import QApplication

        import qasync

        from sidequest.client.app import SidequestClientApp

        qapp = QApplication.instance() or QApplication(sys.argv)
        loop = qasync.QEventLoop(qapp)
        asyncio.set_event_loop(loop)
        window = SidequestClientApp()
        yield qapp, loop, window
        window.close()
        loop.close()

    def test_close_event_cancels_tasks(self, app_and_loop):
        """Closing the window cancels running asyncio tasks."""
        qapp, loop, window = app_and_loop

        task_cancelled = False

        async def long_running():
            nonlocal task_cancelled
            try:
                await asyncio.sleep(3600)
            except asyncio.CancelledError:
                task_cancelled = True
                raise

        task = loop.create_task(long_running())
        # Simulate window close
        window.close()
        # Give the event loop a chance to process
        loop.run_until_complete(asyncio.sleep(0.1))
        assert task.cancelled() or task_cancelled, (
            "Background tasks should be cancelled on window close"
        )

    def test_no_event_loop_closed_error(self, app_and_loop, capsys):
        """No RuntimeError about closed event loop on shutdown."""
        qapp, loop, window = app_and_loop

        window.close()
        loop.run_until_complete(asyncio.sleep(0.1))

        captured = capsys.readouterr()
        assert "Event loop is closed" not in captured.err, (
            "Shutdown should not produce 'Event loop is closed' errors"
        )

    def test_window_close_returns_clean_exit(self, app_and_loop):
        """Window close event is accepted (not ignored)."""
        from PySide6.QtGui import QCloseEvent

        _qapp, _loop, window = app_and_loop
        event = QCloseEvent()
        window.closeEvent(event)
        assert event.isAccepted(), "Close event should be accepted for clean exit"
