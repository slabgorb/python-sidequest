"""Tests for 23-10: Wire BeatFilter into render pipeline.

TDD RED — all tests should fail until implementation exists.

`BeatFilter.should_generate()` exists at `sidequest/renderer/beat_filter.py` and
is fully implemented, but is NEVER CALLED from `orchestrator._bg_render()`. The
render pipeline currently submits every StageCue to the render queue regardless
of narrative significance.

After wiring, `_bg_render()` must call `should_generate(response, state,
previous_location)` and skip queue submission when it returns False.

Acceptance criteria:
  AC1: BeatFilter is referenced / instantiated in Orchestrator
  AC2: should_generate() is called before submitting cues to render queue
  AC3: Mundane narration (inventory, small talk) skips image generation
  AC4: Dramatic beats (combat, location changes, NPC intros) trigger renders
  AC5: No regressions in existing render pipeline
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.renderer.beat_filter import should_generate
from sidequest.renderer.models import RenderTier, StageCue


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


def _make_cue(**overrides) -> StageCue:
    """Build a StageCue with sensible defaults."""
    defaults = {
        "tier": RenderTier.SCENE_ILLUSTRATION,
        "subject": "a dark forest",
        "location": "forest clearing",
    }
    defaults.update(overrides)
    return StageCue(**defaults)


# ---------------------------------------------------------------------------
# AC1: BeatFilter is referenced in Orchestrator
# ---------------------------------------------------------------------------


class TestBeatFilterInOrchestrator:
    """Orchestrator must import and use BeatFilter functionality."""

    def test_orchestrator_imports_beat_filter(self):
        """The orchestrator module must import beat_filter."""
        import sidequest.orchestrator as orch_mod

        assert hasattr(orch_mod, "should_generate") or hasattr(
            orch_mod, "beat_filter"
        ), "Orchestrator must import should_generate or beat_filter module"

    def test_orchestrator_tracks_previous_location(self):
        """Orchestrator must track previous_location for BeatFilter's
        location-change detection (the third arg to should_generate)."""
        import sidequest.orchestrator as orch_mod
        import inspect

        source = inspect.getsource(orch_mod.Orchestrator)
        assert (
            "previous_location" in source or "_previous_location" in source
        ), "Orchestrator must track previous_location for BeatFilter"


# ---------------------------------------------------------------------------
# AC2: should_generate() is called before submitting cues
# ---------------------------------------------------------------------------


class TestBeatFilterGatesRenderSubmission:
    """_bg_render must call should_generate() before queue submission."""

    def test_bg_render_calls_should_generate(self):
        """Verify that _bg_render consults should_generate before submitting."""
        import sidequest.orchestrator as orch_mod
        import inspect

        source = inspect.getsource(orch_mod.Orchestrator._bg_render)
        assert "should_generate" in source, (
            "_bg_render must call should_generate() to gate render submission"
        )

    def test_bg_render_skips_when_should_generate_returns_false(self):
        """When should_generate returns False, no cues should be submitted."""
        import sidequest.orchestrator as orch_mod
        import inspect

        source = inspect.getsource(orch_mod.Orchestrator._bg_render)
        # Must have conditional logic based on should_generate
        assert "should_generate" in source and (
            "if not" in source or "if should" in source or "False" in source
        ), "_bg_render must conditionally skip submission based on should_generate"


# ---------------------------------------------------------------------------
# AC3: Mundane narration skips image generation
# ---------------------------------------------------------------------------


class TestMundaneNarrationSkipsRender:
    """Inventory management, small talk, and dialogue should not render."""

    def test_inventory_pickup_skips_render(self):
        state = _state()
        result = should_generate(
            "You pick up the rusty key and add it to your inventory.",
            state,
            previous_location="forest clearing",
        )
        assert result is False, "Inventory management should not trigger render"

    def test_equipment_management_skips_render(self):
        state = _state()
        result = should_generate(
            "You equip the leather armor and store the old tunic.",
            state,
            previous_location="forest clearing",
        )
        assert result is False, "Equipment management should not trigger render"

    def test_dialogue_heavy_text_skips_render(self):
        state = _state()
        # More than 50% quoted speech
        text = (
            '"Hello there, traveler," the innkeeper says. '
            '"Would you like a room for the night?" '
            '"Yes please," you reply. "How much?"'
        )
        result = should_generate(text, state, previous_location="forest clearing")
        assert result is False, "Dialogue-heavy text should not trigger render"

    def test_ordering_at_tavern_skips_render(self):
        state = _state()
        result = should_generate(
            "The barkeep nods and orders another round of ale.",
            state,
            previous_location="forest clearing",
        )
        assert result is False, "Mundane tavern actions should not trigger render"

    def test_empty_text_skips_render(self):
        state = _state()
        result = should_generate("", state, previous_location=None)
        assert result is False, "Empty text should not trigger render"


# ---------------------------------------------------------------------------
# AC4: Dramatic beats trigger renders
# ---------------------------------------------------------------------------


class TestDramaticBeatsTriggerRender:
    """Combat, location changes, and NPC introductions should trigger render."""

    def test_location_change_triggers_render(self):
        state = _state(location="tavern")
        result = should_generate(
            "You step into the dimly lit tavern.",
            state,
            previous_location="forest clearing",
        )
        assert result is True, "Location change should trigger render"

    def test_combat_triggers_render(self):
        from sidequest.game.state import CombatState

        state = _state(combat=CombatState(in_combat=True))
        result = should_generate(
            "The goblin lunges at you with a rusty blade!",
            state,
            previous_location=None,
        )
        assert result is True, "Combat should trigger render"

    def test_npc_introduction_triggers_render(self):
        state = _state()
        result = should_generate(
            "A cloaked figure emerges from the shadows, their face hidden beneath a deep hood.",
            state,
            previous_location=None,
        )
        assert result is True, "NPC introduction should trigger render"

    def test_mysterious_stranger_triggers_render(self):
        state = _state()
        result = should_generate(
            "A stranger appears at the doorway, tall and imposing.",
            state,
            previous_location=None,
        )
        assert result is True, "Mysterious stranger should trigger render"


# ---------------------------------------------------------------------------
# AC5: Integration — _bg_render respects BeatFilter gate
# ---------------------------------------------------------------------------


class TestBgRenderIntegration:
    """Integration tests: _bg_render must skip submission for mundane text."""

    @pytest.mark.asyncio
    async def test_bg_render_submits_dramatic_cues(self):
        """Dramatic narration should result in cues being submitted."""
        from sidequest.game.state import CombatState

        state = _state(combat=CombatState(in_combat=True))

        mock_queue = AsyncMock()
        mock_queue.submit = AsyncMock()

        mock_interpreter = MagicMock()
        mock_interpreter.interpret = MagicMock(
            return_value=[_make_cue(tier=RenderTier.TACTICAL_SKETCH)]
        )

        # Build a minimal orchestrator-like object to test _bg_render
        # We patch should_generate to return True for dramatic text
        with patch(
            "sidequest.orchestrator.should_generate", return_value=True
        ) as mock_sg:
            from sidequest.orchestrator import Orchestrator

            # Call _bg_render on a mock orchestrator
            orch = MagicMock(spec=Orchestrator)
            orch.state = state
            orch.render_queue = mock_queue
            orch.scene_interpreter = mock_interpreter
            orch._previous_location = "forest clearing"
            orch.turn_count = 0
            orch._server_submitted_render = False

            # Call the real _bg_render method
            await Orchestrator._bg_render(orch, "A goblin attacks!")

            mock_sg.assert_called_once()
            mock_queue.submit.assert_called()

    @pytest.mark.asyncio
    async def test_bg_render_skips_mundane_cues(self):
        """Mundane narration should NOT result in cue submission."""
        state = _state()

        mock_queue = AsyncMock()
        mock_queue.submit = AsyncMock()

        mock_interpreter = MagicMock()
        # Even if interpreter returns cues, should_generate gate blocks them
        mock_interpreter.interpret = MagicMock(
            return_value=[_make_cue()]
        )

        with patch(
            "sidequest.orchestrator.should_generate", return_value=False
        ) as mock_sg:
            from sidequest.orchestrator import Orchestrator

            orch = MagicMock(spec=Orchestrator)
            orch.state = state
            orch.render_queue = mock_queue
            orch.scene_interpreter = mock_interpreter
            orch._previous_location = None

            await Orchestrator._bg_render(
                orch, "You pick up the key and add it to your inventory."
            )

            mock_sg.assert_called_once()
            mock_queue.submit.assert_not_called(), (
                "Mundane text should not submit cues to render queue"
            )

    @pytest.mark.asyncio
    async def test_bg_render_no_regression_when_queue_is_none(self):
        """When render_queue is None, _bg_render should still return cleanly."""
        from sidequest.orchestrator import Orchestrator

        orch = MagicMock(spec=Orchestrator)
        orch.state = _state()
        orch.render_queue = None

        # Should not raise
        await Orchestrator._bg_render(orch, "anything at all")

    @pytest.mark.asyncio
    async def test_bg_render_updates_previous_location(self):
        """After processing, previous_location should track current location."""
        state = _state(location="tavern")

        mock_queue = AsyncMock()
        mock_queue.submit = AsyncMock()

        mock_interpreter = MagicMock()
        mock_interpreter.interpret = MagicMock(
            return_value=[_make_cue(tier=RenderTier.LANDSCAPE)]
        )

        with patch(
            "sidequest.orchestrator.should_generate", return_value=True
        ):
            from sidequest.orchestrator import Orchestrator

            orch = MagicMock(spec=Orchestrator)
            orch.state = state
            orch.render_queue = mock_queue
            orch.scene_interpreter = mock_interpreter
            orch._previous_location = "forest clearing"
            orch.turn_count = 0
            orch._server_submitted_render = False

            await Orchestrator._bg_render(orch, "You enter the tavern.")

            # After render, previous_location should be updated to current
            assert orch._previous_location == "tavern", (
                "previous_location must be updated after render to track location changes"
            )


# ---------------------------------------------------------------------------
# Edge cases — BeatFilter boundary behavior
# ---------------------------------------------------------------------------


class TestBeatFilterEdgeCases:
    """Edge cases for should_generate that could slip through."""

    def test_same_location_no_combat_no_intro_returns_false(self):
        """Plain narration with no dramatic markers returns False."""
        state = _state(location="forest clearing")
        result = should_generate(
            "The wind rustles through the leaves. Nothing stirs.",
            state,
            previous_location="forest clearing",
        )
        assert result is False, "Same location with no drama should skip render"

    def test_location_none_previous_none_no_combat(self):
        """First turn — no previous location, no combat."""
        state = _state(location="")
        result = should_generate(
            "You sit quietly by the fire.",
            state,
            previous_location=None,
        )
        assert result is False, "Quiet scene with no prior location should skip render"

    def test_combat_state_overrides_mundane_text(self):
        """Even if the text is mundane, combat state should trigger render."""
        from sidequest.game.state import CombatState

        state = _state(combat=CombatState(in_combat=True))
        result = should_generate(
            "You look around the room.",
            state,
            previous_location=None,
        )
        assert result is True, "Active combat should always trigger render"
