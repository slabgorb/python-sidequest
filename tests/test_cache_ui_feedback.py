"""Tests for speculative pre-gen cache UI feedback.

Story 30-9: Speculative pre-gen cache UI feedback
"""

from __future__ import annotations

import pytest

from sidequest.ui.audio_status import AudioStatus, CacheSnapshot


class TestCacheSnapshot:
    """CacheSnapshot provides speculative cache metrics for UI display."""

    def test_cache_snapshot_exists(self):
        """CacheSnapshot can be imported and instantiated."""
        snap = CacheSnapshot()
        assert snap is not None

    def test_default_values(self):
        """Default values are all zero."""
        snap = CacheSnapshot()
        assert snap.cache_hits == 0
        assert snap.cache_misses == 0
        assert snap.tasks_spawned == 0
        assert snap.tasks_completed == 0

    def test_hit_rate_zero_when_no_requests(self):
        """Hit rate is 0.0 when no cache lookups have occurred."""
        snap = CacheSnapshot()
        assert snap.hit_rate == 0.0

    def test_hit_rate_100_percent(self):
        """Hit rate is 100% when all lookups are hits."""
        snap = CacheSnapshot(cache_hits=5, cache_misses=0)
        assert snap.hit_rate == 100.0

    def test_hit_rate_50_percent(self):
        """Hit rate is 50% with equal hits and misses."""
        snap = CacheSnapshot(cache_hits=3, cache_misses=3)
        assert snap.hit_rate == 50.0

    def test_hit_rate_with_misses_only(self):
        """Hit rate is 0% when all lookups are misses."""
        snap = CacheSnapshot(cache_hits=0, cache_misses=10)
        assert snap.hit_rate == 0.0

    def test_voice_duration_stored(self):
        """Voice duration is stored in snapshot."""
        snap = CacheSnapshot(voice_duration_ms=12_000)
        assert snap.voice_duration_ms == 12_000

    def test_tasks_completed_before_voice_end(self):
        """tasks_completed_before_voice_end is tracked."""
        snap = CacheSnapshot(tasks_completed_before_voice_end=3)
        assert snap.tasks_completed_before_voice_end == 3


class TestAudioStatusCacheIntegration:
    """AudioStatus widget can display cache metrics."""

    def test_update_cache_state_method_exists(self):
        """AudioStatus has update_cache_state method."""
        widget = AudioStatus(id="test")
        assert hasattr(widget, "update_cache_state")
        assert callable(widget.update_cache_state)

    def test_cache_snapshot_stored(self):
        """update_cache_state stores the snapshot."""
        widget = AudioStatus(id="test")
        snap = CacheSnapshot(cache_hits=5, cache_misses=2)
        widget.update_cache_state(snap)
        assert widget._cache_snapshot is not None
        assert widget._cache_snapshot.cache_hits == 5

    def test_cache_snapshot_none_clears(self):
        """Passing None clears the cache snapshot."""
        widget = AudioStatus(id="test")
        widget.update_cache_state(CacheSnapshot(cache_hits=1))
        widget.update_cache_state(None)
        assert widget._cache_snapshot is None
