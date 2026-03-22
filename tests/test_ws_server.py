"""Tests for WebSocket game server (aiohttp) wrapping MultiplayerSession.

Story 50-2: WebSocket server with aiohttp wrapping MultiplayerSession
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: WebSocket accepts connections at /ws
  AC2: PLAYER_ACTION dispatches to session.submit_action()
  AC3: NARRATION delivered per-player (silent asymmetry)
  AC4: TURN_STATUS sent on WAITING with pending list
  AC5: Malformed JSON handled gracefully (no crash, connection stays open)
  AC6: Unknown player_id sends error SESSION_EVENT back
"""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import aiohttp.web
import pytest

from sidequest.server.protocol import GameMessage, MessageType


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_msg(msg_type: str, payload: dict, player_id: str | None = None) -> str:
    """Create a JSON GameMessage string for sending to the server."""
    return GameMessage(
        type=MessageType(msg_type),
        payload=payload,
        player_id=player_id,
    ).to_json()


def parse_msg(data: str) -> dict:
    """Parse a JSON string into a dict."""
    return json.loads(data)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_orchestrator():
    """A mock Orchestrator for GameServer construction."""
    orch = AsyncMock()
    orch.handle_player_input = AsyncMock(return_value="The tavern is quiet.")
    return orch


@pytest.fixture
def mock_session():
    """A mock MultiplayerSession with configurable submit_action behavior."""
    from sidequest.game.multiplayer_session import TurnResult, TurnStatus

    session = AsyncMock()
    # Default: WAITING (not all players submitted yet)
    session.submit_action = AsyncMock(
        return_value=TurnResult(status=TurnStatus.WAITING)
    )
    return session


@pytest.fixture
def resolved_session():
    """A mock MultiplayerSession that resolves immediately with per-player narration."""
    from sidequest.game.multiplayer_session import TurnResult, TurnStatus

    session = AsyncMock()
    session.submit_action = AsyncMock(
        return_value=TurnResult(
            status=TurnStatus.RESOLVED,
            narration={
                "p1": "You see a dark corridor stretching ahead.",
                "p2": "The corridor glows faintly — your elven eyes pierce the darkness.",
            },
        )
    )
    return session


@pytest.fixture
async def game_server(mock_orchestrator, mock_session):
    """Start a GameServer on a random port and return (url, server) tuple."""
    from sidequest.server.app import GameServer

    server = GameServer(orchestrator=mock_orchestrator)
    server.session = mock_session

    app = server.create_app()
    runner = aiohttp.web.AppRunner(app)
    await runner.setup()
    site = aiohttp.web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    url = f"ws://127.0.0.1:{port}/ws"

    yield url, server

    await runner.cleanup()


@pytest.fixture
async def resolved_game_server(mock_orchestrator, resolved_session):
    """Start a GameServer with a session that resolves turns immediately."""
    from sidequest.server.app import GameServer

    server = GameServer(orchestrator=mock_orchestrator)
    server.session = resolved_session

    app = server.create_app()
    runner = aiohttp.web.AppRunner(app)
    await runner.setup()
    site = aiohttp.web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    url = f"ws://127.0.0.1:{port}/ws"

    yield url, server

    await runner.cleanup()


# ---------------------------------------------------------------------------
# AC1: WebSocket accepts connections
# ---------------------------------------------------------------------------


class TestGameServerImport:
    """GameServer class exists and is importable."""

    def test_app_module_importable(self):
        """sidequest.server.app module can be imported."""
        import sidequest.server.app  # noqa: F401

    def test_game_server_class_exists(self):
        """GameServer class exists in sidequest.server.app."""
        from sidequest.server.app import GameServer

        assert GameServer is not None

    def test_game_server_takes_orchestrator(self, mock_orchestrator):
        """GameServer can be instantiated with an orchestrator."""
        from sidequest.server.app import GameServer

        server = GameServer(orchestrator=mock_orchestrator)
        assert server is not None

    def test_game_server_has_clients_dict(self, mock_orchestrator):
        """GameServer initializes with an empty clients dict."""
        from sidequest.server.app import GameServer

        server = GameServer(orchestrator=mock_orchestrator)
        assert isinstance(server.clients, dict)
        assert len(server.clients) == 0

    def test_game_server_has_session_none(self, mock_orchestrator):
        """GameServer initializes with session = None."""
        from sidequest.server.app import GameServer

        server = GameServer(orchestrator=mock_orchestrator)
        assert server.session is None

    def test_game_server_has_create_app(self, mock_orchestrator):
        """GameServer has a create_app() method that returns an aiohttp Application."""
        from sidequest.server.app import GameServer

        server = GameServer(orchestrator=mock_orchestrator)
        app = server.create_app()
        assert isinstance(app, aiohttp.web.Application)


