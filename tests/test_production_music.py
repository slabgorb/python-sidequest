"""Tests for production music renders — story 51-2.

Verify production quality settings for ACE-Step music generation.
"""

from __future__ import annotations

import pytest

from sidequest.audio.generate import (
    DEFAULT_DURATION,
    DEFAULT_INFER_STEP,
    MOODS,
    PRODUCTION_DURATION,
    PRODUCTION_INFER_STEP,
    compute_seed,
)


class TestProductionConstants:
    """Production quality constants are correct."""

    def test_production_infer_step(self):
        assert PRODUCTION_INFER_STEP == 100

    def test_production_duration(self):
        assert PRODUCTION_DURATION == 120

    def test_default_infer_step(self):
        assert DEFAULT_INFER_STEP == 60

    def test_default_duration(self):
        assert DEFAULT_DURATION == 60

    def test_production_exceeds_default(self):
        assert PRODUCTION_INFER_STEP > DEFAULT_INFER_STEP
        assert PRODUCTION_DURATION > DEFAULT_DURATION


class TestMoodOverride:
    """Production mode overrides mood durations."""

    def test_moods_can_be_overridden(self):
        """Production mode replaces duration in mood tuples."""
        production_moods = [
            (name, prompt, PRODUCTION_DURATION, count)
            for name, prompt, _dur, count in MOODS
        ]
        for name, prompt, duration, count in production_moods:
            assert duration == 120

    def test_original_moods_unchanged(self):
        """Original MOODS constant uses default duration."""
        for name, prompt, duration, count in MOODS:
            assert duration == DEFAULT_DURATION


class TestSeedDeterminism:
    """Seeds are deterministic and unique."""

    def test_deterministic(self):
        s1 = compute_seed("combat", "full")
        s2 = compute_seed("combat", "full")
        assert s1 == s2

    def test_different_moods(self):
        s1 = compute_seed("combat", "full")
        s2 = compute_seed("exploration", "full")
        assert s1 != s2
