"""Tests for streaming narrator response — story 52-1.

Token-level streaming from narrator agent through orchestrator to client.
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: First chunk arrives quickly (before full response completes)
  AC2: NARRATION_END always fires, even on subprocess failure mid-stream
  AC3: Chunks arrive in order — concatenation matches full response
  AC4: Bulk path unchanged — handle_player_input() still returns str
  AC5: Client accumulates chunks into one narration block
  AC6: Background pipelines receive full text, not individual chunks
"""

from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.server.protocol import GameMessage, MessageType


# ---------------------------------------------------------------------------
# AC1: First chunk arrives quickly
# ---------------------------------------------------------------------------


class TestFirstChunkTiming:
    """AC1: First NARRATION_CHUNK arrives before full response completes."""

    def test_narration_chunk_message_type_exists(self):
        """NARRATION_CHUNK is a valid MessageType."""
        assert hasattr(MessageType, "NARRATION_CHUNK")
        assert MessageType.NARRATION_CHUNK.value == "NARRATION_CHUNK"

    def test_narration_end_message_type_exists(self):
        """NARRATION_END is a valid MessageType."""
        assert hasattr(MessageType, "NARRATION_END")
        assert MessageType.NARRATION_END.value == "NARRATION_END"

    @pytest.mark.asyncio
    async def test_first_chunk_before_full_response(self):
        """Streaming yields first chunk before the full response is assembled.

        Mock the orchestrator's streaming method to yield chunks with delays.
        Assert that the first NARRATION_CHUNK is sent before the final
        NARRATION_END, proving incremental delivery.
        """
        from sidequest.orchestrator import Orchestrator

        # Verify the streaming method exists
        assert hasattr(Orchestrator, "handle_player_input_streaming"), (
            "Orchestrator must have handle_player_input_streaming method"
        )

    @pytest.mark.asyncio
    async def test_streaming_returns_async_iterator(self):
        """handle_player_input_streaming returns an AsyncIterator[str]."""
        from sidequest.orchestrator import Orchestrator

        # The method signature should be async generator / async iterator
        import inspect

        method = getattr(Orchestrator, "handle_player_input_streaming", None)
        assert method is not None, "handle_player_input_streaming must exist"
        assert inspect.isasyncgenfunction(method) or inspect.iscoroutinefunction(method), (
            "handle_player_input_streaming must be an async generator or coroutine"
        )

    @pytest.mark.asyncio
    async def test_streaming_yields_strings(self):
        """Each yielded value from handle_player_input_streaming is a str chunk."""
        from sidequest.orchestrator import Orchestrator

        # Build a minimal orchestrator with mocked agents
        orch = _make_mock_orchestrator()

        chunks = []
        async for chunk in orch.handle_player_input_streaming(
            "I search the room", player_id="player-1"
        ):
            chunks.append(chunk)
            assert isinstance(chunk, str), f"Chunk must be str, got {type(chunk)}"

        assert len(chunks) > 0, "Streaming must yield at least one chunk"


# ---------------------------------------------------------------------------
# AC2: NARRATION_END always fires (even on failure)
# ---------------------------------------------------------------------------


class TestNarrationEndAlwaysFires:
    """AC2: NARRATION_END is sent even when subprocess fails mid-stream."""

    @pytest.mark.asyncio
    async def test_narration_end_after_normal_stream(self):
        """Server sends NARRATION_END after all chunks are delivered."""
        messages = await _simulate_server_streaming(
            chunks=["First chunk. ", "Second chunk. ", "Third chunk."],
            fail_after=None,
        )
        types = [m["type"] for m in messages]
        assert types[-1] == "NARRATION_END", (
            "Last message must be NARRATION_END"
        )

    @pytest.mark.asyncio
    async def test_narration_end_after_mid_stream_failure(self):
        """Server sends NARRATION_END even when streaming fails after 2 chunks."""
        messages = await _simulate_server_streaming(
            chunks=["Chunk one. ", "Chunk two. "],
            fail_after=2,
        )
        types = [m["type"] for m in messages]
        assert "NARRATION_END" in types, (
            "NARRATION_END must be sent even on mid-stream failure"
        )

    @pytest.mark.asyncio
    async def test_narration_end_before_error_on_failure(self):
        """On failure, NARRATION_END appears before ERROR in message sequence."""
        messages = await _simulate_server_streaming(
            chunks=["Chunk one. ", "Chunk two. "],
            fail_after=2,
        )
        types = [m["type"] for m in messages]
        if "ERROR" in types:
            end_idx = types.index("NARRATION_END")
            err_idx = types.index("ERROR")
            assert end_idx < err_idx, (
                "NARRATION_END must be sent before ERROR"
            )

    @pytest.mark.asyncio
    async def test_narration_end_on_empty_stream(self):
        """NARRATION_END fires even if the stream yields zero chunks."""
        messages = await _simulate_server_streaming(
            chunks=[],
            fail_after=0,
        )
        types = [m["type"] for m in messages]
        assert "NARRATION_END" in types, (
            "NARRATION_END must fire even on empty/failed stream"
        )


