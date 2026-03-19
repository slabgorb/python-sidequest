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


# ---------------------------------------------------------------------------
# RED: Intensity boundary safety — out-of-range intensity must not crash
# ---------------------------------------------------------------------------


class TestIntensityBounds:
    """ThemeRotator must not crash when intensity is outside [0.0, 1.0].

    RED phase (review rework): These tests currently FAIL.

    Root cause: _weight() computes `1.0 + 3.0 * (1.0 - intensity)` for quiet
    types. When intensity > 4/3, this produces a NEGATIVE weight for ALL quiet
    tracks. Python's random.choices() raises ValueError when ALL weights are
    negative (total <= 0). Similarly, intensity < -1/3 causes all loud-type
    weights to go negative.

    Fix: Clamp intensity to [0.0, 1.0] inside _weight() before computing, OR
    add Field(ge=0.0, le=1.0) to AudioCue.intensity so invalid values never
    reach ThemeRotator.
    """

    def test_pick_does_not_crash_with_intensity_above_one_all_quiet_pool(self):
        """pick() crashes when intensity > 4/3 and pool is ALL quiet-type tracks.

        With intensity=2.0 and an all-ambient pool:
          weight each = 1.0 + 3.0 * (1.0 - 2.0) = -2.0  ← negative
        All weights negative → total = -6.0 → ValueError: Total of weights must
        be greater than zero.

        A mixed pool (ambient + full) does not crash because positive loud-type
        weights offset the negatives. But a realistic ambient-only theme family
        (e.g., a tavern rest scene) has no loud tracks to save it.
        """
        rotator = ThemeRotator(cooldown_tracks=0)
        # All-quiet pool — no loud types to rescue from negative weights
        pool = [
            _make_variation("ambient_1.ogg", "ambient"),
            _make_variation("ambient_2.ogg", "ambient"),
            _make_variation("sparse_1.ogg", "sparse"),
        ]
        # Must not raise ValueError when intensity > 4/3
        result = rotator.pick(pool, intensity=2.0, mood=None)
        assert result is not None

    def test_pick_does_not_crash_with_negative_intensity_all_loud_pool(self):
        """pick() crashes when intensity < -1/3 and pool is ALL loud-type tracks.

        With intensity=-1.0 and an all-loud pool:
          weight each = 1.0 + 3.0 * (-1.0) = -2.0  ← negative
        All weights negative → ValueError.
        """
        rotator = ThemeRotator(cooldown_tracks=0)
        # All-loud pool — no quiet types to rescue from negative weights
        pool = [
            _make_variation("full_1.ogg", "full"),
            _make_variation("overture_1.ogg", "overture"),
            _make_variation("tension_1.ogg", "tension_build"),
        ]
        # Must not raise ValueError when intensity < -1/3
        result = rotator.pick(pool, intensity=-1.0, mood=None)
        assert result is not None

    def test_pick_with_extreme_high_intensity_all_quiet_pool_returns_path(self):
        """Extreme intensity=10.0 with all-quiet pool must return a valid path."""
        rotator = ThemeRotator(cooldown_tracks=0)
        pool = [
            _make_variation("sparse.ogg", "sparse"),
            _make_variation("ambient.ogg", "ambient"),
        ]
        result = rotator.pick(pool, intensity=10.0, mood=None)
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# RED: Real Variation objects — field name contract between model and rotator
# ---------------------------------------------------------------------------


class TestRealVariationObjects:
    """ThemeRotator must correctly read variation type from real Variation instances.

    RED phase (review rework): These tests currently FAIL.

    Root cause: ThemeRotator._get_variation_type() calls:
        getattr(candidate, "variation_type", None)

    But the Variation Pydantic model (sidequest/genre/models.py) exposes the
    field as `.type`, not `.variation_type`. Real Variation objects always
    return None from _get_variation_type(), making all weights 1.0 — intensity
    weighting is entirely non-functional with real model instances.

    The existing tests in TestIntensityWeighting pass because they use
    MagicMock objects, which respond to any attribute including .variation_type.
    Mocks mask the field name mismatch.

    Fix: Either rename Variation.type → Variation.variation_type in models.py,
    OR update _get_variation_type() to read getattr(candidate, "type", None).
    """

    def test_get_variation_type_reads_real_variation_object(self):
        """_get_variation_type() must return the type string from a real Variation.

        Currently returns None because Variation.type is named "type", not
        "variation_type". This is the root cause of all intensity weighting
        failures with real model instances.
        """
        from sidequest.genre.models import Variation

        v = Variation(type="ambient", path="audio/track.ogg")
        result = ThemeRotator._get_variation_type(v)
        assert result == "ambient", (
            f"Expected 'ambient' but got {result!r}. "
            "ThemeRotator._get_variation_type() reads .variation_type but "
            "Variation model field is named .type — field name mismatch."
        )

    def test_intensity_weighting_works_with_real_variation_objects(self):
        """Intensity weighting must function with real Variation model instances.

        At low intensity (0.0), ambient/sparse types should be strongly preferred
        over full/loud types. Currently ALL real Variation objects get weight=1.0
        because _get_variation_type() returns None for them.

        Pool: 1 ambient + 1 full.
        At intensity=0.0 with correct weighting:
          ambient weight = 1.0 + 3.0*(1.0-0.0) = 4.0
          full weight    = 1.0 + 3.0*0.0       = 1.0
          P(ambient) = 4/5 = 80%
        At intensity=0.0 with broken weighting (all=1.0):
          P(ambient) = 1/2 = 50%

        Threshold of 65% separates correct (80%) from broken (50%).
        """
        from sidequest.genre.models import Variation

        rotator = ThemeRotator(cooldown_tracks=0)
        pool = [
            Variation(type="ambient", path="audio/ambient.ogg"),
            Variation(type="full", path="audio/full.ogg"),
        ]

        picks = [rotator.pick(pool, intensity=0.0, mood=None) for _ in range(200)]
        ambient_count = sum(1 for p in picks if "ambient" in p)

        assert ambient_count > 130, (
            f"Expected ambient > 130/200 picks at intensity=0.0, got {ambient_count}. "
            "Intensity weighting appears non-functional for real Variation objects. "
            "Check that ThemeRotator._get_variation_type() reads Variation.type correctly."
        )

    def test_high_intensity_prefers_loud_types_with_real_variation_objects(self):
        """At high intensity (1.0), loud types should dominate with real Variation objects.

        Pool: 1 full + 1 ambient.
        At intensity=1.0 with correct weighting:
          full weight    = 1.0 + 3.0*1.0       = 4.0
          ambient weight = 1.0 + 3.0*(1.0-1.0) = 1.0
          P(full) = 4/5 = 80%
        At intensity=1.0 with broken weighting (all=1.0):
          P(full) = 1/2 = 50%
        """
        from sidequest.genre.models import Variation

        rotator = ThemeRotator(cooldown_tracks=0)
        pool = [
            Variation(type="full", path="audio/full.ogg"),
            Variation(type="ambient", path="audio/ambient.ogg"),
        ]

        picks = [rotator.pick(pool, intensity=1.0, mood=None) for _ in range(200)]
        full_count = sum(1 for p in picks if "full" in p)

        assert full_count > 130, (
            f"Expected full > 130/200 picks at intensity=1.0, got {full_count}. "
            "High-intensity should strongly prefer loud/full variation types."
        )
