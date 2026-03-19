"""Tests for SceneInterpreter location-aware render dedup (story 19-28).

LANDSCAPE cues should be suppressed when the player hasn't moved.
Tracks last_rendered_location and a configurable cooldown (default N=2 turns).
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.renderer.models import RenderTier
from sidequest.scene_interpreter import SceneInterpreter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _state(**overrides) -> GameState:
    """Build a GameState with sensible defaults for testing."""
    defaults = {
        "characters": [Character(name="Aldric", description="A wandering knight")],
        "location": "forest clearing",
        "time_of_day": "dusk",
    }
    defaults.update(overrides)
    return GameState(**defaults)


def _location_narrative(location: str = "tavern") -> str:
    """Return a narrative that triggers a LANDSCAPE cue."""
    return f"You step into the {location}, its air thick with pipe smoke."


# ---------------------------------------------------------------------------
# 1. SceneInterpreter tracks last_rendered_location state
# ---------------------------------------------------------------------------


class TestLastRenderedLocationTracking:
    """SceneInterpreter must persist last_rendered_location across calls."""

    def test_initial_last_rendered_location_is_none(self) -> None:
        si = SceneInterpreter()
        assert si.last_rendered_location is None

    def test_last_rendered_location_set_after_landscape_cue(self) -> None:
        si = SceneInterpreter()
        state = _state(location="The Rusty Nail Tavern")
        si.interpret(_location_narrative(), state)
        assert si.last_rendered_location == "The Rusty Nail Tavern"

    def test_last_rendered_location_not_set_by_non_landscape_cue(self) -> None:
        si = SceneInterpreter()
        # Combat narrative — no LANDSCAPE cue
        si.interpret("The goblin lunges at you with a rusty dagger.", _state())
        assert si.last_rendered_location is None

    def test_cooldown_counter_attribute_exists(self) -> None:
        si = SceneInterpreter()
        assert si.location_cooldown_remaining == 0


# ---------------------------------------------------------------------------
# 2. LANDSCAPE cues suppressed when location unchanged within cooldown
# ---------------------------------------------------------------------------


class TestLandscapeSuppression:
    """LANDSCAPE cues are suppressed when same location fires within N turns."""

    def test_second_landscape_same_location_suppressed(self) -> None:
        si = SceneInterpreter()
        state = _state(location="forest clearing")
        # First call — should produce LANDSCAPE
        cues1 = si.interpret(_location_narrative("forest"), state)
        landscapes1 = [c for c in cues1 if c.tier == RenderTier.LANDSCAPE]
        assert len(landscapes1) == 1

        # Second call, same location — LANDSCAPE should be suppressed
        cues2 = si.interpret(_location_narrative("forest"), state)
        landscapes2 = [c for c in cues2 if c.tier == RenderTier.LANDSCAPE]
        assert len(landscapes2) == 0

    def test_suppression_only_affects_landscape_tier(self) -> None:
        """Other cue types from the same narrative are still emitted."""
        si = SceneInterpreter()
        state = _state(location="forest clearing")
        # Prime with first LANDSCAPE
        si.interpret(_location_narrative("forest"), state)

        # Narrative with location keywords AND combat — LANDSCAPE suppressed, combat kept
        narrative = "You enter the clearing. A goblin attacks!"
        cues = si.interpret(narrative, state)
        landscapes = [c for c in cues if c.tier == RenderTier.LANDSCAPE]
        tactical = [c for c in cues if c.tier == RenderTier.TACTICAL_SKETCH]
        assert len(landscapes) == 0
        assert len(tactical) >= 1

    def test_suppression_within_default_cooldown(self) -> None:
        """Default cooldown of 2 turns suppresses second LANDSCAPE at same location."""
        si = SceneInterpreter()
        state = _state(location="forest clearing")

        # Turn 1 — fires
        cues = si.interpret(_location_narrative("forest"), state)
        assert any(c.tier == RenderTier.LANDSCAPE for c in cues)

        # Turn 2 — suppressed (within cooldown of 2)
        cues = si.interpret(_location_narrative("forest"), state)
        assert not any(c.tier == RenderTier.LANDSCAPE for c in cues)


# ---------------------------------------------------------------------------
# 3. LANDSCAPE cues fire normally when location changes
# ---------------------------------------------------------------------------


class TestLocationChange:
    """LANDSCAPE cues fire when the player moves to a new location."""

    def test_new_location_fires_landscape(self) -> None:
        si = SceneInterpreter()
        state1 = _state(location="forest clearing")
        si.interpret(_location_narrative("forest"), state1)

        # Different location — should fire
        state2 = _state(location="mountain pass")
        cues = si.interpret(
            "You arrive at the mountain pass, wind howling around you.", state2
        )
        landscapes = [c for c in cues if c.tier == RenderTier.LANDSCAPE]
        assert len(landscapes) >= 1

    def test_location_change_resets_cooldown(self) -> None:
        si = SceneInterpreter()
        state1 = _state(location="forest clearing")
        si.interpret(_location_narrative("forest"), state1)

        # Move to new location
        state2 = _state(location="mountain pass")
        si.interpret("You arrive at the mountain pass.", state2)

        # Return to original location — should fire again (cooldown was reset)
        state3 = _state(location="forest clearing")
        cues = si.interpret(_location_narrative("forest"), state3)
        landscapes = [c for c in cues if c.tier == RenderTier.LANDSCAPE]
        assert len(landscapes) >= 1

    def test_last_rendered_location_updates_on_change(self) -> None:
        si = SceneInterpreter()
        state1 = _state(location="forest clearing")
        si.interpret(_location_narrative("forest"), state1)
        assert si.last_rendered_location == "forest clearing"

        state2 = _state(location="mountain pass")
        si.interpret("You arrive at the mountain pass.", state2)
        assert si.last_rendered_location == "mountain pass"


# ---------------------------------------------------------------------------
# 4. Cooldown resets after N turns even at same location
# ---------------------------------------------------------------------------


class TestCooldownExpiry:
    """After N turns at the same location, LANDSCAPE cues fire again."""

    def test_default_cooldown_expires_after_n_turns(self) -> None:
        """Default cooldown of 2 — LANDSCAPE re-fires on turn 3 at same location."""
        si = SceneInterpreter()
        state = _state(location="forest clearing")

        # Turn 1 — fires
        cues = si.interpret(_location_narrative("forest"), state)
        assert any(c.tier == RenderTier.LANDSCAPE for c in cues)

        # Turn 2 — suppressed (cooldown=1 remaining)
        cues = si.interpret(_location_narrative("forest"), state)
        assert not any(c.tier == RenderTier.LANDSCAPE for c in cues)

        # Turn 3 — cooldown expired, should fire again
        cues = si.interpret(_location_narrative("forest"), state)
        assert any(c.tier == RenderTier.LANDSCAPE for c in cues)

    def test_custom_cooldown_value(self) -> None:
        """Cooldown is configurable via constructor."""
        si = SceneInterpreter(location_cooldown_turns=4)
        state = _state(location="forest clearing")

        # Turn 1 — fires
        cues = si.interpret(_location_narrative("forest"), state)
        assert any(c.tier == RenderTier.LANDSCAPE for c in cues)

        # Turns 2-4 — suppressed
        for _ in range(3):
            cues = si.interpret(_location_narrative("forest"), state)
            assert not any(c.tier == RenderTier.LANDSCAPE for c in cues)

        # Turn 5 — should fire again
        cues = si.interpret(_location_narrative("forest"), state)
        assert any(c.tier == RenderTier.LANDSCAPE for c in cues)

    def test_cooldown_decrements_on_non_landscape_narratives(self) -> None:
        """Cooldown ticks down even on turns that don't trigger location keywords."""
        si = SceneInterpreter()
        state = _state(location="forest clearing")

        # Turn 1 — fires LANDSCAPE
        si.interpret(_location_narrative("forest"), state)

        # Turn 2 — non-location narrative, cooldown should still decrement
        si.interpret("The goblin lunges at you with a rusty dagger.", state)

        # Turn 3 — cooldown should be expired, LANDSCAPE fires
        cues = si.interpret(_location_narrative("forest"), state)
        assert any(c.tier == RenderTier.LANDSCAPE for c in cues)


