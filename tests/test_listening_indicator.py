"""Tests for ListeningIndicator — visual feedback when player speaks.

Story 33-9: Listening indicator

Acceptance criteria covered:
  - AC1: Indicator appears after 0.5s of continuous audio
  - AC2: Indicator shows character name
  - AC3: Indicator removed when transcript echo appears (dismiss)
  - AC4: Brief sounds (< 0.5s) do not trigger indicator
  - AC5: Multiple simultaneous speakers show separate indicators
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.discord.listening_indicator import (
    DEBOUNCE_SECONDS,
    ListeningIndicator,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

USER_A = 111
USER_B = 222


@pytest.fixture
def mock_channel():
    channel = MagicMock()
    msg = MagicMock()
    msg.delete = AsyncMock()
    channel.send = AsyncMock(return_value=msg)
    return channel


@pytest.fixture
def resolve_char():
    mapping = {USER_A: "Thorin", USER_B: "Elara"}
    return lambda uid: mapping.get(uid)


@pytest.fixture
def indicator(mock_channel, resolve_char):
    return ListeningIndicator(channel=mock_channel, resolve_character=resolve_char)


# Use a shorter debounce for test speed
@pytest.fixture(autouse=True)
def fast_debounce():
    import sidequest.discord.listening_indicator as mod
    original = mod.DEBOUNCE_SECONDS
    mod.DEBOUNCE_SECONDS = 0.1
    yield
    mod.DEBOUNCE_SECONDS = original


# ---------------------------------------------------------------------------
# AC1: Indicator appears after debounce
# ---------------------------------------------------------------------------


class TestDebounceAppearance:
    """AC1: Indicator appears after continuous audio exceeds debounce."""

    @pytest.mark.asyncio
    async def test_indicator_appears_after_debounce(self, indicator, mock_channel):
        await indicator.on_audio_start(USER_A)
        await asyncio.sleep(0.2)
        mock_channel.send.assert_awaited_once()
        assert indicator.is_showing(USER_A)

    @pytest.mark.asyncio
    async def test_indicator_not_shown_before_debounce(self, indicator, mock_channel):
        await indicator.on_audio_start(USER_A)
        await asyncio.sleep(0.02)
        mock_channel.send.assert_not_awaited()


# ---------------------------------------------------------------------------
# AC2: Shows character name
# ---------------------------------------------------------------------------


class TestCharacterName:
    """AC2: Indicator shows the character name."""

    @pytest.mark.asyncio
    async def test_embed_contains_character_name(self, indicator, mock_channel):
        await indicator.on_audio_start(USER_A)
        await asyncio.sleep(0.2)
        call_kwargs = mock_channel.send.call_args[1]
        embed = call_kwargs["embed"]
        assert "Thorin" in embed.description


# ---------------------------------------------------------------------------
# AC3: Dismissed when transcript appears
# ---------------------------------------------------------------------------


class TestDismissal:
    """AC3: Indicator removed when transcript echo replaces it."""

    @pytest.mark.asyncio
    async def test_dismiss_removes_indicator(self, indicator, mock_channel):
        await indicator.on_audio_start(USER_A)
        await asyncio.sleep(0.2)
        assert indicator.is_showing(USER_A)

        await indicator.dismiss(USER_A)
        assert not indicator.is_showing(USER_A)

    @pytest.mark.asyncio
    async def test_dismiss_deletes_message(self, indicator, mock_channel):
        await indicator.on_audio_start(USER_A)
        await asyncio.sleep(0.2)
        msg = mock_channel.send.return_value

        await indicator.dismiss(USER_A)
        msg.delete.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_dismiss_before_debounce_is_safe(self, indicator):
        await indicator.on_audio_start(USER_A)
        await indicator.dismiss(USER_A)
        # Should not raise


# ---------------------------------------------------------------------------
# AC4: Brief sounds don't trigger
# ---------------------------------------------------------------------------


class TestBriefSounds:
    """AC4: Sounds shorter than debounce don't show indicator."""

    @pytest.mark.asyncio
    async def test_brief_audio_no_indicator(self, indicator, mock_channel):
        await indicator.on_audio_start(USER_A)
        await asyncio.sleep(0.02)
        await indicator.on_audio_stop(USER_A)
        await asyncio.sleep(0.2)
        mock_channel.send.assert_not_awaited()
        assert not indicator.is_showing(USER_A)


# ---------------------------------------------------------------------------
# AC5: Multiple simultaneous speakers
# ---------------------------------------------------------------------------


class TestMultipleSpeakers:
    """AC5: Separate indicators for simultaneous speakers."""

    @pytest.mark.asyncio
    async def test_two_speakers_two_indicators(self, indicator, mock_channel):
        await indicator.on_audio_start(USER_A)
        await indicator.on_audio_start(USER_B)
        await asyncio.sleep(0.2)
        assert mock_channel.send.await_count == 2
        assert indicator.active_count() == 2
        assert indicator.is_showing(USER_A)
        assert indicator.is_showing(USER_B)

    @pytest.mark.asyncio
    async def test_dismiss_one_keeps_other(self, indicator, mock_channel):
        await indicator.on_audio_start(USER_A)
        await indicator.on_audio_start(USER_B)
        await asyncio.sleep(0.2)

        await indicator.dismiss(USER_A)
        assert not indicator.is_showing(USER_A)
        assert indicator.is_showing(USER_B)
        assert indicator.active_count() == 1
