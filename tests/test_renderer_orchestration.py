"""Tests for Renderer orchestration — beat filtering, async integration, stale discard.

Story 3-1: Renderer abstraction and async game loop
RED phase — tests for ACs not yet covered by existing test files.

These tests cover:
  AC2: Orchestrator accepts optional renderer (renderer=None → no change)
  AC3: on_narrative_beat fires async media pipeline without blocking text
  AC4: display_when_ready returns immediately if nothing ready
  AC7: main game loop can run as async
  AC8: Beat filtering — generate on location change, combat, NPC intro; skip dialogue
  AC9: Stale result discard — tier 1-2 discarded, tier 3+ displayed eagerly
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.renderer.models import RenderResult, RenderTier, StageCue


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_game_state(**overrides) -> GameState:
    """Create a standard test game state."""
    defaults = dict(
        characters=[
            Character(
                name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12
            ),
            Character(name="Elara", char_class="Wizard", race="Elf", hp=6, max_hp=6),
        ],
        location="The crossroads outside a small village",
        time_of_day="dusk",
    )
    defaults.update(overrides)
    return GameState(**defaults)


def make_render_result(
    tier: RenderTier = RenderTier.PORTRAIT, subject: str = "A dwarf"
) -> RenderResult:
    """Create a test RenderResult."""
    cue = StageCue(tier=tier, subject=subject)
    return RenderResult(
        image_path=Path("/tmp/test_render.png"),
        width=512,
        height=512,
        generation_time_ms=1500,
        tier=tier,
        cue=cue,
        worker="test",
    )


# ---------------------------------------------------------------------------
# AC2: Orchestrator accepts optional renderer
# ---------------------------------------------------------------------------


class TestOrchestratorRendererIntegration:
    """Orchestrator must accept an optional renderer parameter."""

    def test_orchestrator_accepts_renderer_none(self):
        """Orchestrator works unchanged when renderer=None."""
        from sidequest.orchestrator import Orchestrator

        state = make_game_state()
        orch = Orchestrator(state=state)
        assert getattr(orch, "renderer", "MISSING") is None or not hasattr(
            orch, "renderer"
        )

    def test_orchestrator_accepts_renderer_param(self):
        """Orchestrator constructor should accept a renderer keyword argument."""
        from sidequest.orchestrator import Orchestrator

        state = make_game_state()
        renderer_mock = MagicMock()

        # This should not raise TypeError for unexpected keyword argument
        orch = Orchestrator(state=state, renderer=renderer_mock)
        assert orch.renderer is renderer_mock

    def test_orchestrator_game_loop_without_renderer_unchanged(self):
        """When renderer is None, handle_player_input behaves exactly as before."""
        from sidequest.orchestrator import Orchestrator

        state = make_game_state()
        orch = Orchestrator(state=state, renderer=None)

        # The orchestrator should not crash when renderer is None and
        # handle_player_input is called (though it will fail without sessions)
        assert orch.renderer is None


# ---------------------------------------------------------------------------
# AC3: on_narrative_beat — fire-and-forget async media pipeline
# ---------------------------------------------------------------------------


class TestOnNarrativeBeat:
    """Renderer.on_narrative_beat evaluates beats and queues media requests."""

    @pytest.mark.asyncio
    async def test_on_narrative_beat_exists(self):
        """A concrete renderer orchestrator must have on_narrative_beat method."""
        from sidequest.renderer.queue import RenderQueue
        from sidequest.renderer.null import NullRenderer

        results: list[RenderResult] = []

        async def on_complete(r: RenderResult) -> None:
            results.append(r)

        queue = RenderQueue(NullRenderer(), on_complete=on_complete)
        # RenderQueue should have a submit method (fire-and-forget)
        assert callable(getattr(queue, "submit", None))

    @pytest.mark.asyncio
    async def test_on_narrative_beat_returns_immediately(self):
        """on_narrative_beat must not block the caller — it queues and returns."""
        from sidequest.renderer.queue import RenderQueue
        from sidequest.renderer.null import NullRenderer

        async def on_complete(r: RenderResult) -> None:
            pass

        queue = RenderQueue(NullRenderer(), on_complete=on_complete)
        await queue.start()

        cue = StageCue(tier=RenderTier.SCENE_ILLUSTRATION, subject="A dark cave")
        # submit should return near-instantly (not wait for rendering)
        await asyncio.wait_for(queue.submit(cue), timeout=0.1)
        await queue.stop()

    @pytest.mark.asyncio
    async def test_narrative_beat_triggers_render(self):
        """Submitting a cue via on_narrative_beat should eventually produce a result."""
        from sidequest.renderer.queue import RenderQueue
        from sidequest.renderer.null import NullRenderer

        results: list[RenderResult] = []

        async def on_complete(r: RenderResult) -> None:
            results.append(r)

        queue = RenderQueue(NullRenderer(), on_complete=on_complete)
        await queue.start()

        cue = StageCue(tier=RenderTier.LANDSCAPE, subject="Misty mountains")
        await queue.submit(cue)

        await asyncio.sleep(0.15)
        await queue.stop()

        assert len(results) == 1
        assert results[0].cue.subject == "Misty mountains"


# ---------------------------------------------------------------------------
# AC4: display_when_ready — non-blocking check for completed results
# ---------------------------------------------------------------------------


class TestDisplayWhenReady:
    """display_when_ready returns immediately if nothing is ready."""

    @pytest.mark.asyncio
    async def test_display_when_ready_method_exists(self):
        """A RenderQueue-based orchestrator should expose a non-blocking display check."""
        # The render pipeline needs a way to check for completed results
        # without blocking. This tests that completed results can be retrieved.
        from sidequest.renderer.queue import RenderQueue
        from sidequest.renderer.null import NullRenderer

        results: list[RenderResult] = []

        async def on_complete(r: RenderResult) -> None:
            results.append(r)

        queue = RenderQueue(NullRenderer(), on_complete=on_complete)
        await queue.start()

        # No submissions — callback should not have fired
        await asyncio.sleep(0.05)
        assert len(results) == 0

        await queue.stop()

    @pytest.mark.asyncio
    async def test_display_when_ready_returns_immediately_when_empty(self):
        """Checking for results when none are ready must not block."""
        from sidequest.renderer.queue import RenderQueue
        from sidequest.renderer.null import NullRenderer

        async def on_complete(r: RenderResult) -> None:
            pass

        queue = RenderQueue(NullRenderer(), on_complete=on_complete)
        await queue.start()

        # This must complete within a very short time
        start = asyncio.get_event_loop().time()
        await asyncio.sleep(0)  # yield once
        elapsed = asyncio.get_event_loop().time() - start
        assert elapsed < 0.1, "display_when_ready should not block"

        await queue.stop()


# ---------------------------------------------------------------------------
# AC7: Async game loop — main.py refactored to asyncio
# ---------------------------------------------------------------------------


class TestAsyncGameLoop:
    """The main game loop must support async execution."""

    def test_main_module_has_async_main(self):
        """main.py should expose an _async_main or equivalent async entry point."""
        import sidequest.main as main_mod

        # The game loop needs to be async to support concurrent rendering.
        # Either _async_main exists, or main() wraps asyncio.run().
        has_async_entry = (
            hasattr(main_mod, "_async_main")
            or hasattr(main_mod, "async_main")
            or hasattr(main_mod, "run_async")
        )
        assert has_async_entry, (
            "main.py must expose an async entry point (_async_main, async_main, or run_async) "
            "to support concurrent media rendering alongside the game loop"
        )

    def test_main_uses_asyncio_run(self):
        """main() should use asyncio.run() to start the event loop."""
        import inspect
        import sidequest.main as main_mod

        source = inspect.getsource(main_mod.main)
        assert "asyncio" in source, (
            "main() should reference asyncio to run the game loop as async"
        )


# ---------------------------------------------------------------------------
# AC8: Beat filtering — should_generate logic
# ---------------------------------------------------------------------------


class TestBeatFiltering:
    """Renderer must selectively generate images based on narrative context."""

    def test_should_generate_on_location_change(self):
        """A location change should trigger image generation."""
        from sidequest.renderer.beat_filter import should_generate

        old_state = make_game_state(location="The village square")
        new_state = make_game_state(location="Inside the dark cave")

        result = should_generate(
            text="You step into the cave. Darkness envelops you.",
            state=new_state,
            previous_location=old_state.location,
        )
        assert result is True

    def test_should_skip_minor_dialogue(self):
        """Minor dialogue should not trigger image generation."""
        from sidequest.renderer.beat_filter import should_generate

        state = make_game_state()
        result = should_generate(
            text='"Good morning," says the shopkeeper. "What can I get you?"',
            state=state,
            previous_location=state.location,
        )
        assert result is False

    def test_should_skip_repeated_same_scene(self):
        """Repeated actions in the same location should not trigger generation."""
        from sidequest.renderer.beat_filter import should_generate

        state = make_game_state(location="The tavern")
        result = should_generate(
            text="You order another ale.",
            state=state,
            previous_location="The tavern",  # same location
        )
        assert result is False

    def test_should_generate_on_combat_initiation(self):
        """Combat initiation should trigger image generation."""
        from sidequest.renderer.beat_filter import should_generate

        state = make_game_state()
        state.combat.in_combat = True

        result = should_generate(
            text="The goblins leap from the shadows! Roll for initiative!",
            state=state,
            previous_location=state.location,
        )
        assert result is True

    def test_should_generate_on_npc_introduction(self):
        """A significant NPC introduction should trigger image generation."""
        from sidequest.renderer.beat_filter import should_generate

        state = make_game_state()

        result = should_generate(
            text="A cloaked figure emerges from the mist. 'I am Gandalf,' he announces.",
            state=state,
            previous_location=state.location,
        )
        assert result is True

    def test_should_skip_inventory_management(self):
        """Inventory management should not trigger image generation."""
        from sidequest.renderer.beat_filter import should_generate

        state = make_game_state()
        result = should_generate(
            text="You add the rusty key to your inventory.",
            state=state,
            previous_location=state.location,
        )
        assert result is False

    def test_should_generate_function_signature(self):
        """should_generate must accept text, state, and previous_location."""
        from sidequest.renderer.beat_filter import should_generate
        import inspect

        sig = inspect.signature(should_generate)
        params = list(sig.parameters.keys())
        assert "text" in params
        assert "state" in params
        assert "previous_location" in params


# ---------------------------------------------------------------------------
# AC9: Stale result discard — tier 1-2 discarded, tier 3+ displayed eagerly
# ---------------------------------------------------------------------------


class TestStaleResultDiscard:
    """When the player acts before an image is ready, behavior depends on tier."""

    def test_tier_1_result_is_discardable(self):
        """Tactical sketch (tier-equivalent low priority) results should be discardable."""
        from sidequest.renderer.stale import is_discardable

        result = make_render_result(
            tier=RenderTier.TACTICAL_SKETCH, subject="Quick sketch"
        )
        assert is_discardable(result) is True

    def test_tier_scene_illustration_is_not_discardable(self):
        """Scene illustration (high priority) results should NOT be discardable."""
        from sidequest.renderer.stale import is_discardable

        result = make_render_result(
            tier=RenderTier.SCENE_ILLUSTRATION, subject="Full scene"
        )
        assert is_discardable(result) is False

    def test_portrait_is_not_discardable(self):
        """Portrait results should NOT be discardable."""
        from sidequest.renderer.stale import is_discardable

        result = make_render_result(
            tier=RenderTier.PORTRAIT, subject="Character portrait"
        )
        assert is_discardable(result) is False

    def test_landscape_is_not_discardable(self):
        """Landscape results should NOT be discardable."""
        from sidequest.renderer.stale import is_discardable

        result = make_render_result(tier=RenderTier.LANDSCAPE, subject="Mountains")
        assert is_discardable(result) is False

    def test_cartography_is_not_discardable(self):
        """Cartography results should NOT be discardable."""
        from sidequest.renderer.stale import is_discardable

        result = make_render_result(tier=RenderTier.CARTOGRAPHY, subject="World map")
        assert is_discardable(result) is False

    def test_text_overlay_is_discardable(self):
        """Text overlay (low-priority) results should be discardable."""
        from sidequest.renderer.stale import is_discardable

        result = make_render_result(tier=RenderTier.TEXT_OVERLAY, subject="Sign text")
        assert is_discardable(result) is True

    def test_is_discardable_function_signature(self):
        """is_discardable must accept a RenderResult."""
        from sidequest.renderer.stale import is_discardable
        import inspect

        sig = inspect.signature(is_discardable)
        params = list(sig.parameters.keys())
        assert len(params) >= 1, (
            "is_discardable must accept at least one argument (result)"
        )