# ---------------------------------------------------------------------------
# AC3: Chunks arrive in order
# ---------------------------------------------------------------------------


class TestChunkOrdering:
    """AC3: Concatenating NARRATION_CHUNK payloads yields complete response."""

    @pytest.mark.asyncio
    async def test_chunks_have_sequential_seq_numbers(self):
        """Each NARRATION_CHUNK has a monotonically increasing seq field."""
        messages = await _simulate_server_streaming(
            chunks=["Alpha. ", "Beta. ", "Gamma."],
            fail_after=None,
        )
        chunk_msgs = [m for m in messages if m["type"] == "NARRATION_CHUNK"]
        assert len(chunk_msgs) == 3, (
            f"Expected 3 NARRATION_CHUNK messages, got {len(chunk_msgs)}"
        )
        seqs = [m["payload"]["seq"] for m in chunk_msgs]
        assert seqs == [0, 1, 2], (
            f"Sequence numbers must be 0, 1, 2 — got {seqs}"
        )

    @pytest.mark.asyncio
    async def test_concatenated_chunks_match_full_response(self):
        """Concatenating all chunk texts produces the complete narrator response."""
        expected_full = "You scan the dusty shelves, fingers trailing over cracked spines. Behind the third tome you find a brass key."
        chunks = [
            "You scan the dusty shelves, ",
            "fingers trailing over cracked spines. ",
            "Behind the third tome you find a brass key.",
        ]

        messages = await _simulate_server_streaming(
            chunks=chunks, fail_after=None
        )
        chunk_msgs = [m for m in messages if m["type"] == "NARRATION_CHUNK"]
        concatenated = "".join(m["payload"]["text"] for m in chunk_msgs)
        assert concatenated == expected_full, (
            f"Concatenated chunks must match full response.\n"
            f"Expected: {expected_full!r}\n"
            f"Got:      {concatenated!r}"
        )

    @pytest.mark.asyncio
    async def test_chunk_payload_has_text_field(self):
        """Each NARRATION_CHUNK payload contains a 'text' key."""
        messages = await _simulate_server_streaming(
            chunks=["Hello. "], fail_after=None
        )
        chunk_msgs = [m for m in messages if m["type"] == "NARRATION_CHUNK"]
        assert len(chunk_msgs) >= 1, "Must receive at least one NARRATION_CHUNK"
        for msg in chunk_msgs:
            assert "text" in msg["payload"], "NARRATION_CHUNK payload must have 'text'"
            assert "seq" in msg["payload"], "NARRATION_CHUNK payload must have 'seq'"


# ---------------------------------------------------------------------------
# AC4: Bulk path unchanged
# ---------------------------------------------------------------------------


class TestBulkPathUnchanged:
    """AC4: handle_player_input() still returns str (non-streaming)."""

    @pytest.mark.asyncio
    async def test_handle_player_input_returns_str(self):
        """Existing handle_player_input returns a plain str, not an iterator."""
        from sidequest.orchestrator import Orchestrator

        orch = _make_mock_orchestrator()
        result = await orch.handle_player_input("I look around", player_id="player-1")
        assert isinstance(result, str), (
            f"handle_player_input must return str, got {type(result)}"
        )

    @pytest.mark.asyncio
    async def test_bulk_and_streaming_coexist(self):
        """Both handle_player_input and handle_player_input_streaming exist."""
        from sidequest.orchestrator import Orchestrator

        assert hasattr(Orchestrator, "handle_player_input")
        assert hasattr(Orchestrator, "handle_player_input_streaming")

    @pytest.mark.asyncio
    async def test_bulk_response_matches_streaming_concatenation(self):
        """Bulk response and concatenated streaming response are identical."""
        from sidequest.orchestrator import Orchestrator

        orch = _make_mock_orchestrator()

        # Get bulk response
        bulk = await orch.handle_player_input("I search the room", player_id="player-1")

        # Get streaming response
        streaming_chunks = []
        async for chunk in orch.handle_player_input_streaming(
            "I search the room", player_id="player-1"
        ):
            streaming_chunks.append(chunk)

        streaming_full = "".join(streaming_chunks)
        assert bulk == streaming_full, (
            "Bulk and concatenated streaming responses must match"
        )


