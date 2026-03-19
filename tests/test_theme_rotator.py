"""Tests for ThemeRotator — cooldown shuffle with intensity weighting.

Story 20-1: ThemeRotator with cooldown shuffle and intensity weighting
RED phase — these tests define the ThemeRotator selection algorithm.

ThemeRotator replaces random.choice() in LibraryBackend._resolve_music() with:
  - Cooldown window: no track repeats within N previous picks
  - Intensity weighting: low intensity favors ambient/sparse, high favors full/overture
  - Mood change resets cooldown history
  - Resolution trigger: prefer resolution type on combat→other mood transition
  - Backward compatible with flat MoodTrack objects (no variation type)

Acceptance criteria covered:
  AC1: No track repeats within cooldown window (default 3)
  AC2: Intensity weighting (low→ambient/sparse, high→full/overture/tension_build)
  AC3: Cooldown resets on mood change
  AC4: Resolution type preferred on combat-to-other transition
  AC5: Backward compatible with flat mood_tracks (MoodTrack objects)
  AC6: Track selection < 1ms (NFR1)
"""

from __future__ import annotations

from collections import Counter
from unittest.mock import MagicMock

from sidequest.audio.models import MoodCategory
from sidequest.audio.rotator import ThemeRotator
from sidequest.genre.models import MoodTrack


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_tracks(n: int, prefix: str = "track") -> list[MoodTrack]:
    """Create N flat MoodTrack objects."""
    return [
        MoodTrack(path=f"audio/music/{prefix}_{i}.ogg", title=f"{prefix} {i}", bpm=90 + i)
        for i in range(n)
    ]


def _make_variation(path: str, variation_type: str) -> MagicMock:
    """Create a mock Variation object with path and variation_type attributes."""
    v = MagicMock()
    v.path = path
    v.variation_type = variation_type
    v.title = path
    v.bpm = 120
    return v


def _make_variations_pool() -> list[MagicMock]:
    """Create a realistic pool with multiple variation types for intensity testing."""
    return [
        _make_variation("ambient_1.ogg", "ambient"),
        _make_variation("ambient_2.ogg", "ambient"),
        _make_variation("sparse_1.ogg", "sparse"),
        _make_variation("full_1.ogg", "full"),
        _make_variation("full_2.ogg", "full"),
        _make_variation("overture_1.ogg", "overture"),
        _make_variation("tension_build_1.ogg", "tension_build"),
        _make_variation("resolution_1.ogg", "resolution"),
    ]


# ---------------------------------------------------------------------------
# AC1: Cooldown — no track repeats within configurable cooldown window
# ---------------------------------------------------------------------------


class TestCooldown:
    """Tracks should not repeat within the cooldown window."""

    def test_default_cooldown_is_three(self):
        rotator = ThemeRotator()
        assert rotator.cooldown_tracks == 3

    def test_custom_cooldown(self):
        rotator = ThemeRotator(cooldown_tracks=5)
        assert rotator.cooldown_tracks == 5

    def test_no_immediate_repeat_with_four_tracks(self):
        """With 4 tracks and cooldown=3, no track should repeat within 3 picks."""
        rotator = ThemeRotator(cooldown_tracks=3)
        tracks = _make_tracks(4)
        mood = MoodCategory.EXPLORATION

        picks: list[str] = []
        for _ in range(20):
            result = rotator.pick(tracks, intensity=0.5, mood=mood)
            assert result is not None
            picks.append(result)

        # Check no track appears within a window of 3
        for i in range(len(picks)):
            window = picks[max(0, i - 3) : i]
            assert picks[i] not in window, (
                f"Track {picks[i]} repeated within cooldown window at position {i}"
            )

    def test_cooldown_window_of_one_prevents_immediate_repeat(self):
        """Cooldown=1 means the same track can't play twice in a row."""
        rotator = ThemeRotator(cooldown_tracks=1)
        tracks = _make_tracks(3)
        mood = MoodCategory.EXPLORATION

        picks = [rotator.pick(tracks, intensity=0.5, mood=mood) for _ in range(30)]
        for i in range(1, len(picks)):
            assert picks[i] != picks[i - 1], (
                f"Same track {picks[i]} played consecutively at positions {i - 1} and {i}"
            )

    def test_cooldown_zero_allows_repeats(self):
        """Cooldown=0 means no restriction — repeats are allowed."""
        rotator = ThemeRotator(cooldown_tracks=0)
        # With only 1 track, it must always return the same track
        tracks = _make_tracks(1)
        results = {rotator.pick(tracks, intensity=0.5, mood=MoodCategory.EXPLORATION) for _ in range(5)}
        assert len(results) == 1