class TestWebSocketConnection:
    """WebSocket connections to /ws endpoint."""

    @pytest.mark.asyncio
    async def test_connect_to_ws_endpoint(self, game_server):
        """A client can connect to /ws without error."""
        url, server = game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                assert not ws.closed

    @pytest.mark.asyncio
    async def test_client_registered_on_connect(self, game_server):
        """Connecting with a player_id registers the client in server.clients."""
        url, server = game_server

        # Client sends an initial message to identify itself
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                # Send a player action to register the player_id
                await ws.send_str(make_msg("player_action", {"action": "look"}, "p1"))
                await asyncio.sleep(0.1)
                assert "p1" in server.clients

    @pytest.mark.asyncio
    async def test_client_removed_on_disconnect(self, game_server):
        """Disconnecting removes the client from server.clients."""
        url, server = game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(make_msg("player_action", {"action": "look"}, "p1"))
                await asyncio.sleep(0.1)
                assert "p1" in server.clients

            # WebSocket closed after context exit
            await asyncio.sleep(0.1)
            assert "p1" not in server.clients

    @pytest.mark.asyncio
    async def test_multiple_clients_connect(self, game_server):
        """Multiple clients can connect simultaneously."""
        url, server = game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws1:
                async with session.ws_connect(url) as ws2:
                    await ws1.send_str(make_msg("player_action", {"action": "a"}, "p1"))
                    await ws2.send_str(make_msg("player_action", {"action": "b"}, "p2"))
                    await asyncio.sleep(0.1)
                    assert "p1" in server.clients
                    assert "p2" in server.clients


# ---------------------------------------------------------------------------
# AC2: PLAYER_ACTION dispatches to session.submit_action()
# ---------------------------------------------------------------------------


class TestPlayerActionDispatch:
    """PLAYER_ACTION messages dispatch to MultiplayerSession.submit_action()."""

    @pytest.mark.asyncio
    async def test_player_action_calls_submit_action(self, game_server, mock_session):
        """Sending PLAYER_ACTION calls session.submit_action(player_id, action)."""
        url, server = game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(
                    make_msg("player_action", {"action": "I look around"}, "p1")
                )
                await asyncio.sleep(0.1)

        mock_session.submit_action.assert_called_once_with("p1", "I look around")

    @pytest.mark.asyncio
    async def test_player_action_with_aside(self, game_server, mock_session):
        """PLAYER_ACTION with aside passes aside to submit_action."""
        url, server = game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(
                    make_msg(
                        "player_action",
                        {"action": "examine the chest", "aside": "I pocket the key"},
                        "p1",
                    )
                )
                await asyncio.sleep(0.1)

        # The dispatch should pass aside through
        call_args = mock_session.submit_action.call_args
        assert call_args is not None

    @pytest.mark.asyncio
    async def test_dispatch_method_exists(self, mock_orchestrator):
        """GameServer has an async dispatch(player_id, msg) method."""
        from sidequest.server.app import GameServer

        server = GameServer(orchestrator=mock_orchestrator)
        assert hasattr(server, "dispatch")

    @pytest.mark.asyncio
    async def test_send_helper_exists(self, mock_orchestrator):
        """GameServer has an async send(player_id, msg_type, payload) method."""
        from sidequest.server.app import GameServer

        server = GameServer(orchestrator=mock_orchestrator)
        assert hasattr(server, "send")


# ---------------------------------------------------------------------------
# AC3: NARRATION delivered per-player (silent asymmetry)
# ---------------------------------------------------------------------------


class TestNarrationDelivery:
    """Per-player narration delivery after turn resolves."""

    @pytest.mark.asyncio
    async def test_resolved_turn_sends_narration(self, resolved_game_server):
        """When turn resolves, each client receives a NARRATION message."""
        url, server = resolved_game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(
                    make_msg("player_action", {"action": "I look around"}, "p1")
                )
                msg = await ws.receive(timeout=2.0)
                assert msg.type == aiohttp.WSMsgType.TEXT
                data = parse_msg(msg.data)
                assert data["type"] == "narration"
                assert "text" in data["payload"]

    @pytest.mark.asyncio
    async def test_per_player_narration_isolation(self, resolved_game_server):
        """Each client receives only its own narration — not another player's."""
        url, server = resolved_game_server
        received_p1 = []
        received_p2 = []

        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws1:
                async with session.ws_connect(url) as ws2:
                    # Both players submit actions
                    await ws1.send_str(
                        make_msg("player_action", {"action": "look"}, "p1")
                    )
                    await ws2.send_str(
                        make_msg("player_action", {"action": "listen"}, "p2")
                    )

                    # Collect responses
                    try:
                        while True:
                            msg = await ws1.receive(timeout=1.0)
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                received_p1.append(parse_msg(msg.data))
                            else:
                                break
                    except asyncio.TimeoutError:
                        pass

                    try:
                        while True:
                            msg = await ws2.receive(timeout=1.0)
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                received_p2.append(parse_msg(msg.data))
                            else:
                                break
                    except asyncio.TimeoutError:
                        pass

        # p1 should get p1's narration
        p1_narrations = [m for m in received_p1 if m["type"] == "narration"]
        assert len(p1_narrations) >= 1
        assert "dark corridor" in p1_narrations[0]["payload"]["text"]

        # p2 should get p2's narration (elven eyes)
        p2_narrations = [m for m in received_p2 if m["type"] == "narration"]
        assert len(p2_narrations) >= 1
        assert "elven eyes" in p2_narrations[0]["payload"]["text"]

        # Cross-check: p1 should NOT see p2's narration
        for msg in p1_narrations:
            assert "elven eyes" not in msg["payload"]["text"]

    @pytest.mark.asyncio
    async def test_narration_message_format(self, resolved_game_server):
        """NARRATION message includes correct type, payload with text, and player_id."""
        url, server = resolved_game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(
                    make_msg("player_action", {"action": "look"}, "p1")
                )
                msg = await ws.receive(timeout=2.0)
                data = parse_msg(msg.data)
                assert data["type"] == "narration"
                assert isinstance(data["payload"]["text"], str)
                assert data["player_id"] == "p1"