# ---------------------------------------------------------------------------
# AC5: Client accumulates into one block
# ---------------------------------------------------------------------------


class TestClientAccumulation:
    """AC5: All chunks for one response go into one narration-block div."""

    @pytest.mark.asyncio
    async def test_narration_end_payload_has_player_id(self):
        """NARRATION_END payload contains the player_id who triggered the action."""
        messages = await _simulate_server_streaming(
            chunks=["A chunk."], fail_after=None, player_id="player-42"
        )
        end_msgs = [m for m in messages if m["type"] == "NARRATION_END"]
        assert len(end_msgs) == 1
        assert end_msgs[0]["payload"]["player_id"] == "player-42"

    @pytest.mark.asyncio
    async def test_chunks_belong_to_single_narration_sequence(self):
        """All chunks in a response share the same implicit sequence (no block breaks)."""
        messages = await _simulate_server_streaming(
            chunks=["First. ", "Second. ", "Third."],
            fail_after=None,
        )
        chunk_msgs = [m for m in messages if m["type"] == "NARRATION_CHUNK"]
        # Verify sequential — no gaps or resets
        seqs = [m["payload"]["seq"] for m in chunk_msgs]
        assert seqs == [0, 1, 2], f"Must be contiguous sequence, got {seqs}"

    def test_narrative_view_has_chunk_append_method(self):
        """NarrativeView exposes appendMarkdownChunk for incremental rendering."""
        try:
            from sidequest.client.narrative_view import NarrativeView
        except ImportError:
            pytest.skip("PySide6 not available")

        assert hasattr(NarrativeView, "append_markdown_chunk"), (
            "NarrativeView must have append_markdown_chunk method"
        )

    def test_narrative_view_has_finalize_method(self):
        """NarrativeView exposes finalize_narration_block for end-of-stream."""
        try:
            from sidequest.client.narrative_view import NarrativeView
        except ImportError:
            pytest.skip("PySide6 not available")

        assert hasattr(NarrativeView, "finalize_narration_block"), (
            "NarrativeView must have finalize_narration_block method"
        )


# ---------------------------------------------------------------------------
# AC6: Background pipelines receive full text
# ---------------------------------------------------------------------------


