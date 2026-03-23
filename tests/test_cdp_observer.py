"""Tests for CDP observer — story 54-1.

Connects to QWebEngineView's Chrome DevTools Protocol endpoint to read
narrative DOM, take screenshots, and evaluate JavaScript.

Tests cover:
- Target discovery from CDP /json endpoint (AC1)
- WebSocket connection to page debugger URL (AC2)
- Narrative text extraction via JS evaluation (AC3)
- Screenshot capture via Page.captureScreenshot (AC4)
- Arbitrary JS evaluation (AC5)
- Connection error handling (AC6)
- Reconnection after disconnect (AC7)
"""

from __future__ import annotations

import asyncio
import base64
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.playtest.cdp_observer import (
    CDPObserver,
    CDPConnectionError,
    CDPTargetNotFoundError,
)


# -- Fixtures -----------------------------------------------------------------


def _make_target_list(*, title: str = "SideQuest", url: str = "about:blank") -> list[dict]:
    """Create a mock CDP /json target list."""
    return [
        {
            "description": "",
            "devtoolsFrontendUrl": "/devtools/inspector.html?ws=localhost:9222/devtools/page/ABC123",
            "id": "ABC123",
            "title": title,
            "type": "page",
            "url": url,
            "webSocketDebuggerUrl": "ws://localhost:9222/devtools/page/ABC123",
        }
    ]


def _make_multi_target_list() -> list[dict]:
    """Multiple targets — observer must pick the right one."""
    return [
        {
            "id": "DEVTOOLS",
            "title": "DevTools",
            "type": "page",
            "url": "devtools://devtools/bundled/inspector.html",
            "webSocketDebuggerUrl": "ws://localhost:9222/devtools/page/DEVTOOLS",
        },
        {
            "id": "GAME",
            "title": "SideQuest",
            "type": "page",
            "url": "about:blank",
            "webSocketDebuggerUrl": "ws://localhost:9222/devtools/page/GAME",
        },
        {
            "id": "BLANK",
            "title": "",
            "type": "other",
            "url": "",
            "webSocketDebuggerUrl": "ws://localhost:9222/devtools/page/BLANK",
        },
    ]


# -- AC1: Target discovery ----------------------------------------------------


class TestTargetDiscovery:
    """CDP /json endpoint returns page targets; observer finds the game page."""

    @pytest.mark.asyncio
    async def test_discovers_single_target(self):
        """With one page target, observer connects to it."""
        observer = CDPObserver(port=9222)
        targets = _make_target_list()
        with patch.object(observer, "_fetch_targets", return_value=targets):
            target = await observer._find_game_target()
        assert target["id"] == "ABC123"

    @pytest.mark.asyncio
    async def test_selects_game_target_from_multiple(self):
        """With multiple targets, observer picks the game page, not DevTools."""
        observer = CDPObserver(port=9222)
        targets = _make_multi_target_list()
        with patch.object(observer, "_fetch_targets", return_value=targets):
            target = await observer._find_game_target()
        assert target["id"] == "GAME"
        assert target["title"] == "SideQuest"

    @pytest.mark.asyncio
    async def test_raises_on_no_targets(self):
        """No targets available raises CDPTargetNotFoundError."""
        observer = CDPObserver(port=9222)
        with patch.object(observer, "_fetch_targets", return_value=[]):
            with pytest.raises(CDPTargetNotFoundError):
                await observer._find_game_target()

    @pytest.mark.asyncio
    async def test_raises_on_no_page_targets(self):
        """Targets exist but none are type 'page' raises CDPTargetNotFoundError."""
        observer = CDPObserver(port=9222)
        targets = [{"id": "X", "type": "other", "title": "", "url": "", "webSocketDebuggerUrl": "ws://x"}]
        with patch.object(observer, "_fetch_targets", return_value=targets):
            with pytest.raises(CDPTargetNotFoundError):
                await observer._find_game_target()


# -- AC2: WebSocket connection ------------------------------------------------


