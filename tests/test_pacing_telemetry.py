"""Tests for PacingTelemetry — time_to_next_input instrumentation (Story 29-5).

Verifies the PacingTelemetry dataclass tracks elapsed time between
narrative response delivery and next player input, and that the
Orchestrator wires it correctly.

PRD: docs/prd-combat-pacing.md
"""

from __future__ import annotations

import time
from unittest.mock import patch

import pytest

from sidequest.game.tension import PacingTelemetry


# ---------------------------------------------------------------------------
# PacingTelemetry unit tests
# ---------------------------------------------------------------------------


class TestPacingTelemetry:
    """Unit tests for the PacingTelemetry dataclass."""

    def test_initial_state_empty(self):
        t = PacingTelemetry()
        assert t.samples == []
        assert t.last is None
        assert t.mean is None

    def test_input_before_response_returns_none(self):
        t = PacingTelemetry()
        assert t.mark_input_received() is None
        assert t.samples == []

    def test_response_then_input_records_sample(self):
        t = PacingTelemetry()
        with patch("sidequest.game.tension.time.monotonic", side_effect=[100.0, 103.5]):
            t.mark_response_sent()
            elapsed = t.mark_input_received()
        assert elapsed == pytest.approx(3.5)
        assert len(t.samples) == 1
        assert t.last == pytest.approx(3.5)

    def test_multiple_samples(self):
        t = PacingTelemetry()
        times = [10.0, 12.0, 12.0, 17.0, 17.0, 18.5]
        with patch("sidequest.game.tension.time.monotonic", side_effect=times):
            t.mark_response_sent()
            t.mark_input_received()  # 2.0s
            t.mark_response_sent()
            t.mark_input_received()  # 5.0s
            t.mark_response_sent()
            t.mark_input_received()  # 1.5s

        assert len(t.samples) == 3
        assert t.last == pytest.approx(1.5)
        assert t.mean == pytest.approx((2.0 + 5.0 + 1.5) / 3)

    def test_double_response_overwrites_timestamp(self):
        """If mark_response_sent is called twice, only the latest counts."""
        t = PacingTelemetry()
        with patch("sidequest.game.tension.time.monotonic", side_effect=[10.0, 12.0, 15.0]):
            t.mark_response_sent()  # 10.0
            t.mark_response_sent()  # 12.0 — overwrites
            elapsed = t.mark_input_received()  # 15.0 - 12.0 = 3.0
        assert elapsed == pytest.approx(3.0)

    def test_input_clears_response_timestamp(self):
        """After mark_input_received, another input without response returns None."""
        t = PacingTelemetry()
        with patch("sidequest.game.tension.time.monotonic", side_effect=[10.0, 12.0]):
            t.mark_response_sent()
            t.mark_input_received()
        assert t.mark_input_received() is None

    def test_summary(self):
        t = PacingTelemetry()
        with patch("sidequest.game.tension.time.monotonic", side_effect=[0.0, 2.0, 2.0, 6.0]):
            t.mark_response_sent()
            t.mark_input_received()
            t.mark_response_sent()
            t.mark_input_received()

        summary = t.summary()
        assert summary["sample_count"] == 2
        assert summary["last"] == pytest.approx(4.0)
        assert summary["mean"] == pytest.approx(3.0)
        assert len(summary["samples"]) == 2

    def test_summary_empty(self):
        t = PacingTelemetry()
        summary = t.summary()
        assert summary["sample_count"] == 0
        assert summary["last"] is None
        assert summary["mean"] is None
        assert summary["samples"] == []
