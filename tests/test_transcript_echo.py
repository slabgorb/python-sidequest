"""Tests for TranscriptEcho — voice transcript display with correction window.

Story 33-5: Transcript echo and correction

Acceptance criteria covered:
  - AC1: Transcript appears in text channel as formatted embed
  - AC2: Correction within 10s replaces original text
  - AC3: No correction → original proceeds to orchestrator
  - AC4: Correction window does not block other players
  - AC5: Unit tests verify timing and text replacement
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

USER_A_ID = 111
USER_B_ID = 222


def _make_transcript(text: str, user_id: int = USER_A_ID):
    from sidequest.discord.transcript_router import Transcript

    return Transcript(text=text, user_id=user_id, duration_ms=2000.0)


@pytest.fixture
def mock_channel():
    channel = MagicMock()
    channel.send = AsyncMock(return_value=MagicMock())
    return channel


@pytest.fixture
def finalized_calls():
    return []


@pytest.fixture
def on_finalized(finalized_calls):
    async def _cb(transcript, final_text):
        finalized_calls.append((transcript, final_text))

    return _cb


@pytest.fixture
def resolve_char():
    mapping = {USER_A_ID: "Thorin", USER_B_ID: "Elara"}

    def _resolve(uid):
        return mapping.get(uid)

    return _resolve


@pytest.fixture
def echo(mock_channel, resolve_char, on_finalized):
    from sidequest.discord.transcript_echo import TranscriptEcho

    return TranscriptEcho(
        channel=mock_channel,
        resolve_character=resolve_char,
        on_finalized=on_finalized,
    )


# ---------------------------------------------------------------------------
# AC1: Transcript appears as formatted embed
# ---------------------------------------------------------------------------


class TestEchoPosting:
    """AC1: Transcript echoed to text channel as a Discord embed."""

    @pytest.mark.asyncio
    async def test_posts_embed_to_channel(self, echo, mock_channel):
        t = _make_transcript("I search the altar")
        await echo.echo(t)
        mock_channel.send.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_embed_contains_character_name(self, echo, mock_channel):
        t = _make_transcript("I search the altar")
        await echo.echo(t)
        call_kwargs = mock_channel.send.call_args[1]
        embed = call_kwargs["embed"]
        assert "Thorin" in embed.description

    @pytest.mark.asyncio
    async def test_embed_contains_transcript_text(self, echo, mock_channel):
        t = _make_transcript("I search the altar")
        await echo.echo(t)
        call_kwargs = mock_channel.send.call_args[1]
        embed = call_kwargs["embed"]
        assert "I search the altar" in embed.description

    @pytest.mark.asyncio
    async def test_embed_has_voice_label(self, echo, mock_channel):
        t = _make_transcript("I search the altar")
        await echo.echo(t)
        call_kwargs = mock_channel.send.call_args[1]
        embed = call_kwargs["embed"]
        assert "(voice)" in embed.description

    @pytest.mark.asyncio
    async def test_embed_has_correction_hint(self, echo, mock_channel):
        t = _make_transcript("I search the altar")
        await echo.echo(t)
        call_kwargs = mock_channel.send.call_args[1]
        embed = call_kwargs["embed"]
        assert embed.footer.text is not None
        assert "correct" in embed.footer.text.lower()


# ---------------------------------------------------------------------------
# AC2: Correction within window replaces text
# ---------------------------------------------------------------------------


class TestCorrectionWindow:
    """AC2: Player typing a correction replaces the transcript text."""

    @pytest.mark.asyncio
    async def test_correction_replaces_text(self, echo, finalized_calls):
        t = _make_transcript("I cast fire all")
        await echo.echo(t)
        result = await echo.handle_correction(USER_A_ID, "I cast fireball")
        assert result is True
        # Allow finalization
        await asyncio.sleep(0.05)
        assert len(finalized_calls) == 1
        assert finalized_calls[0][1] == "I cast fireball"

    @pytest.mark.asyncio
    async def test_correction_for_unknown_user_returns_false(self, echo):
        result = await echo.handle_correction(999, "whatever")
        assert result is False

    @pytest.mark.asyncio
    async def test_has_pending_after_echo(self, echo):
        t = _make_transcript("hello")
        await echo.echo(t)
        assert echo.has_pending(USER_A_ID) is True

    @pytest.mark.asyncio
    async def test_no_pending_after_correction(self, echo):
        t = _make_transcript("hello")
        await echo.echo(t)
        await echo.handle_correction(USER_A_ID, "hi")
        await asyncio.sleep(0.05)
        assert echo.has_pending(USER_A_ID) is False


# ---------------------------------------------------------------------------
# AC3: No correction → original text proceeds
# ---------------------------------------------------------------------------


class TestNoCorrectionTimeout:
    """AC3: If no correction received, original text proceeds."""

    @pytest.mark.asyncio
    async def test_original_text_after_timeout(self, echo, finalized_calls):
        from sidequest.discord import transcript_echo

        # Temporarily shorten the window for test speed
        original = transcript_echo.CORRECTION_WINDOW_SECONDS
        transcript_echo.CORRECTION_WINDOW_SECONDS = 0.1
        try:
            t = _make_transcript("I search the altar")
            await echo.echo(t)
            await asyncio.sleep(0.25)
            assert len(finalized_calls) == 1
            assert finalized_calls[0][1] == "I search the altar"
        finally:
            transcript_echo.CORRECTION_WINDOW_SECONDS = original


# ---------------------------------------------------------------------------
# AC4: Concurrent players don't block each other
# ---------------------------------------------------------------------------


class TestConcurrentPlayers:
    """AC4: Correction window doesn't block other players."""

    @pytest.mark.asyncio
    async def test_two_players_independent(self, echo, finalized_calls):
        from sidequest.discord import transcript_echo

        original = transcript_echo.CORRECTION_WINDOW_SECONDS
        transcript_echo.CORRECTION_WINDOW_SECONDS = 0.1
        try:
            t_a = _make_transcript("I attack", user_id=USER_A_ID)
            t_b = _make_transcript("I heal", user_id=USER_B_ID)
            await echo.echo(t_a)
            await echo.echo(t_b)
            # Correct only player A
            await echo.handle_correction(USER_A_ID, "I attack the goblin")
            await asyncio.sleep(0.25)
            # Both should have finalized
            assert len(finalized_calls) == 2
            texts = {c[1] for c in finalized_calls}
            assert "I attack the goblin" in texts
            assert "I heal" in texts
        finally:
            transcript_echo.CORRECTION_WINDOW_SECONDS = original
