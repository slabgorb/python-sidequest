"""Tests for the /gm god-mode slash command."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.state import GameState
from sidequest.slash_commands.gm import (
    GM_SYSTEM_PROMPT,
    _gm_background,
    register_gm_command,
)
from sidequest.slash_commands.router import SlashCommandRouter


@pytest.fixture
def state():
    """Minimal GameState for testing."""
    return GameState(
        genre_slug="low_fantasy",
        world_slug="test",
        location="The Tavern",
        time_of_day="evening",
    )


@pytest.fixture
def router_and_orchestrator(state):
    """Router with /gm registered and a mock orchestrator."""
    router = SlashCommandRouter()
    orchestrator = MagicMock()
    orchestrator.genre_pack = None
    orchestrator.save_dir = None
    register_gm_command(router, orchestrator)
    return router, orchestrator


class TestGmRegistration:
    def test_match_gm_command(self, router_and_orchestrator):
        router, _ = router_and_orchestrator
        result = router.match("/gm reset my inventory")
        assert result == ("gm", "reset my inventory")

    def test_match_gm_no_args(self, router_and_orchestrator):
        router, _ = router_and_orchestrator
        result = router.match("/gm")
        assert result == ("gm", "")

    def test_no_match_other_command(self, router_and_orchestrator):
        router, _ = router_and_orchestrator
        result = router.match("/save")
        assert result is None


class TestGmSyncHandler:
    def test_empty_args_returns_usage(self, router_and_orchestrator, state):
        router, _ = router_and_orchestrator
        result = router.dispatch("gm", "", state)
        assert "[GM] Usage:" in result

    def test_whitespace_args_returns_usage(self, router_and_orchestrator, state):
        router, _ = router_and_orchestrator
        result = router.dispatch("gm", "   ", state)
        assert "[GM] Usage:" in result

    def test_valid_args_returns_ack(self, router_and_orchestrator, state):
        router, _ = router_and_orchestrator
        with patch("sidequest.slash_commands.gm.asyncio") as mock_asyncio:
            mock_loop = MagicMock()
            mock_asyncio.get_event_loop.return_value = mock_loop
            result = router.dispatch("gm", "add 500 gold", state)
        assert "[GM] Processing: add 500 gold..." == result

    def test_creates_background_task(self, router_and_orchestrator, state):
        router, _ = router_and_orchestrator
        with patch("sidequest.slash_commands.gm.asyncio") as mock_asyncio:
            mock_loop = MagicMock()
            mock_asyncio.get_event_loop.return_value = mock_loop
            router.dispatch("gm", "give me a sword", state)
            mock_loop.create_task.assert_called_once()


class TestGmBackground:
    @pytest.mark.asyncio
    async def test_applies_valid_patch(self, state):
        """claude -p returns valid patch JSON → apply_patch is called."""
        patch_json = json.dumps({"inventory_add": ["Iron Sword"]})
        envelope = json.dumps({"result": patch_json})

        mock_proc = AsyncMock()
        mock_proc.communicate.return_value = (envelope.encode(), b"")
        mock_proc.returncode = 0

        emitted = []
        state.on_message = lambda msg: emitted.append(msg)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            await _gm_background(state, "give me an iron sword")

        assert any(
            isinstance(m, dict) and m.get("success") is True
            for m in emitted
        )

    @pytest.mark.asyncio
    async def test_handles_subprocess_failure(self, state):
        """claude -p exits non-zero → emit failure."""
        mock_proc = AsyncMock()
        mock_proc.communicate.return_value = (b"", b"error")
        mock_proc.returncode = 1

        emitted = []
        state.on_message = lambda msg: emitted.append(msg)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            await _gm_background(state, "do something")

        assert any(
            isinstance(m, dict) and m.get("success") is False
            for m in emitted
        )

    @pytest.mark.asyncio
    async def test_handles_invalid_json(self, state):
        """claude -p returns non-JSON → emit failure."""
        envelope = json.dumps({"result": "not json at all"})

        mock_proc = AsyncMock()
        mock_proc.communicate.return_value = (envelope.encode(), b"")
        mock_proc.returncode = 0

        emitted = []
        state.on_message = lambda msg: emitted.append(msg)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            await _gm_background(state, "do something")

        # validate_patch uses _extract_json_from_text which raises on non-JSON
        assert any(
            isinstance(m, dict) and m.get("success") is False
            for m in emitted
        )

    @pytest.mark.asyncio
    async def test_handles_empty_patch(self, state):
        """claude -p returns empty object → emit no-changes message."""
        envelope = json.dumps({"result": "{}"})

        mock_proc = AsyncMock()
        mock_proc.communicate.return_value = (envelope.encode(), b"")
        mock_proc.returncode = 0

        emitted = []
        state.on_message = lambda msg: emitted.append(msg)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            await _gm_background(state, "do nothing")

        assert any(
            isinstance(m, dict) and "empty patch" in m.get("message", "").lower()
            for m in emitted
        )

    @pytest.mark.asyncio
    async def test_timeout_emits_failure(self, state):
        """Subprocess timeout → emit failure."""
        mock_proc = AsyncMock()
        mock_proc.communicate.side_effect = asyncio.TimeoutError()

        emitted = []
        state.on_message = lambda msg: emitted.append(msg)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            await _gm_background(state, "something slow")

        assert any(
            isinstance(m, dict) and "timed out" in m.get("message", "").lower()
            for m in emitted
        )

    @pytest.mark.asyncio
    async def test_summary_includes_changes(self, state):
        """Applied patch summary describes what changed."""
        patch_json = json.dumps({
            "location": "Dark Forest",
            "inventory_add": ["Magic Staff"],
        })
        envelope = json.dumps({"result": patch_json})

        mock_proc = AsyncMock()
        mock_proc.communicate.return_value = (envelope.encode(), b"")
        mock_proc.returncode = 0

        emitted = []
        state.on_message = lambda msg: emitted.append(msg)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            await _gm_background(state, "teleport and give staff")

        success_msgs = [
            m for m in emitted
            if isinstance(m, dict) and m.get("success") is True
        ]
        assert len(success_msgs) == 1
        msg = success_msgs[0]["message"]
        assert "Dark Forest" in msg
        assert "Magic Staff" in msg


class TestGmSystemPrompt:
    def test_prompt_mentions_key_fields(self):
        assert "inventory_add" in GM_SYSTEM_PROMPT
        assert "hp_changes" in GM_SYSTEM_PROMPT
        assert "location" in GM_SYSTEM_PROMPT
        assert "character_updates" in GM_SYSTEM_PROMPT
        assert "JSON" in GM_SYSTEM_PROMPT