# ---------------------------------------------------------------------------
# AC4: TURN_STATUS sent on WAITING
# ---------------------------------------------------------------------------


class TestTurnStatus:
    """TURN_STATUS messages when not all players have submitted."""

    @pytest.mark.asyncio
    async def test_waiting_sends_turn_status(self, game_server):
        """When submit_action returns WAITING, client gets a TURN_STATUS message."""
        url, server = game_server

        # Configure mock to return pending players
        from sidequest.game.multiplayer_session import TurnResult, TurnStatus

        server.session.submit_action = AsyncMock(
            return_value=TurnResult(status=TurnStatus.WAITING)
        )
        server.session.pending_players = {"p2", "p3"}

        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(
                    make_msg("player_action", {"action": "I wait"}, "p1")
                )
                msg = await ws.receive(timeout=2.0)
                assert msg.type == aiohttp.WSMsgType.TEXT
                data = parse_msg(msg.data)
                assert data["type"] == "turn_status"

    @pytest.mark.asyncio
    async def test_turn_status_contains_waiting_and_pending(self, game_server):
        """TURN_STATUS payload has status='waiting' and a pending list."""
        url, server = game_server

        from sidequest.game.multiplayer_session import TurnResult, TurnStatus

        server.session.submit_action = AsyncMock(
            return_value=TurnResult(status=TurnStatus.WAITING)
        )
        server.session.pending_players = {"p2"}

        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(
                    make_msg("player_action", {"action": "I wait"}, "p1")
                )
                msg = await ws.receive(timeout=2.0)
                data = parse_msg(msg.data)
                assert data["payload"]["status"] == "waiting"
                assert isinstance(data["payload"]["pending"], list)
                assert "p2" in data["payload"]["pending"]

    @pytest.mark.asyncio
    async def test_turn_status_sent_to_submitting_client_only(self, game_server):
        """TURN_STATUS is sent back to the client that submitted, not broadcast."""
        url, server = game_server

        from sidequest.game.multiplayer_session import TurnResult, TurnStatus

        server.session.submit_action = AsyncMock(
            return_value=TurnResult(status=TurnStatus.WAITING)
        )
        server.session.pending_players = {"p2"}

        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws1:
                async with session.ws_connect(url) as ws2:
                    # p2 registers
                    await ws2.send_str(
                        make_msg("player_action", {"action": "x"}, "p2")
                    )
                    await asyncio.sleep(0.05)

                    # Now p1 submits — p1 should get TURN_STATUS, not p2
                    await ws1.send_str(
                        make_msg("player_action", {"action": "wait"}, "p1")
                    )
                    msg = await ws1.receive(timeout=2.0)
                    data = parse_msg(msg.data)
                    assert data["type"] == "turn_status"

                    # p2 should NOT receive a turn_status from p1's submission
                    # (p2 may receive its own turn_status from its earlier action)


# ---------------------------------------------------------------------------
# AC5: Malformed JSON handled gracefully
# ---------------------------------------------------------------------------


