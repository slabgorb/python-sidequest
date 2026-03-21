"""Tests for TranscriptRouter — routes voice transcripts to orchestrator.

Story 33-4: Transcript routing
Maps Discord user IDs to character names and routes formatted
transcripts into the orchestrator.

Acceptance criteria covered:
  - AC1: Resolves user ID to character name
  - AC2: Routes to orchestrator.handle_player_input()
  - AC3: Barrier-sync uses submit_action()
  - AC4: Unknown user IDs logged and skipped
  - AC5: Orchestrator sees transcript as regular text input
  - AC6: Unit tests with mocked orchestrator
"""

from __future__ import annotations

import logging
from unittest.mock import AsyncMock, MagicMock, PropertyMock

import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

USER_A_ID = 111
USER_B_ID = 222
UNKNOWN_ID = 999


@pytest.fixture
def character_a():
    """Character for player A."""
    char = MagicMock()
    char.name = "Thorin"
    return char


@pytest.fixture
def character_b():
    """Character for player B."""
    char = MagicMock()
    char.name = "Elara"
    return char


@pytest.fixture
def mock_session(character_a, character_b):
    """Mock MultiplayerSession with player mappings."""
    session = MagicMock()
    session.players = {
        str(USER_A_ID): character_a,
        str(USER_B_ID): character_b,
    }
    session.barrier_sync_active = False
    session.submit_action = AsyncMock()
    return session


@pytest.fixture
def mock_orchestrator():
    """Mock orchestrator with handle_player_input."""
    orch = MagicMock()
    orch.handle_player_input = AsyncMock(return_value="The cavern echoes with your footsteps.")
    return orch


@pytest.fixture
def transcript_a():
    """A transcript from player A."""
    from sidequest.discord.transcript_router import Transcript

    return Transcript(text="I search the room for traps", user_id=USER_A_ID, duration_ms=2500.0)


@pytest.fixture
def transcript_b():
    """A transcript from player B."""
    from sidequest.discord.transcript_router import Transcript

    return Transcript(text="I cast detect magic", user_id=USER_B_ID, duration_ms=1800.0)


@pytest.fixture
def router(mock_session, mock_orchestrator):
    from sidequest.discord.transcript_router import TranscriptRouter

    return TranscriptRouter(session=mock_session, orchestrator=mock_orchestrator)


# ---------------------------------------------------------------------------
# AC1: Resolves user ID to character name
# ---------------------------------------------------------------------------


class TestCharacterResolution:
    """AC1: TranscriptRouter resolves Discord user ID to character name."""

    def test_resolves_known_user(self, router, character_a):
        name = router.resolve_character(USER_A_ID)
        assert name == "Thorin"

    def test_resolves_second_user(self, router, character_b):
        name = router.resolve_character(USER_B_ID)
        assert name == "Elara"

    def test_unknown_user_returns_none(self, router):
        name = router.resolve_character(UNKNOWN_ID)
        assert name is None


# ---------------------------------------------------------------------------
# AC2: Routes to orchestrator.handle_player_input()
# ---------------------------------------------------------------------------


class TestOrchestratorRouting:
    """AC2: Formatted transcript routed to handle_player_input()."""

    @pytest.mark.asyncio
    async def test_routes_to_orchestrator(self, router, mock_orchestrator, transcript_a):
        result = await router.route(transcript_a)
        mock_orchestrator.handle_player_input.assert_awaited_once()
        # Check the formatted string
        call_args = mock_orchestrator.handle_player_input.call_args[0][0]
        assert "Thorin" in call_args
        assert "I search the room for traps" in call_args

    @pytest.mark.asyncio
    async def test_returns_orchestrator_response(self, router, transcript_a):
        result = await router.route(transcript_a)
        assert result == "The cavern echoes with your footsteps."

    @pytest.mark.asyncio
    async def test_formats_as_character_colon_text(
        self, router, mock_orchestrator, transcript_a
    ):
        await router.route(transcript_a)
        call_args = mock_orchestrator.handle_player_input.call_args[0][0]
        assert call_args == "Thorin: I search the room for traps"


# ---------------------------------------------------------------------------
# AC3: Barrier-sync uses submit_action()
# ---------------------------------------------------------------------------


class TestBarrierSync:
    """AC3: If barrier-sync is active, use submit_action()."""

    @pytest.mark.asyncio
    async def test_barrier_sync_uses_submit_action(
        self, router, mock_session, mock_orchestrator, transcript_a
    ):
        mock_session.barrier_sync_active = True
        await router.route(transcript_a)
        mock_session.submit_action.assert_awaited_once()
        mock_orchestrator.handle_player_input.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_barrier_sync_passes_player_id_and_text(
        self, router, mock_session, transcript_a
    ):
        mock_session.barrier_sync_active = True
        await router.route(transcript_a)
        call_args = mock_session.submit_action.call_args
        assert str(USER_A_ID) in str(call_args)


# ---------------------------------------------------------------------------
# AC4: Unknown user IDs logged and skipped
# ---------------------------------------------------------------------------


class TestUnknownUsers:
    """AC4: Unknown user IDs logged at warning level and skipped."""

    @pytest.mark.asyncio
    async def test_unknown_user_returns_none(self, router):
        from sidequest.discord.transcript_router import Transcript

        t = Transcript(text="hello", user_id=UNKNOWN_ID, duration_ms=500.0)
        result = await router.route(t)
        assert result is None

    @pytest.mark.asyncio
    async def test_unknown_user_logs_warning(self, router, caplog):
        from sidequest.discord.transcript_router import Transcript

        t = Transcript(text="hello", user_id=UNKNOWN_ID, duration_ms=500.0)
        with caplog.at_level(logging.WARNING):
            await router.route(t)
        assert any("unknown" in r.message.lower() or str(UNKNOWN_ID) in r.message
                    for r in caplog.records)

    @pytest.mark.asyncio
    async def test_unknown_user_does_not_call_orchestrator(
        self, router, mock_orchestrator
    ):
        from sidequest.discord.transcript_router import Transcript

        t = Transcript(text="hello", user_id=UNKNOWN_ID, duration_ms=500.0)
        await router.route(t)
        mock_orchestrator.handle_player_input.assert_not_awaited()


# ---------------------------------------------------------------------------
# AC5: No special voice-mode flag
# ---------------------------------------------------------------------------


class TestNoVoiceFlag:
    """AC5: Orchestrator receives plain text, no voice-mode markers."""

    @pytest.mark.asyncio
    async def test_no_voice_prefix(self, router, mock_orchestrator, transcript_a):
        await router.route(transcript_a)
        call_args = mock_orchestrator.handle_player_input.call_args[0][0]
        assert "[voice]" not in call_args.lower()
        assert "voice" not in call_args.lower()


# ---------------------------------------------------------------------------
# AC6: Batch routing
# ---------------------------------------------------------------------------


class TestBatchRouting:
    """Route a batch of transcripts (from debounce)."""

    @pytest.mark.asyncio
    async def test_route_batch(self, router, mock_orchestrator, transcript_a, transcript_b):
        results = await router.route_batch([transcript_a, transcript_b])
        assert mock_orchestrator.handle_player_input.await_count == 1
        # Batch should combine into a single call
        call_args = mock_orchestrator.handle_player_input.call_args[0][0]
        assert "Thorin" in call_args
        assert "Elara" in call_args

    @pytest.mark.asyncio
    async def test_route_batch_empty(self, router, mock_orchestrator):
        results = await router.route_batch([])
        mock_orchestrator.handle_player_input.assert_not_awaited()
