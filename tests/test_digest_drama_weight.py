"""Tests for DigestProcessor drama_weight integration (Story 29-6).

Verifies that DigestProcessor accepts an external drama_weight signal
from the combat pacing system and adjusts digest strategy accordingly:

  - drama_weight < 0.30: aggressive digest (low threshold)
  - drama_weight 0.30-0.70: standard digest (default threshold)
  - drama_weight > 0.70: no digest (full text spoken)

PRD: docs/prd-combat-pacing.md FR-7, FR-8
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.voice.digest import DigestProcessor


# ---------------------------------------------------------------------------
# DigestProcessor drama_weight parameter
# ---------------------------------------------------------------------------


class TestDramaWeightParameter:
    """DigestProcessor methods accept an optional drama_weight override."""

    def test_effective_threshold_accepts_drama_weight(self):
        """effective_threshold should accept drama_weight kwarg."""
        dp = DigestProcessor(threshold_chars=800)
        # Should not raise
        result = dp.effective_threshold("some text", drama_weight=0.5)
        assert isinstance(result, float)

    def test_should_digest_accepts_drama_weight(self):
        """should_digest should accept drama_weight kwarg."""
        dp = DigestProcessor(threshold_chars=800)
        result = dp.should_digest("short", drama_weight=0.5)
        assert isinstance(result, bool)

    def test_drama_weight_none_falls_back_to_keyword_score(self):
        """When drama_weight is None, keyword-based scoring is used."""
        dp = DigestProcessor(threshold_chars=200)
        # Keyword scoring should still work
        threshold_none = dp.effective_threshold("normal text", drama_weight=None)
        threshold_default = dp.effective_threshold("normal text")
        assert threshold_none == pytest.approx(threshold_default)


# ---------------------------------------------------------------------------
# High drama: no digest
# ---------------------------------------------------------------------------


class TestHighDramaNoDigest:
    """At drama_weight > 0.70, full text is spoken — no digest."""

    def test_high_drama_never_digests(self):
        """Even very long text should NOT be digested at high drama."""
        dp = DigestProcessor(threshold_chars=100)
        long_text = "The ancient dragon rises. " * 50  # ~1300 chars
        assert dp.should_digest(long_text, drama_weight=0.80) is False

    def test_drama_071_no_digest(self):
        """Boundary: 0.71 should not digest."""
        dp = DigestProcessor(threshold_chars=100)
        long_text = "x" * 500
        assert dp.should_digest(long_text, drama_weight=0.71) is False

    def test_effective_threshold_high_drama_is_infinite(self):
        """At high drama, effective threshold should exceed any text length."""
        dp = DigestProcessor(threshold_chars=800)
        threshold = dp.effective_threshold("any text", drama_weight=0.85)
        assert threshold == float("inf")


# ---------------------------------------------------------------------------
# Low drama: aggressive digest
# ---------------------------------------------------------------------------


class TestLowDramaAggressiveDigest:
    """At drama_weight < 0.30, digest aggressively with low threshold."""

    def test_low_drama_uses_reduced_threshold(self):
        """Low drama should reduce the effective threshold."""
        dp = DigestProcessor(threshold_chars=800)
        threshold = dp.effective_threshold("some text", drama_weight=0.10)
        assert threshold < 800

    def test_low_drama_text_gets_digested(self):
        """Moderate-length text that normally passes should be digested at low drama."""
        dp = DigestProcessor(threshold_chars=800)
        # 400 chars — normally under 800 threshold
        text = "The guard watches the gate. " * 15  # ~420 chars
        assert dp.should_digest(text, drama_weight=0.10) is True

    def test_very_low_drama_even_more_aggressive(self):
        """drama_weight near 0 should produce lowest threshold."""
        dp = DigestProcessor(threshold_chars=800)
        threshold_0 = dp.effective_threshold("text", drama_weight=0.0)
        threshold_02 = dp.effective_threshold("text", drama_weight=0.20)
        assert threshold_0 <= threshold_02


# ---------------------------------------------------------------------------
# Mid drama: standard behavior
# ---------------------------------------------------------------------------


class TestMidDramaStandard:
    """At drama_weight 0.30-0.70, use standard threshold."""

    def test_mid_drama_uses_base_threshold(self):
        """Mid drama should use approximately the base threshold."""
        dp = DigestProcessor(threshold_chars=800)
        threshold = dp.effective_threshold("some text", drama_weight=0.50)
        # Should be close to base (within multiplier range of keyword scoring)
        assert 700 <= threshold <= 1200

    def test_mid_drama_short_text_not_digested(self):
        """Short text should not be digested at mid drama."""
        dp = DigestProcessor(threshold_chars=800)
        assert dp.should_digest("A short reply.", drama_weight=0.50) is False

    def test_mid_drama_long_text_digested(self):
        """Long text should still be digested at mid drama."""
        dp = DigestProcessor(threshold_chars=800)
        long_text = "Word " * 300  # 1500 chars
        assert dp.should_digest(long_text, drama_weight=0.50) is True


# ---------------------------------------------------------------------------
# Orchestrator wiring
# ---------------------------------------------------------------------------


class TestOrchestratorDramaWeightWiring:
    """Orchestrator passes drama_weight to DigestProcessor."""

    def test_voice_pipeline_passes_drama_weight(self):
        """_process_voice_narration should pass combat drama_weight to digest."""
        import asyncio
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"
        mock_state.combat.drama_weight = 0.85
        mock_state.combat.in_combat = True

        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True

        orch = Orchestrator(mock_state, voice_adapter=mock_adapter)

        if orch.digest_processor is not None:
            with patch.object(
                orch.digest_processor,
                "should_digest",
                return_value=False,
            ) as mock_should:
                with patch.object(orch, "voice_router") as mock_router:
                    mock_router.route.return_value = []
                    asyncio.run(orch._process_voice_narration("Test narration."))

                # Verify drama_weight was passed
                mock_should.assert_called_once()
                call_kwargs = mock_should.call_args
                assert call_kwargs.kwargs.get("drama_weight") == 0.85

    def test_voice_pipeline_no_combat_passes_none(self):
        """When not in combat, drama_weight should be None."""
        import asyncio
        from sidequest.orchestrator import Orchestrator

        mock_state = MagicMock()
        mock_state.characters = []
        mock_state.agent_sessions = {}
        mock_state.to_json.return_value = "{}"
        mock_state.combat.drama_weight = None
        mock_state.combat.in_combat = False

        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True

        orch = Orchestrator(mock_state, voice_adapter=mock_adapter)

        if orch.digest_processor is not None:
            with patch.object(
                orch.digest_processor,
                "should_digest",
                return_value=False,
            ) as mock_should:
                with patch.object(orch, "voice_router") as mock_router:
                    mock_router.route.return_value = []
                    asyncio.run(orch._process_voice_narration("A calm scene."))

                mock_should.assert_called_once()
                call_kwargs = mock_should.call_args
                assert call_kwargs.kwargs.get("drama_weight") is None
