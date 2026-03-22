"""Tests for PerceptionRewriter — per-player narration rewriting.

Story 44-1: Per-client narration delivery via PerceptionRewriter
RED phase — failing tests for asymmetric information foundation.

Covers:
  AC1: PerceptionRewriter class with rewrite() method
  AC2: Perception filters (blinded, charmed, knowledge-gated)
  AC3: Pass-through for unaffected characters
  AC4: Orchestrator integration point
  AC5: Multi-player different perceptions
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from sidequest.agents.perception_rewriter import PerceptionRewriter
from sidequest.game.character import Character
from sidequest.game.state import GameState


# ── Helpers ───────────────────────────────────────────────────────────


def _make_character(name: str = "Boroghir", statuses: list[str] | None = None) -> Character:
    """Create a test character with optional status effects."""
    return Character(
        name=name,
        char_class="warrior",
        statuses=statuses or [],
        player_name=name.lower(),
    )


def _make_state() -> GameState:
    """Create a minimal test game state."""
    return GameState()


SAMPLE_NARRATION = (
    "The torch-lit chamber reveals a hulking orc chieftain seated on a bone throne. "
    "His red eyes gleam as he studies your party. The sound of dripping water echoes "
    "from the passage behind you. A faint magical glow emanates from the amulet "
    "around his neck."
)


# ── AC1: PerceptionRewriter class ─────────────────────────────────────


class TestPerceptionRewriterClass:
    """PerceptionRewriter exists with the correct interface."""

    def test_class_exists(self) -> None:
        rewriter = PerceptionRewriter()
        assert rewriter is not None

    @pytest.mark.asyncio
    async def test_rewrite_signature(self) -> None:
        """rewrite() accepts narration, character, state and returns str."""
        rewriter = PerceptionRewriter()
        char = _make_character()
        state = _make_state()
        # Should return a string (may call Claude or pass through)
        with patch.object(rewriter, "_call_claude", new_callable=AsyncMock) as mock:
            mock.return_value = "Rewritten narration."
            result = await rewriter.rewrite(SAMPLE_NARRATION, char, state)
            assert isinstance(result, str)

    def test_has_perception_modifiers_method(self) -> None:
        """Should have a method to check if a character needs rewriting."""
        rewriter = PerceptionRewriter()
        assert hasattr(rewriter, "has_perception_modifiers")


# ── AC2: Perception filters ──────────────────────────────────────────


class TestPerceptionFilters:
    """Character conditions alter narration content."""

    def test_blinded_detected_as_modifier(self) -> None:
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=["blinded"])
        assert rewriter.has_perception_modifiers(char) is True

    def test_deafened_detected_as_modifier(self) -> None:
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=["deafened"])
        assert rewriter.has_perception_modifiers(char) is True

    def test_charmed_detected_as_modifier(self) -> None:
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=["charmed"])
        assert rewriter.has_perception_modifiers(char) is True

    def test_dominated_detected_as_modifier(self) -> None:
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=["dominated"])
        assert rewriter.has_perception_modifiers(char) is True

    def test_normal_statuses_not_perception_modifiers(self) -> None:
        """Common statuses like poisoned or stunned don't alter perception."""
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=["poisoned", "stunned", "prone"])
        assert rewriter.has_perception_modifiers(char) is False

    @pytest.mark.asyncio
    async def test_blinded_rewrite_calls_claude(self) -> None:
        """Blinded character triggers Claude rewrite with blindness context."""
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=["blinded"])
        state = _make_state()

        with patch.object(rewriter, "_call_claude", new_callable=AsyncMock) as mock:
            mock.return_value = "You hear heavy breathing and the scrape of claws on stone."
            result = await rewriter.rewrite(SAMPLE_NARRATION, char, state)
            mock.assert_called_once()
            # The prompt sent to Claude should mention blindness
            call_args = mock.call_args[0][0] if mock.call_args[0] else mock.call_args[1].get("prompt", "")
            assert "blind" in call_args.lower()
            assert isinstance(result, str)
            assert len(result) > 0

    @pytest.mark.asyncio
    async def test_charmed_rewrite_includes_charmer_context(self) -> None:
        """Charmed character's rewrite prompt should reference the charm effect."""
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=["charmed"])
        state = _make_state()

        with patch.object(rewriter, "_call_claude", new_callable=AsyncMock) as mock:
            mock.return_value = "A friendly orc chieftain welcomes you warmly."
            result = await rewriter.rewrite(SAMPLE_NARRATION, char, state)
            mock.assert_called_once()
            call_args = mock.call_args[0][0] if mock.call_args[0] else mock.call_args[1].get("prompt", "")
            assert "charm" in call_args.lower()

    @pytest.mark.asyncio
    async def test_multiple_conditions_combined(self) -> None:
        """Character with multiple perception modifiers gets combined context."""
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=["blinded", "charmed"])
        state = _make_state()

        with patch.object(rewriter, "_call_claude", new_callable=AsyncMock) as mock:
            mock.return_value = "You sense a warm, friendly presence nearby."
            result = await rewriter.rewrite(SAMPLE_NARRATION, char, state)
            mock.assert_called_once()
            call_args = mock.call_args[0][0] if mock.call_args[0] else mock.call_args[1].get("prompt", "")
            assert "blind" in call_args.lower()
            assert "charm" in call_args.lower()