# ---------------------------------------------------------------------------
# AC2: Intensity weighting
# ---------------------------------------------------------------------------


class TestIntensityWeighting:
    """Low intensity should favor ambient/sparse, high intensity should favor full/overture."""

    def test_low_intensity_favors_ambient_and_sparse(self):
        """At intensity=0.1, ambient/sparse types should be selected most often."""
        rotator = ThemeRotator(cooldown_tracks=0)
        pool = _make_variations_pool()

        type_counts: Counter[str] = Counter()
        for _ in range(200):
            result = rotator.pick(pool, intensity=0.1, mood=MoodCategory.EXPLORATION)
            assert result is not None
            # Find the variation type for the picked path
            for v in pool:
                if v.path == result:
                    type_counts[v.variation_type] += 1
                    break

        quiet_picks = type_counts.get("ambient", 0) + type_counts.get("sparse", 0)
        loud_picks = type_counts.get("full", 0) + type_counts.get("overture", 0) + type_counts.get("tension_build", 0)
        assert quiet_picks > loud_picks, (
            f"Low intensity should favor ambient/sparse ({quiet_picks}) over full/overture ({loud_picks})"
        )

    def test_high_intensity_favors_full_and_overture(self):
        """At intensity=0.9, full/overture/tension_build types should be selected most often."""
        rotator = ThemeRotator(cooldown_tracks=0)
        pool = _make_variations_pool()

        type_counts: Counter[str] = Counter()
        for _ in range(200):
            result = rotator.pick(pool, intensity=0.9, mood=MoodCategory.EXPLORATION)
            assert result is not None
            for v in pool:
                if v.path == result:
                    type_counts[v.variation_type] += 1
                    break

        quiet_picks = type_counts.get("ambient", 0) + type_counts.get("sparse", 0)
        loud_picks = type_counts.get("full", 0) + type_counts.get("overture", 0) + type_counts.get("tension_build", 0)
        assert loud_picks > quiet_picks, (
            f"High intensity should favor full/overture ({loud_picks}) over ambient/sparse ({quiet_picks})"
        )

    def test_mid_intensity_uses_all_types(self):
        """At intensity=0.5, all variation types should get some representation."""
        rotator = ThemeRotator(cooldown_tracks=0)
        pool = _make_variations_pool()

        type_counts: Counter[str] = Counter()
        for _ in range(500):
            result = rotator.pick(pool, intensity=0.5, mood=MoodCategory.EXPLORATION)
            assert result is not None
            for v in pool:
                if v.path == result:
                    type_counts[v.variation_type] += 1
                    break

        # At mid intensity, at least 3 different types should appear
        assert len(type_counts) >= 3, (
            f"Mid intensity should use diverse types, only got: {dict(type_counts)}"
        )


# ---------------------------------------------------------------------------
# AC3: Mood change resets cooldown history
# ---------------------------------------------------------------------------


class TestMoodChangeResetsCooldown:
    """Switching moods should clear the cooldown history."""

    def test_mood_change_resets_history(self):
        """After mood change, previously-cooldown tracks should be available again."""
        rotator = ThemeRotator(cooldown_tracks=3)
        tracks = _make_tracks(4, prefix="explore")

        # Pick 3 tracks in EXPLORATION mood — these go on cooldown
        picked_in_exploration = set()
        for _ in range(3):
            result = rotator.pick(tracks, intensity=0.5, mood=MoodCategory.EXPLORATION)
            picked_in_exploration.add(result)

        # Switch to COMBAT mood (different tracks, doesn't matter)
        combat_tracks = _make_tracks(2, prefix="combat")
        rotator.pick(combat_tracks, intensity=0.7, mood=MoodCategory.COMBAT)

        # Switch back to EXPLORATION — cooldown should be reset
        # All 4 tracks should be available again
        post_switch_picks = set()
        for _ in range(10):
            result = rotator.pick(tracks, intensity=0.5, mood=MoodCategory.EXPLORATION)
            post_switch_picks.add(result)

        # After reset, we should be able to pick tracks that were on cooldown
        assert len(post_switch_picks) == 4, (
            f"After mood reset, all 4 tracks should be reachable. Got {len(post_switch_picks)}"
        )

    def test_same_mood_preserves_cooldown(self):
        """Picking with the same mood should NOT reset cooldown."""
        rotator = ThemeRotator(cooldown_tracks=3)
        tracks = _make_tracks(4)

        picks: list[str] = []
        for _ in range(8):
            result = rotator.pick(tracks, intensity=0.5, mood=MoodCategory.EXPLORATION)
            picks.append(result)

        # Cooldown should be enforced throughout
        for i in range(len(picks)):
            window = picks[max(0, i - 3) : i]
            assert picks[i] not in window


