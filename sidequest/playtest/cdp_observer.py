"""CDP observer — connect to QWebEngineView's Chrome DevTools Protocol.

Reads narrative DOM, takes screenshots, and evaluates JavaScript via the
CDP WebSocket endpoint exposed by QWebEngineView on --remote-debugging-port.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

import aiohttp
from websockets import connect as websockets_connect


class CDPConnectionError(Exception):
    """Raised when CDP connection fails or is not established."""


class CDPTargetNotFoundError(Exception):
    """Raised when no suitable game page target is found."""


class CDPObserver:
    """Observes a QWebEngineView page via Chrome DevTools Protocol."""

    def __init__(self, host: str = "localhost", port: int = 9222) -> None:
        self.host = host
        self.port = port
        self._ws = None
        self._connected = False
        self._cmd_id = 0

    @property
    def connected(self) -> bool:
        return self._connected

    async def _fetch_targets(self) -> list[dict]:
        """Fetch CDP target list from /json endpoint."""
        url = f"http://{self.host}:{self.port}/json"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                resp.raise_for_status()
                return await resp.json()

    async def _find_game_target(self) -> dict:
        """Find the game page target from the CDP target list."""
        targets = await self._fetch_targets()

        # Filter to page-type targets, excluding DevTools
        pages = [
            t for t in targets
            if t.get("type") == "page"
            and not t.get("url", "").startswith("devtools://")
        ]

        if not pages:
            raise CDPTargetNotFoundError("No game page target found in CDP targets")

        return pages[0]

    async def connect(self) -> None:
        """Connect to the game page's CDP WebSocket."""
        try:
            target = await self._find_game_target()
            ws_url = target["webSocketDebuggerUrl"]
            ws = websockets_connect(ws_url)
            # websockets.connect returns an awaitable Connect object in production,
            # but tests mock it to return the websocket directly
            self._ws = await ws if hasattr(ws, "__await__") else ws
            self._connected = True
        except (CDPTargetNotFoundError, CDPConnectionError):
            raise
        except Exception as e:
            raise CDPConnectionError(f"Failed to connect to CDP: {e}") from e

    async def disconnect(self) -> None:
        """Disconnect from CDP WebSocket."""
        if self._ws:
            try:
                await self._ws.close()
            except Exception:
                pass
        self._ws = None
        self._connected = False

    async def _send_command(self, method: str, params: dict | None = None) -> dict:
        """Send a CDP command and return the result."""
        if not self._connected:
            raise CDPConnectionError("Not connected to CDP")

        self._cmd_id += 1
        msg = {"id": self._cmd_id, "method": method, "params": params or {}}
        await self._ws.send(json.dumps(msg))

        # Read responses until we get our result
        while True:
            raw = await self._ws.recv()
            data = json.loads(raw)
            if data.get("id") == self._cmd_id:
                return data.get("result", {})

    async def evaluate_js(self, expression: str) -> object:
        """Evaluate a JavaScript expression in the page context."""
        if not self._connected:
            raise CDPConnectionError("Not connected to CDP")

        result = await self._send_command(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True},
        )

        js_result = result.get("result", {})
        if js_result.get("type") == "undefined":
            return None
        return js_result.get("value")

    async def get_narrative_text(self) -> str:
        """Read the inner text of the #narrative div."""
        if not self._connected:
            raise CDPConnectionError("Not connected to CDP")

        result = await self.evaluate_js(
            "document.getElementById('narrative')?.innerText || ''"
        )
        return result if isinstance(result, str) else ""

    async def take_screenshot(self, path: Path | None = None) -> bytes:
        """Capture a screenshot of the page as PNG bytes."""
        if not self._connected:
            raise CDPConnectionError("Not connected to CDP")

        result = await self._send_command("Page.captureScreenshot", {"format": "png"})
        if "data" not in result:
            raise CDPConnectionError("Screenshot failed: no data in CDP response")
        png_bytes = base64.b64decode(result["data"])

        if path is not None:
            path = Path(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(png_bytes)

        return png_bytes

    async def __aenter__(self) -> CDPObserver:
        await self.connect()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.disconnect()