# ── AC3: Pass-through for unaffected characters ──────────────────────


class TestPassThrough:
    """Characters without perception modifiers get narration unchanged."""

    @pytest.mark.asyncio
    async def test_no_modifiers_returns_unchanged(self) -> None:
        """Normal character gets exact narration back, no Claude call."""
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=[])
        state = _make_state()
        result = await rewriter.rewrite(SAMPLE_NARRATION, char, state)
        assert result == SAMPLE_NARRATION

    @pytest.mark.asyncio
    async def test_no_modifiers_no_claude_call(self) -> None:
        """Pass-through should NOT call Claude — no wasted API calls."""
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=[])
        state = _make_state()

        with patch.object(rewriter, "_call_claude", new_callable=AsyncMock) as mock:
            await rewriter.rewrite(SAMPLE_NARRATION, char, state)
            mock.assert_not_called()

    @pytest.mark.asyncio
    async def test_non_perception_statuses_pass_through(self) -> None:
        """Poisoned/stunned characters still see normally."""
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=["poisoned"])
        state = _make_state()
        result = await rewriter.rewrite(SAMPLE_NARRATION, char, state)
        assert result == SAMPLE_NARRATION

    @pytest.mark.asyncio
    async def test_empty_narration_pass_through(self) -> None:
        """Empty narration returns empty string regardless of status."""
        rewriter = PerceptionRewriter()
        char = _make_character(statuses=["blinded"])
        state = _make_state()
        result = await rewriter.rewrite("", char, state)
        assert result == ""


# ── AC4: Orchestrator integration ─────────────────────────────────────


class TestOrchestratorIntegration:
    """Orchestrator has a method to rewrite narration per-player."""

    def test_orchestrator_has_rewrite_method(self) -> None:
        from sidequest.orchestrator import Orchestrator
        assert hasattr(Orchestrator, "_rewrite_for_player") or hasattr(Orchestrator, "rewrite_for_players")

    @pytest.mark.asyncio
    async def test_rewrite_for_players_returns_dict(self) -> None:
        """Should return {player_id: rewritten_text} dict."""
        rewriter = PerceptionRewriter()
        chars = [
            _make_character("Boroghir", statuses=[]),
            _make_character("Eldara", statuses=["blinded"]),
        ]

        with patch.object(rewriter, "_call_claude", new_callable=AsyncMock) as mock:
            mock.return_value = "You hear sounds but see nothing."
            results = await rewriter.rewrite_for_players(
                SAMPLE_NARRATION, chars, _make_state()
            )
            assert isinstance(results, dict)
            assert "boroghir" in results  # keyed by player_name
            assert "eldara" in results
            # Boroghir (no modifiers) gets original
            assert results["boroghir"] == SAMPLE_NARRATION
            # Eldara (blinded) gets rewritten
            assert results["eldara"] != SAMPLE_NARRATION


# ── AC5: Multiple players with different perceptions ──────────────────


class TestMultiPlayerPerception:
    """Different players see different things."""

    @pytest.mark.asyncio
    async def test_three_players_different_outputs(self) -> None:
        """Three players: normal, blinded, charmed → three different narrations."""
        rewriter = PerceptionRewriter()
        chars = [
            _make_character("Normal", statuses=[]),
            _make_character("Blind", statuses=["blinded"]),
            _make_character("Charmed", statuses=["charmed"]),
        ]
        state = _make_state()

        call_count = 0

        async def mock_claude(prompt: str) -> str:
            nonlocal call_count
            call_count += 1
            if "blind" in prompt.lower():
                return "You hear heavy breathing nearby."
            if "charm" in prompt.lower():
                return "A friendly chieftain greets you warmly."
            return SAMPLE_NARRATION

        with patch.object(rewriter, "_call_claude", side_effect=mock_claude):
            results = await rewriter.rewrite_for_players(SAMPLE_NARRATION, chars, state)

        assert results["normal"] == SAMPLE_NARRATION  # pass-through
        assert "hear" in results["blind"]  # blind gets auditory
        assert "friendly" in results["charmed"]  # charmed gets friendly
        assert call_count == 2  # Only 2 Claude calls (not 3 — normal is pass-through)

    @pytest.mark.asyncio
    async def test_all_normal_no_claude_calls(self) -> None:
        """All normal players → zero Claude calls."""
        rewriter = PerceptionRewriter()
        chars = [
            _make_character("Alice", statuses=[]),
            _make_character("Bob", statuses=[]),
        ]

        with patch.object(rewriter, "_call_claude", new_callable=AsyncMock) as mock:
            results = await rewriter.rewrite_for_players(SAMPLE_NARRATION, chars, _make_state())
            mock.assert_not_called()
            assert results["alice"] == SAMPLE_NARRATION
            assert results["bob"] == SAMPLE_NARRATION