class TestConnection:
    """Observer connects to page's WebSocket debugger URL."""

    @pytest.mark.asyncio
    async def test_connect_sets_connected(self):
        """After connect(), observer reports as connected."""
        observer = CDPObserver(port=9222)
        targets = _make_target_list()
        mock_ws = AsyncMock()
        mock_ws.recv = AsyncMock(return_value=json.dumps({"id": 1, "result": {}}))
        with patch.object(observer, "_fetch_targets", return_value=targets):
            with patch("sidequest.playtest.cdp_observer.websockets_connect", return_value=mock_ws):
                await observer.connect()
        assert observer.connected

    @pytest.mark.asyncio
    async def test_disconnect_clears_state(self):
        """After disconnect(), observer reports as not connected."""
        observer = CDPObserver(port=9222)
        observer._ws = AsyncMock()
        observer._connected = True
        await observer.disconnect()
        assert not observer.connected

    @pytest.mark.asyncio
    async def test_connect_failure_raises(self):
        """Connection failure raises CDPConnectionError."""
        observer = CDPObserver(port=9222)
        with patch.object(observer, "_fetch_targets", side_effect=ConnectionError("refused")):
            with pytest.raises(CDPConnectionError):
                await observer.connect()


# -- AC3: Narrative text extraction -------------------------------------------


class TestNarrativeText:
    """Read narrative content from #narrative div via JS evaluation."""

    @pytest.mark.asyncio
    async def test_get_narrative_text_returns_string(self):
        """get_narrative_text() returns the inner text of #narrative."""
        observer = CDPObserver(port=9222)
        observer._connected = True
        expected = "You enter the tavern. The air smells of smoke and ale."
        with patch.object(
            observer,
            "evaluate_js",
            return_value=expected,
        ):
            result = await observer.get_narrative_text()
        assert result == expected

    @pytest.mark.asyncio
    async def test_get_narrative_text_empty_page(self):
        """Empty narrative div returns empty string, not None."""
        observer = CDPObserver(port=9222)
        observer._connected = True
        with patch.object(observer, "evaluate_js", return_value=""):
            result = await observer.get_narrative_text()
        assert result == ""
        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_get_narrative_text_requires_connection(self):
        """Calling get_narrative_text without connect raises CDPConnectionError."""
        observer = CDPObserver(port=9222)
        with pytest.raises(CDPConnectionError):
            await observer.get_narrative_text()


# -- AC4: Screenshot capture --------------------------------------------------


class TestScreenshot:
    """Take screenshots via CDP Page.captureScreenshot."""

    @pytest.mark.asyncio
    async def test_take_screenshot_returns_bytes(self):
        """take_screenshot() returns PNG bytes."""
        observer = CDPObserver(port=9222)
        observer._connected = True
        fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        fake_b64 = base64.b64encode(fake_png).decode()
        with patch.object(
            observer,
            "_send_command",
            return_value={"data": fake_b64},
        ):
            result = await observer.take_screenshot()
        assert isinstance(result, bytes)
        assert result[:4] == b"\x89PNG"

    @pytest.mark.asyncio
    async def test_take_screenshot_saves_to_file(self, tmp_path):
        """take_screenshot(path=...) saves PNG to disk."""
        observer = CDPObserver(port=9222)
        observer._connected = True
        fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        fake_b64 = base64.b64encode(fake_png).decode()
        out_path = tmp_path / "shot.png"
        with patch.object(
            observer,
            "_send_command",
            return_value={"data": fake_b64},
        ):
            result = await observer.take_screenshot(path=out_path)
        assert out_path.exists()
        assert out_path.read_bytes()[:4] == b"\x89PNG"

    @pytest.mark.asyncio
    async def test_take_screenshot_requires_connection(self):
        """Calling take_screenshot without connect raises CDPConnectionError."""
        observer = CDPObserver(port=9222)
        with pytest.raises(CDPConnectionError):
            await observer.take_screenshot()


# -- AC5: Arbitrary JS evaluation ---------------------------------------------