# ---------------------------------------------------------------------------
# AC4: Resolution trigger — prefer resolution type on combat→other transition
# ---------------------------------------------------------------------------


class TestResolutionTrigger:
    """First pick after combat→non-combat should prefer resolution variation type."""

    def test_resolution_preferred_after_combat_to_exploration(self):
        """After switching from combat to exploration, resolution type should be preferred."""
        rotator = ThemeRotator(cooldown_tracks=0)
        pool = _make_variations_pool()

        # Establish combat mood
        combat_pool = [_make_variation("combat_1.ogg", "full")]
        rotator.pick(combat_pool, intensity=0.8, mood=MoodCategory.COMBAT)

        # Switch to exploration — should prefer resolution
        resolution_count = 0
        trials = 50
        for _ in range(trials):
            # Create fresh rotator each time to get the transition repeatedly
            r = ThemeRotator(cooldown_tracks=0)
            r.pick(combat_pool, intensity=0.8, mood=MoodCategory.COMBAT)
            result = r.pick(pool, intensity=0.5, mood=MoodCategory.EXPLORATION)
            if result == "resolution_1.ogg":
                resolution_count += 1

        # Resolution should be picked significantly more than its 1/8 base probability
        assert resolution_count > trials * 0.3, (
            f"Resolution should be preferred after combat→exploration. "
            f"Got {resolution_count}/{trials} ({resolution_count / trials:.0%})"
        )

    def test_no_resolution_trigger_on_non_combat_transition(self):
        """Transition between non-combat moods should NOT trigger resolution preference."""
        rotator = ThemeRotator(cooldown_tracks=0)
        pool = _make_variations_pool()

        # Establish exploration mood
        rotator.pick(pool, intensity=0.5, mood=MoodCategory.EXPLORATION)

        # Switch to tavern — should NOT prefer resolution
        resolution_count = 0
        trials = 100
        for _ in range(trials):
            r = ThemeRotator(cooldown_tracks=0)
            r.pick(pool, intensity=0.5, mood=MoodCategory.EXPLORATION)
            result = r.pick(pool, intensity=0.5, mood=MoodCategory.TAVERN)
            if result == "resolution_1.ogg":
                resolution_count += 1

        # Resolution should NOT be disproportionately picked
        # At 1/8 base rate, expect ~12.5 in 100 trials. Allow up to 25 for variance.
        assert resolution_count < trials * 0.25, (
            f"Resolution should NOT be preferred on non-combat transition. "
            f"Got {resolution_count}/{trials}"
        )

    def test_resolution_trigger_only_on_first_pick(self):
        """Resolution preference should only apply to the first pick after mood change."""
        rotator = ThemeRotator(cooldown_tracks=0)
        pool = _make_variations_pool()

        combat_pool = [_make_variation("combat_1.ogg", "full")]
        rotator.pick(combat_pool, intensity=0.8, mood=MoodCategory.COMBAT)

        # First pick after combat — resolution trigger active
        rotator.pick(pool, intensity=0.5, mood=MoodCategory.EXPLORATION)

        # Second pick in same mood — resolution trigger should be consumed
        resolution_count = 0
        trials = 100
        for _ in range(trials):
            r = ThemeRotator(cooldown_tracks=0)
            r.pick(combat_pool, intensity=0.8, mood=MoodCategory.COMBAT)
            r.pick(pool, intensity=0.5, mood=MoodCategory.EXPLORATION)  # consumes trigger
            result = r.pick(pool, intensity=0.5, mood=MoodCategory.EXPLORATION)  # second pick
            if result == "resolution_1.ogg":
                resolution_count += 1

        assert resolution_count < trials * 0.25, (
            f"Resolution trigger should only apply to first pick. "
            f"Got {resolution_count}/{trials} on second pick"
        )


# ---------------------------------------------------------------------------
# AC5: Backward compatibility with flat MoodTrack objects
# ---------------------------------------------------------------------------


