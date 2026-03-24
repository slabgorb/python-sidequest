"""WebSocket client for game server communication."""

import asyncio
import json
import logging
import time

import aiohttp

log = logging.getLogger(__name__)

_MAX_RETRIES = 3
_RETRY_DELAY = 5


class GameClient:
    """WebSocket client that connects to the game server and dispatches messages."""

    def __init__(self, url, dispatch):
        self.url = url
        self._dispatch = dispatch
        self._state = "disconnected"
        self._session = None
        self._ws = None
        self._receive_task = None

    @property
    def state(self):
        return self._state

    @property
    def is_connected(self):
        return self._state == "connected"

    async def _do_connect(self):
        """Establish the WebSocket connection."""
        self._session = aiohttp.ClientSession()
        self._ws = await self._session.ws_connect(self.url)

    async def _cleanup_session(self):
        """Close existing session/ws if open."""
        if self._ws and not self._ws.closed:
            await self._ws.close()
        self._ws = None
        if self._session and not self._session.closed:
            await self._session.close()
        self._session = None

    async def connect(self):
        """Connect to the server with auto-reconnect on failure."""
        self._state = "connecting"
        last_err = None

        for attempt in range(_MAX_RETRIES + 1):
            try:
                await self._do_connect()
                self._state = "connected"
                self._receive_task = asyncio.ensure_future(self._receive_loop())
                return
            except Exception as exc:
                last_err = exc
                log.warning("Connect attempt %d failed: %s", attempt + 1, exc)
                await self._cleanup_session()
                if attempt < _MAX_RETRIES:
                    await asyncio.sleep(_RETRY_DELAY)

        self._state = "error"
        raise last_err

    async def _receive_loop(self):
        """Read messages from the WebSocket and dispatch to handlers."""
        try:
            async for msg in self._ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    self._handle_message(msg.data)
                elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR):
                    break
        except asyncio.CancelledError:
            return
        except Exception as exc:
            log.warning("Receive loop error: %s", exc)
        finally:
            if self._state == "connected":
                self._state = "disconnected"
                # Notify app so it can finalize any in-progress narration block
                disconnect_handler = self._dispatch.get("_DISCONNECTED")
                if disconnect_handler:
                    try:
                        disconnect_handler({})
                    except Exception as exc:
                        log.warning("Disconnect handler failed: %s", exc)

    def _handle_message(self, data):
        """Parse JSON and dispatch to the registered handler."""
        try:
            msg = json.loads(data)
        except (json.JSONDecodeError, TypeError):
            log.warning("Malformed message: %s", data[:100])
            return

        msg_type = msg.get("type")
        if not msg_type:
            log.warning("Message missing 'type' field: %s", data[:100])
            return

        handler = self._dispatch.get(msg_type)
        if handler:
            try:
                handler(msg.get("payload", {}))
            except Exception as exc:
                log.warning("Handler for '%s' raised: %s", msg_type, exc)
        else:
            log.debug("No handler for message type: %s", msg_type)

    async def send(self, msg_type, payload, player_id=None):
        """Send a JSON message to the server."""
        if not self.is_connected or not self._ws:
            raise ConnectionError("Not connected")

        msg = {
            "type": msg_type,
            "payload": payload,
            "timestamp": time.time(),
        }
        if player_id is not None:
            msg["player_id"] = player_id

        await self._ws.send_str(json.dumps(msg))

    async def close(self):
        """Gracefully close the connection."""
        if self._receive_task and not self._receive_task.done():
            self._receive_task.cancel()
            try:
                await self._receive_task
            except asyncio.CancelledError:
                pass
        self._receive_task = None
        await self._cleanup_session()
        self._state = "disconnected"