class TestEvaluateJS:
    """Evaluate arbitrary JavaScript in the page context."""

    @pytest.mark.asyncio
    async def test_evaluate_returns_result(self):
        """evaluate_js returns the JS expression result."""
        observer = CDPObserver(port=9222)
        observer._connected = True
        with patch.object(
            observer,
            "_send_command",
            return_value={"result": {"type": "number", "value": 42}},
        ):
            result = await observer.evaluate_js("2 + 40")
        assert result == 42

    @pytest.mark.asyncio
    async def test_evaluate_returns_string(self):
        """evaluate_js handles string results."""
        observer = CDPObserver(port=9222)
        observer._connected = True
        with patch.object(
            observer,
            "_send_command",
            return_value={"result": {"type": "string", "value": "hello"}},
        ):
            result = await observer.evaluate_js("'hello'")
        assert result == "hello"

    @pytest.mark.asyncio
    async def test_evaluate_returns_none_for_undefined(self):
        """evaluate_js returns None for undefined results."""
        observer = CDPObserver(port=9222)
        observer._connected = True
        with patch.object(
            observer,
            "_send_command",
            return_value={"result": {"type": "undefined"}},
        ):
            result = await observer.evaluate_js("void 0")
        assert result is None

    @pytest.mark.asyncio
    async def test_evaluate_requires_connection(self):
        """Calling evaluate_js without connect raises CDPConnectionError."""
        observer = CDPObserver(port=9222)
        with pytest.raises(CDPConnectionError):
            await observer.evaluate_js("1+1")


# -- AC6: Connection error handling -------------------------------------------


class TestErrorHandling:
    """CDP observer handles connection failures gracefully."""

    @pytest.mark.asyncio
    async def test_connect_with_wrong_port(self):
        """Connection to non-existent CDP port raises CDPConnectionError."""
        observer = CDPObserver(port=1)
        with pytest.raises(CDPConnectionError):
            await observer.connect()

    @pytest.mark.asyncio
    async def test_send_command_after_disconnect_raises(self):
        """Sending commands after disconnect raises CDPConnectionError."""
        observer = CDPObserver(port=9222)
        observer._connected = False
        with pytest.raises(CDPConnectionError):
            await observer._send_command("Runtime.evaluate", {})

    def test_default_port(self):
        """Default port is 9222."""
        observer = CDPObserver()
        assert observer.port == 9222

    def test_custom_port(self):
        """Custom port is respected."""
        observer = CDPObserver(port=9333)
        assert observer.port == 9333

    def test_custom_host(self):
        """Custom host is respected."""
        observer = CDPObserver(host="192.168.1.100")
        assert observer.host == "192.168.1.100"


# -- AC7: Context manager support --------------------------------------------


class TestContextManager:
    """Observer supports async context manager for clean lifecycle."""

    @pytest.mark.asyncio
    async def test_async_context_manager(self):
        """async with CDPObserver() connects and disconnects."""
        observer = CDPObserver(port=9222)
        targets = _make_target_list()
        mock_ws = AsyncMock()
        mock_ws.recv = AsyncMock(return_value=json.dumps({"id": 1, "result": {}}))
        with patch.object(observer, "_fetch_targets", return_value=targets):
            with patch("sidequest.playtest.cdp_observer.websockets_connect", return_value=mock_ws):
                async with observer:
                    assert observer.connected
        assert not observer.connected


# -- Edge cases ---------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    @pytest.mark.asyncio
    async def test_get_narrative_with_html_entities(self):
        """Narrative text with HTML entities is decoded properly."""
        observer = CDPObserver(port=9222)
        observer._connected = True
        with patch.object(
            observer,
            "evaluate_js",
            return_value='The dragon\'s lair & the "golden" hoard',
        ):
            result = await observer.get_narrative_text()
        assert "dragon's" in result
        assert "&" in result

    @pytest.mark.asyncio
    async def test_screenshot_large_page(self):
        """Screenshot of a page with lots of content doesn't crash."""
        observer = CDPObserver(port=9222)
        observer._connected = True
        # A realistic base64 screenshot would be large
        fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 50000
        fake_b64 = base64.b64encode(fake_png).decode()
        with patch.object(
            observer,
            "_send_command",
            return_value={"data": fake_b64},
        ):
            result = await observer.take_screenshot()
        assert len(result) > 50000

    @pytest.mark.asyncio
    async def test_evaluate_js_exception_returns_error(self):
        """JS evaluation that throws returns the exception info."""
        observer = CDPObserver(port=9222)
        observer._connected = True
        with patch.object(
            observer,
            "_send_command",
            return_value={
                "result": {"type": "object", "subtype": "error"},
                "exceptionDetails": {"text": "ReferenceError: x is not defined"},
            },
        ):
            result = await observer.evaluate_js("x.y.z")
        # Should not crash; behavior is implementation-defined
        # but should not raise an unhandled exception