# ---------------------------------------------------------------------------
# 5. Word-token similarity catches near-duplicate subjects
# ---------------------------------------------------------------------------


class TestSubjectSimilarity:
    """Near-duplicate subjects (e.g., 'the misty forest' vs 'a foggy forest')
    should be detected and suppressed."""

    def test_similar_subjects_suppressed(self) -> None:
        si = SceneInterpreter()
        state = _state(location="the misty forest")
        si.interpret("You step into the misty forest clearing.", state)

        # Same location, similar phrasing
        state2 = _state(location="the misty forest")
        cues = si.interpret("You enter the foggy forest clearing.", state2)
        landscapes = [c for c in cues if c.tier == RenderTier.LANDSCAPE]
        assert len(landscapes) == 0

    def test_dissimilar_subjects_not_suppressed(self) -> None:
        """Genuinely different locations should NOT be suppressed by similarity."""
        si = SceneInterpreter()
        state1 = _state(location="dark cave")
        si.interpret("You enter the dark cave.", state1)

        state2 = _state(location="sunlit meadow")
        cues = si.interpret("You arrive at the sunlit meadow.", state2)
        landscapes = [c for c in cues if c.tier == RenderTier.LANDSCAPE]
        assert len(landscapes) >= 1

    def test_similarity_uses_word_tokens(self) -> None:
        """Similarity should be token-based, not exact string match."""
        si = SceneInterpreter()
        state = _state(location="ancient forest")
        si.interpret("You step into the ancient forest.", state)

        # "old forest" shares 'forest' token — similar enough to suppress
        state2 = _state(location="ancient forest")
        cues = si.interpret("You enter the ancient woods.", state2)
        landscapes = [c for c in cues if c.tier == RenderTier.LANDSCAPE]
        assert len(landscapes) == 0


