"""Tests for voice digest mode — condensed TTS if full narration too long.

Story 13-7: Voice digest mode (3pts, tdd)
RED phase — all tests should FAIL until implementation exists.

Acceptance criteria:
  - LLM summarization call condenses narration before synthesis
  - Triggered by narration length threshold (configurable in genre pack)
  - Full TTS is default; digest mode activates when threshold exceeded
  - Full narration always delivered as text in player's DM regardless
  - Drama-scoring hook for future playtesting tuning
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# DigestProcessor tests
# ---------------------------------------------------------------------------


class TestDigestProcessor:
    """DigestProcessor should summarize long narration for TTS."""

    def test_import_digest_module(self):
        """sidequest.voice.digest should be importable."""
        from sidequest.voice import digest
        assert hasattr(digest, "DigestProcessor")

    def test_short_text_passes_through(self):
        """Text below threshold should pass through unchanged."""
        from sidequest.voice.digest import DigestProcessor

        processor = DigestProcessor(threshold_chars=500)
        result = processor.should_digest("A short narration.")

        assert result is False

    def test_long_text_triggers_digest(self):
        """Text above threshold should be flagged for digest."""
        from sidequest.voice.digest import DigestProcessor

        processor = DigestProcessor(threshold_chars=100)
        long_text = "The ancient forest stretched endlessly. " * 20

        assert processor.should_digest(long_text) is True

    def test_threshold_configurable(self):
        """Threshold should be configurable."""
        from sidequest.voice.digest import DigestProcessor

        processor = DigestProcessor(threshold_chars=50)
        assert processor.threshold_chars == 50

    def test_default_threshold(self):
        """Default threshold should be 800 characters."""
        from sidequest.voice.digest import DigestProcessor

        processor = DigestProcessor()
        assert processor.threshold_chars == 800

    @pytest.mark.asyncio
    async def test_digest_returns_shorter_text(self):
        """digest() should return text shorter than the original."""
        from sidequest.voice.digest import DigestProcessor

        processor = DigestProcessor(threshold_chars=100)
        long_text = "The ancient forest stretched endlessly before them. " * 20

        with patch.object(
            processor,
            "_summarize",
            return_value="The party entered a vast ancient forest.",
        ):
            result = await processor.digest(long_text)

        assert len(result) < len(long_text)

    @pytest.mark.asyncio
    async def test_digest_preserves_key_info(self):
        """Digest should preserve key narrative information."""
        from sidequest.voice.digest import DigestProcessor

        processor = DigestProcessor(threshold_chars=100)
        long_text = (
            "The dragon Smaug emerged from the mountain, breathing fire "
            "across the village. The townsfolk fled in terror as buildings "
            "crumbled. Only the brave knight Aldric stood firm, raising "
            "his shield against the inferno. " * 5
        )

        summary = "Dragon attacks village. Knight Aldric stands firm."
        with patch.object(processor, "_summarize", return_value=summary):
            result = await processor.digest(long_text)

        assert "Aldric" in result or "dragon" in result.lower()

    @pytest.mark.asyncio
    async def test_digest_fallback_on_error(self):
        """If summarization fails, digest should truncate gracefully."""
        from sidequest.voice.digest import DigestProcessor

        processor = DigestProcessor(threshold_chars=100)
        long_text = "Word " * 200

        with patch.object(
            processor, "_summarize", side_effect=RuntimeError("API error")
        ):
            result = await processor.digest(long_text)

        # Should return something, not crash
        assert isinstance(result, str)
        assert len(result) > 0
        assert len(result) <= len(long_text)


# ---------------------------------------------------------------------------
# Drama scoring hook
# ---------------------------------------------------------------------------


class TestDramaScoring:
    """Drama-scoring hook for tuning digest threshold."""

    def test_drama_score_method_exists(self):
        """DigestProcessor should have a drama_score method."""
        from sidequest.voice.digest import DigestProcessor

        processor = DigestProcessor()
        assert hasattr(processor, "drama_score")

    def test_drama_score_returns_float(self):
        """drama_score should return a float between 0 and 1."""
        from sidequest.voice.digest import DigestProcessor

        processor = DigestProcessor()
        score = processor.drama_score("The dragon breathes fire!")

        assert isinstance(score, float)
        assert 0.0 <= score <= 1.0

    def test_high_drama_text_scores_higher(self):
        """Combat text should score higher than idle description."""
        from sidequest.voice.digest import DigestProcessor

        processor = DigestProcessor()

        combat = "The dragon unleashes a devastating fireball! Aldric barely dodges, rolling behind cover as flames engulf the battlefield!"
        idle = "You sit in the tavern. The fire crackles gently."

        assert processor.drama_score(combat) > processor.drama_score(idle)

    def test_drama_score_adjusts_threshold(self):
        """High drama should raise the effective threshold (keep more text)."""
        from sidequest.voice.digest import DigestProcessor

        processor = DigestProcessor(threshold_chars=200, drama_multiplier=2.0)

        # High drama text should use higher threshold
        dramatic = "EXPLOSION! The walls crumble as the beast roars!"
        effective = processor.effective_threshold(dramatic)

        assert effective > 200  # drama_multiplier should raise it


# ---------------------------------------------------------------------------
# Orchestrator digest integration
# ---------------------------------------------------------------------------


class TestOrchestratorDigestIntegration:
    """Orchestrator should use digest mode for long narrations."""

    @pytest.mark.asyncio
    async def test_orchestrator_uses_digest_for_long_narration(self):
        """When narration exceeds threshold, orchestrator should digest before TTS."""
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"

        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True

        orch = Orchestrator(mock_state, voice_adapter=mock_adapter)

        # Should have a digest_processor
        assert hasattr(orch, "digest_processor")

    @pytest.mark.asyncio
    async def test_short_narration_not_digested(self):
        """Short narration should go through TTS without digesting."""
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"

        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True

        orch = Orchestrator(mock_state, voice_adapter=mock_adapter)

        # Mock the digest processor
        if orch.digest_processor is not None:
            with patch.object(
                orch.digest_processor, "should_digest", return_value=False
            ) as mock_should:
                with patch.object(orch, "voice_router") as mock_router:
                    mock_router.route.return_value = []
                    await orch._process_voice_narration("Short text.")

                mock_should.assert_called_once()

    @pytest.mark.asyncio
    async def test_long_narration_gets_digested(self):
        """Long narration should be digested before TTS."""
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"

        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True

        orch = Orchestrator(mock_state, voice_adapter=mock_adapter)

        if orch.digest_processor is not None:
            with patch.object(
                orch.digest_processor, "should_digest", return_value=True
            ), patch.object(
                orch.digest_processor, "digest", return_value="Short summary."
            ) as mock_digest, patch.object(orch, "voice_router") as mock_router:
                mock_router.route.return_value = []
                long_text = "Very long narration. " * 100
                await orch._process_voice_narration(long_text)

                mock_digest.assert_awaited_once()