class TestFlatMoodTrackCompat:
    """ThemeRotator should work with MoodTrack objects that have no variation_type."""

    def test_pick_returns_path_from_mood_track(self):
        """Flat MoodTrack objects should return their path string."""
        rotator = ThemeRotator()
        tracks = _make_tracks(3)
        result = rotator.pick(tracks, intensity=0.5, mood=MoodCategory.EXPLORATION)
        assert result is not None
        valid_paths = {t.path for t in tracks}
        assert result in valid_paths, f"Expected one of {valid_paths}, got {result}"

    def test_all_flat_tracks_reachable(self):
        """With enough picks, all flat tracks should eventually be selected."""
        rotator = ThemeRotator(cooldown_tracks=0)
        tracks = _make_tracks(3)
        results = set()
        for _ in range(50):
            result = rotator.pick(tracks, intensity=0.5, mood=MoodCategory.EXPLORATION)
            results.add(result)
        valid_paths = {t.path for t in tracks}
        assert results == valid_paths, f"Expected all paths {valid_paths}, got {results}"

    def test_flat_tracks_ignore_intensity(self):
        """Flat MoodTrack objects have no variation_type, so intensity can't weight them.
        All tracks should be roughly equally selected at any intensity."""
        rotator = ThemeRotator(cooldown_tracks=0)
        tracks = _make_tracks(3)

        counts: Counter[str] = Counter()
        for _ in range(300):
            result = rotator.pick(tracks, intensity=0.9, mood=MoodCategory.COMBAT)
            counts[result] += 1

        # Each track should appear at least 50 times out of 300 (uniform-ish)
        for path, count in counts.items():
            assert count > 30, (
                f"Flat track {path} should be roughly uniform, got {count}/300"
            )

    def test_mixed_flat_and_variation_candidates(self):
        """If candidates contain a mix of MoodTrack and Variation objects, handle both."""
        rotator = ThemeRotator(cooldown_tracks=0)
        flat = _make_tracks(2, prefix="flat")
        variations = [_make_variation("var_1.ogg", "full"), _make_variation("var_2.ogg", "ambient")]
        mixed = list(flat) + variations  # type: ignore[operator]

        results = set()
        for _ in range(100):
            result = rotator.pick(mixed, intensity=0.5, mood=MoodCategory.EXPLORATION)
            results.add(result)

        # Should be able to pick from both types
        assert len(results) >= 3, f"Mixed pool should yield diverse picks, got {results}"


# ---------------------------------------------------------------------------
# AC6 / Edge Cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases for robustness."""

    def test_single_track_always_returns_it(self):
        """With only 1 track, it should always be returned regardless of cooldown."""
        rotator = ThemeRotator(cooldown_tracks=3)
        tracks = _make_tracks(1)
        for _ in range(10):
            result = rotator.pick(tracks, intensity=0.5, mood=MoodCategory.EXPLORATION)
            assert result == tracks[0].path

    def test_empty_pool_returns_none(self):
        """Empty candidate list should return None."""
        rotator = ThemeRotator()
        result = rotator.pick([], intensity=0.5, mood=MoodCategory.EXPLORATION)
        assert result is None

    def test_all_on_cooldown_resets_and_picks(self):
        """When all tracks are on cooldown, reset cooldown and pick anyway."""
        rotator = ThemeRotator(cooldown_tracks=5)
        tracks = _make_tracks(3)  # fewer tracks than cooldown window

        # Should still be able to pick — cooldown resets when all exhausted
        results = []
        for _ in range(10):
            result = rotator.pick(tracks, intensity=0.5, mood=MoodCategory.EXPLORATION)
            assert result is not None, "Should never return None when tracks are available"
            results.append(result)

        # Should use all available tracks
        assert len(set(results)) == 3

    def test_none_mood_works(self):
        """Passing mood=None should work (no mood tracking)."""
        rotator = ThemeRotator()
        tracks = _make_tracks(3)
        result = rotator.pick(tracks, intensity=0.5, mood=None)
        assert result is not None

    def test_intensity_clamped_or_accepted_at_boundaries(self):
        """Intensity at 0.0 and 1.0 should work without error."""
        rotator = ThemeRotator(cooldown_tracks=0)
        tracks = _make_tracks(3)
        result_low = rotator.pick(tracks, intensity=0.0, mood=MoodCategory.EXPLORATION)
        result_high = rotator.pick(tracks, intensity=1.0, mood=MoodCategory.EXPLORATION)
        assert result_low is not None
        assert result_high is not None


# ---------------------------------------------------------------------------
# NFR1: Performance — track selection < 1ms
# ---------------------------------------------------------------------------


class TestPerformance:
    """Track selection should be fast enough for the game loop."""

    def test_selection_under_1ms(self):
        """Single pick should complete in under 1ms."""
        import time

        rotator = ThemeRotator(cooldown_tracks=3)
        tracks = _make_tracks(20)  # larger pool than typical
        mood = MoodCategory.EXPLORATION

        # Warm up
        rotator.pick(tracks, intensity=0.5, mood=mood)

        # Time 100 picks
        start = time.perf_counter_ns()
        for _ in range(100):
            rotator.pick(tracks, intensity=0.5, mood=mood)
        elapsed_ns = time.perf_counter_ns() - start

        avg_ms = (elapsed_ns / 100) / 1_000_000
        assert avg_ms < 1.0, f"Average pick time {avg_ms:.3f}ms exceeds 1ms budget"