# ---------------------------------------------------------------------------
# 6. Non-LANDSCAPE cues NOT suppressed by location cooldown
# ---------------------------------------------------------------------------


class TestNonLandscapeUnaffected:
    """Location cooldown must not affect TACTICAL_SKETCH, PORTRAIT,
    SCENE_ILLUSTRATION, or other tiers."""

    def test_combat_cue_not_suppressed(self) -> None:
        si = SceneInterpreter()
        state = _state(location="forest clearing")
        # Prime with LANDSCAPE
        si.interpret(_location_narrative("forest"), state)

        # Same location — combat should still fire
        cues = si.interpret("The bandit lunges at you from the shadows!", state)
        tactical = [c for c in cues if c.tier == RenderTier.TACTICAL_SKETCH]
        assert len(tactical) >= 1

    def test_portrait_cue_not_suppressed(self) -> None:
        si = SceneInterpreter()
        state = _state(location="forest clearing")
        si.interpret(_location_narrative("forest"), state)

        narrative = (
            "A tall woman in leather armor approaches. "
            "Her scarred face tells of a hundred battles, "
            "and she wears a silver pendant at her throat."
        )
        cues = si.interpret(narrative, state)
        portraits = [c for c in cues if c.tier == RenderTier.PORTRAIT]
        assert len(portraits) >= 1

    def test_scene_illustration_not_suppressed(self) -> None:
        si = SceneInterpreter()
        state = _state(location="forest clearing")
        si.interpret(_location_narrative("forest"), state)

        cues = si.interpret(
            "A shimmer of arcane light bursts from your fingertips.", state
        )
        illustrations = [c for c in cues if c.tier == RenderTier.SCENE_ILLUSTRATION]
        assert len(illustrations) >= 1

    def test_atmosphere_cue_not_suppressed(self) -> None:
        si = SceneInterpreter()
        state = _state(location="forest clearing")
        si.interpret(_location_narrative("forest"), state)

        cues = si.interpret(
            "Fog rolls in from the marshes, swallowing the road ahead.", state
        )
        illustrations = [c for c in cues if c.tier == RenderTier.SCENE_ILLUSTRATION]
        assert len(illustrations) >= 1


# ---------------------------------------------------------------------------
# 7. Edge cases
# ---------------------------------------------------------------------------


class TestDedupEdgeCases:
    """Edge cases for the location-aware dedup."""

    def test_first_render_no_previous_location(self) -> None:
        """First LANDSCAPE cue always fires (no previous location)."""
        si = SceneInterpreter()
        assert si.last_rendered_location is None
        cues = si.interpret(_location_narrative("tavern"), _state())
        landscapes = [c for c in cues if c.tier == RenderTier.LANDSCAPE]
        assert len(landscapes) >= 1

    def test_location_none_in_state(self) -> None:
        """When state.location is empty, LANDSCAPE cues should still fire."""
        si = SceneInterpreter()
        state = _state(location="")
        cues = si.interpret(_location_narrative("somewhere"), state)
        landscapes = [c for c in cues if c.tier == RenderTier.LANDSCAPE]
        assert len(landscapes) >= 1

    def test_empty_subject_does_not_crash(self) -> None:
        """Narrative with location keyword but no extractable subject."""
        si = SceneInterpreter()
        state = _state(location="forest clearing")
        # First call to prime
        si.interpret("You enter.", state)
        # Second call — should not crash even with minimal subject
        cues = si.interpret("You enter.", state)
        # Just verify no exception; suppression behavior is fine either way
        assert isinstance(cues, list)

    def test_cooldown_zero_means_no_suppression(self) -> None:
        """Setting cooldown to 0 disables suppression entirely."""
        si = SceneInterpreter(location_cooldown_turns=0)
        state = _state(location="forest clearing")

        cues1 = si.interpret(_location_narrative("forest"), state)
        assert any(c.tier == RenderTier.LANDSCAPE for c in cues1)

        cues2 = si.interpret(_location_narrative("forest"), state)
        assert any(c.tier == RenderTier.LANDSCAPE for c in cues2)

    def test_interpreter_state_isolated_per_instance(self) -> None:
        """Two SceneInterpreter instances do not share dedup state."""
        si1 = SceneInterpreter()
        si2 = SceneInterpreter()
        state = _state(location="forest clearing")

        si1.interpret(_location_narrative("forest"), state)
        # si2 has never seen this location — should fire
        cues = si2.interpret(_location_narrative("forest"), state)
        landscapes = [c for c in cues if c.tier == RenderTier.LANDSCAPE]
        assert len(landscapes) >= 1