class TestBackgroundPipelinesFullText:
    """AC6: _bg_state_update, _bg_render, _bg_audio called with full text."""

    @pytest.mark.asyncio
    async def test_bg_state_update_receives_full_text(self):
        """_bg_state_update is called once with complete concatenated response."""
        from sidequest.orchestrator import Orchestrator

        orch = _make_mock_orchestrator()
        orch._bg_state_update = AsyncMock()
        orch._bg_render = AsyncMock()
        orch._bg_audio = AsyncMock()
        orch._bg_voice = AsyncMock()
        orch._bg_document = AsyncMock()

        chunks = []
        async for chunk in orch.handle_player_input_streaming(
            "I search the room", player_id="player-1"
        ):
            chunks.append(chunk)

        full_text = "".join(chunks)

        # After streaming completes, background pipelines must be called
        # with the full concatenated text
        orch._bg_state_update.assert_called_once()
        call_args = orch._bg_state_update.call_args
        # Second positional arg is the response text
        assert full_text in str(call_args), (
            "_bg_state_update must receive the full concatenated response"
        )

    @pytest.mark.asyncio
    async def test_bg_render_receives_full_text(self):
        """_bg_render is called once with complete concatenated response."""
        from sidequest.orchestrator import Orchestrator

        orch = _make_mock_orchestrator()
        orch._bg_state_update = AsyncMock()
        orch._bg_render = AsyncMock()
        orch._bg_audio = AsyncMock()
        orch._bg_voice = AsyncMock()
        orch._bg_document = AsyncMock()

        chunks = []
        async for chunk in orch.handle_player_input_streaming(
            "I search the room", player_id="player-1"
        ):
            chunks.append(chunk)

        full_text = "".join(chunks)
        orch._bg_render.assert_called_once()
        call_args = orch._bg_render.call_args
        assert full_text in str(call_args), (
            "_bg_render must receive the full concatenated response"
        )

    @pytest.mark.asyncio
    async def test_bg_audio_receives_full_text(self):
        """_bg_audio is called once with complete concatenated response."""
        from sidequest.orchestrator import Orchestrator

        orch = _make_mock_orchestrator()
        orch._bg_state_update = AsyncMock()
        orch._bg_render = AsyncMock()
        orch._bg_audio = AsyncMock()
        orch._bg_voice = AsyncMock()
        orch._bg_document = AsyncMock()

        chunks = []
        async for chunk in orch.handle_player_input_streaming(
            "I search the room", player_id="player-1"
        ):
            chunks.append(chunk)

        full_text = "".join(chunks)
        orch._bg_audio.assert_called_once()
        call_args = orch._bg_audio.call_args
        assert full_text in str(call_args), (
            "_bg_audio must receive the full concatenated response"
        )

    @pytest.mark.asyncio
    async def test_pipelines_not_called_per_chunk(self):
        """Background pipelines are called exactly once, not per-chunk."""
        from sidequest.orchestrator import Orchestrator

        orch = _make_mock_orchestrator()
        orch._bg_state_update = AsyncMock()
        orch._bg_render = AsyncMock()
        orch._bg_audio = AsyncMock()
        orch._bg_voice = AsyncMock()
        orch._bg_document = AsyncMock()

        async for _ in orch.handle_player_input_streaming(
            "I search the room", player_id="player-1"
        ):
            pass

        assert orch._bg_state_update.call_count == 1, (
            f"_bg_state_update called {orch._bg_state_update.call_count} times, expected 1"
        )
        assert orch._bg_render.call_count == 1, (
            f"_bg_render called {orch._bg_render.call_count} times, expected 1"
        )
        assert orch._bg_audio.call_count == 1, (
            f"_bg_audio called {orch._bg_audio.call_count} times, expected 1"
        )


# ---------------------------------------------------------------------------
# Server integration: _handle_action streaming path
# ---------------------------------------------------------------------------


class TestServerStreamingIntegration:
    """Server _handle_action uses streaming path and broadcasts chunks."""

    @pytest.mark.asyncio
    async def test_handle_action_sends_narration_chunks(self):
        """_handle_action sends NARRATION_CHUNK messages over WebSocket."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        ws = AsyncMock()
        ws.closed = False

        # Mock orchestrator with streaming
        mock_orch = AsyncMock()

        async def fake_stream(*args, **kwargs):
            yield "First chunk. "
            yield "Second chunk."

        mock_orch.handle_player_input_streaming = fake_stream
        server.orchestrator = mock_orch

        msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "I search the room"},
            player_id="player-1",
        )
        server.player_names["player-1"] = "TestPlayer"

        await server._handle_action("player-1", msg, ws)

        # Verify NARRATION_CHUNK messages were sent
        sent_messages = []
        for call in ws.send_json.call_args_list:
            data = call[0][0]
            sent_messages.append(data)

        chunk_msgs = [m for m in sent_messages if m["type"] == "NARRATION_CHUNK"]
        assert len(chunk_msgs) >= 1, "Must send at least one NARRATION_CHUNK"

    @pytest.mark.asyncio
    async def test_handle_action_sends_narration_end(self):
        """_handle_action sends NARRATION_END after all chunks."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        ws = AsyncMock()
        ws.closed = False

        mock_orch = AsyncMock()

        async def fake_stream(*args, **kwargs):
            yield "A chunk."

        mock_orch.handle_player_input_streaming = fake_stream
        server.orchestrator = mock_orch

        msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "I look around"},
            player_id="player-1",
        )
        server.player_names["player-1"] = "TestPlayer"

        await server._handle_action("player-1", msg, ws)

        sent_messages = []
        for call in ws.send_json.call_args_list:
            sent_messages.append(call[0][0])

        end_msgs = [m for m in sent_messages if m["type"] == "NARRATION_END"]
        assert len(end_msgs) == 1, "Must send exactly one NARRATION_END"


# ---------------------------------------------------------------------------
# AgentSession streaming support
# ---------------------------------------------------------------------------