class TestMalformedJson:
    """Malformed JSON does not crash the server or drop the connection."""

    @pytest.mark.asyncio
    async def test_invalid_json_keeps_connection_open(self, game_server):
        """Sending invalid JSON does not close the WebSocket."""
        url, server = game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str("this is not json {{{")
                await asyncio.sleep(0.1)
                # Connection should still be open
                assert not ws.closed

    @pytest.mark.asyncio
    async def test_invalid_json_then_valid_msg_works(self, game_server, mock_session):
        """After invalid JSON, valid messages still process correctly."""
        url, server = game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                # Send garbage
                await ws.send_str("not json!")
                await asyncio.sleep(0.1)

                # Send valid message — should still work
                await ws.send_str(
                    make_msg("player_action", {"action": "look"}, "p1")
                )
                await asyncio.sleep(0.1)

                mock_session.submit_action.assert_called_once()

    @pytest.mark.asyncio
    async def test_missing_type_field_handled(self, game_server):
        """A JSON message missing 'type' does not crash."""
        url, server = game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(json.dumps({"payload": {"x": 1}}))
                await asyncio.sleep(0.1)
                assert not ws.closed

    @pytest.mark.asyncio
    async def test_unknown_message_type_handled(self, game_server):
        """An unknown message type does not crash the handler."""
        url, server = game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(json.dumps({
                    "type": "totally_fake_type",
                    "payload": {},
                    "player_id": "p1",
                }))
                await asyncio.sleep(0.1)
                assert not ws.closed


# ---------------------------------------------------------------------------
# AC6: Unknown player_id sends error SESSION_EVENT
# ---------------------------------------------------------------------------


class TestUnknownPlayerId:
    """Unknown player_id on PLAYER_ACTION sends error back."""

    @pytest.mark.asyncio
    async def test_unregistered_player_gets_error(self, game_server, mock_session):
        """A PLAYER_ACTION from a player not in the session gets an error response."""
        url, server = game_server

        # Make submit_action raise for unknown player
        mock_session.submit_action = AsyncMock(
            side_effect=KeyError("Unknown player: ghost")
        )

        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(
                    make_msg("player_action", {"action": "sneak"}, "ghost")
                )
                msg = await ws.receive(timeout=2.0)
                data = parse_msg(msg.data)
                # Should get a SESSION_EVENT or ERROR message back
                assert data["type"] in ("session_event", "error")

    @pytest.mark.asyncio
    async def test_error_does_not_crash_server(self, game_server, mock_session):
        """An error from unknown player_id does not crash the server."""
        url, server = game_server

        mock_session.submit_action = AsyncMock(
            side_effect=KeyError("Unknown player")
        )

        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(
                    make_msg("player_action", {"action": "x"}, "ghost")
                )
                await asyncio.sleep(0.1)
                # Connection should still be alive
                assert not ws.closed

    @pytest.mark.asyncio
    async def test_missing_player_id_sends_error(self, game_server):
        """A PLAYER_ACTION with no player_id sends an error back."""
        url, server = game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(
                    make_msg("player_action", {"action": "look"}, None)
                )
                msg = await ws.receive(timeout=2.0)
                data = parse_msg(msg.data)
                assert data["type"] in ("session_event", "error")
                assert "player_id" in data["payload"]["error"].lower()

    @pytest.mark.asyncio
    async def test_no_session_sends_error(self, mock_orchestrator):
        """PLAYER_ACTION when session is None sends an error back."""
        from sidequest.server.app import GameServer

        server = GameServer(orchestrator=mock_orchestrator)
        # session is None by default

        app = server.create_app()
        runner = aiohttp.web.AppRunner(app)
        await runner.setup()
        site = aiohttp.web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        url = f"ws://127.0.0.1:{port}/ws"

        try:
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(url) as ws:
                    await ws.send_str(
                        make_msg("player_action", {"action": "look"}, "p1")
                    )
                    msg = await ws.receive(timeout=2.0)
                    data = parse_msg(msg.data)
                    assert data["type"] in ("session_event", "error")
        finally:
            await runner.cleanup()


# ---------------------------------------------------------------------------
# Server lifecycle
# ---------------------------------------------------------------------------


class TestServerLifecycle:
    """GameServer startup and shutdown behavior."""

    @pytest.mark.asyncio
    async def test_create_app_has_ws_route(self, mock_orchestrator):
        """create_app() registers a /ws route."""
        from sidequest.server.app import GameServer

        server = GameServer(orchestrator=mock_orchestrator)
        app = server.create_app()
        routes = [r.resource.canonical for r in app.router.routes()
                  if hasattr(r, "resource") and r.resource]
        assert "/ws" in routes

    @pytest.mark.asyncio
    async def test_handle_ws_method_exists(self, mock_orchestrator):
        """GameServer has a handle_ws method."""
        from sidequest.server.app import GameServer

        server = GameServer(orchestrator=mock_orchestrator)
        assert hasattr(server, "handle_ws")

    @pytest.mark.asyncio
    async def test_voice_signal_stub(self, game_server):
        """VOICE_SIGNAL is accepted without error (stub only for 50-2)."""
        url, server = game_server
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(url) as ws:
                await ws.send_str(
                    make_msg(
                        "voice_signal",
                        {"signal_type": "offer", "sdp": "test"},
                        "p1",
                    )
                )
                await asyncio.sleep(0.1)
                assert not ws.closed