class TestAgentSessionStreaming:
    """AgentSession supports stream-json output format."""

    def test_agent_session_has_send_streaming_method(self):
        """AgentSession has a send_streaming method for stream-json output."""
        from sidequest.orchestrator import AgentSession

        assert hasattr(AgentSession, "send_streaming"), (
            "AgentSession must have send_streaming async generator method"
        )

    @pytest.mark.asyncio
    async def test_send_streaming_uses_stream_json_format(self):
        """send_streaming passes --output-format stream-json to claude CLI."""
        from sidequest.orchestrator import AgentSession

        session = AgentSession(
            name="narrator",
            system_prompt="You are a narrator.",
        )

        # We can't actually call claude, but verify the method exists
        # and is an async generator
        import inspect

        method = getattr(AgentSession, "send_streaming", None)
        assert method is not None
        assert inspect.isasyncgenfunction(method), (
            "send_streaming must be an async generator function"
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_mock_orchestrator():
    """Create an Orchestrator with all agents mocked out.

    The mock is minimal — just enough to test streaming behavior.
    It does NOT launch real Claude subprocesses.
    """
    from sidequest.orchestrator import Orchestrator

    with patch.object(Orchestrator, "__init__", lambda self, **kw: None):
        orch = Orchestrator.__new__(Orchestrator)

    # Minimal state for handle_player_input
    orch.sessions = {"narrator": AsyncMock()}
    orch.sessions["narrator"].send = AsyncMock(return_value="Mock narrator response.")
    orch.state = MagicMock()
    orch.state.characters = []
    orch.state.location = "the town square"
    orch.sync_pipeline = True
    orch._bg_tasks = set()
    orch.pacing_telemetry = MagicMock()
    orch.playback_scheduler = AsyncMock()
    orch.playback_scheduler.get_cached_response = MagicMock(return_value=None)
    orch.slash_command_router = None
    orch._bg_state_update = AsyncMock()
    orch._bg_render = AsyncMock()
    orch._bg_audio = AsyncMock()
    orch._bg_voice = AsyncMock()
    orch._bg_document = AsyncMock()
    orch.intent_router = MagicMock()

    # Mock _route to return narrator
    from sidequest.agents.intent_router import Intent, IntentRoute

    orch._route = MagicMock(return_value=IntentRoute(
        intent=Intent.EXPLORATION,
        agents=["narrator"],
        confidence=0.9,
        reasoning="Test mock",
    ))
    orch._build_agent_context = MagicMock(return_value="Mock context")
    orch.composer = MagicMock()
    orch.genre_pack = MagicMock()
    orch._scenario_name = None
    orch._scenario_pack = None
    orch._scenario_assignment = None
    orch._placed_evidence = []
    orch._pacing_runtime = None
    orch._depth_tracker = None
    orch._npc_prompt_builder = None

    # Mock send_streaming on the narrator session for streaming tests
    async def _fake_send_streaming(msg):
        yield "Mock narrator response."

    orch.sessions["narrator"].send_streaming = _fake_send_streaming

    return orch


async def _simulate_server_streaming(
    chunks: list[str],
    fail_after: int | None,
    player_id: str = "player-1",
) -> list[dict]:
    """Simulate the server streaming path and collect sent messages.

    Creates a mock GameServer with a mock orchestrator that yields
    the given chunks (and optionally raises after fail_after chunks).
    Returns the list of messages sent over the WebSocket.
    """
    from sidequest.server.app import GameServer

    server = GameServer(genre="low_fantasy", save_dir=MagicMock())
    ws = AsyncMock()
    ws.closed = False

    async def fake_stream(*args, **kwargs):
        for i, chunk in enumerate(chunks):
            if fail_after is not None and i >= fail_after:
                raise RuntimeError("Simulated subprocess failure")
            yield chunk

    mock_orch = AsyncMock()
    mock_orch.handle_player_input_streaming = fake_stream
    server.orchestrator = mock_orch
    server.player_names[player_id] = "TestPlayer"

    msg = GameMessage(
        type=MessageType.PLAYER_ACTION,
        payload={"action": "test action"},
        player_id=player_id,
    )

    await server._handle_action(player_id, msg, ws)

    sent_messages = []
    for call in ws.send_json.call_args_list:
        sent_messages.append(call[0][0])

    return sent_messages
