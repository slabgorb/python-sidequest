"""Tests for epic 19 — Integration Wiring Catch-Up.

Covers three wiring changes:
1. format_* context functions wired into Orchestrator._build_agent_context
2. CachedRenderQueue replacing RenderQueue in Orchestrator
3. Slash command registration in SidequestBot

Each section verifies the wiring is connected, not just that the
underlying functions work in isolation.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.npc import NPC
from sidequest.game.state import GameState
from sidequest.renderer.models import RenderResult, RenderTier, StageCue
from sidequest.renderer.queue import CachedRenderQueue, RenderQueue


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _make_character(**overrides) -> Character:
    """Build a Character with sensible defaults, overridable."""
    defaults = dict(
        name="Kael",
        race="Human",
        char_class="Fighter",
        level=3,
        hp=25,
        max_hp=30,
        ac=16,
        description="A scarred mercenary with a limp.",
        personality="Cautious and pragmatic",
        backstory="Former soldier who deserted after the Siege of Ashenmoor.",
        inventory=["longsword", "shield", "bedroll"],
        relationships=[Relationship(target="Sera", description="trusted ally")],
        narrative_state=NarrativeState(
            situation="Camped outside the village",
            emotional_state="wary",
            goals=["find the missing courier", "earn coin"],
        ),
    )
    defaults.update(overrides)
    return Character(**defaults)


def _make_state(**overrides) -> GameState:
    """Build a GameState with one character and sensible defaults."""
    char = overrides.pop("character", _make_character())
    defaults = dict(
        characters=[char],
        location="The crossroads outside a small village",
        time_of_day="dusk",
        quest_log={"find_the_courier": "in_progress"},
        notes=["The innkeeper mentioned bandits on the north road."],
    )
    defaults.update(overrides)
    state = GameState(**defaults)
    # Add a default NPC (barkeep) so NPC context routing works correctly
    state.npc_registry.add(NPC(
        name="Kael",
        role="barkeep",
        personality="Cautious and pragmatic",
        backstory="Former soldier who deserted after the Siege of Ashenmoor.",
        description="A scarred mercenary with a limp.",
        relationships=[Relationship(target="Sera", description="trusted ally")],
        narrative_state=NarrativeState(
            situation="Camped outside the village",
            emotional_state="wary",
            goals=["find the missing courier", "earn coin"],
        ),
        level=3,
        hp=25,
        max_hp=30,
        ac=16,
    ))
    return state


def _make_cue(**overrides) -> StageCue:
    defaults = dict(
        tier=RenderTier.SCENE_ILLUSTRATION,
        subject="A dark tavern interior",
        location="The Rusty Tankard",
        characters=["Kael"],
        mood="tense",
        seed=42,
    )
    defaults.update(overrides)
    return StageCue(**defaults)


def _make_render_result(cue: StageCue, tmp_path: Path) -> RenderResult:
    img = tmp_path / "test.png"
    img.write_bytes(b"\x89PNG fake image data")
    return RenderResult(
        image_path=img,
        width=512,
        height=512,
        generation_time_ms=100,
        tier=cue.tier,
        cue=cue,
        worker="test",
    )


# ===========================================================================
# 1. format_* context wiring — Orchestrator._build_agent_context
# ===========================================================================


class TestBuildAgentContext:
    """Verify the orchestrator calls the right formatter per agent route."""

    def _make_orchestrator(self, state: GameState | None = None):
        from sidequest.orchestrator import Orchestrator

        s = state or _make_state()
        return Orchestrator(s)

    def test_narrator_route_uses_format_character_context(self):
        """Narrator agent should get character-focused context, not raw JSON."""
        orch = self._make_orchestrator()
        ctx = orch._build_agent_context("narrator", "I look around")
        # format_character_context produces a markdown header with name/race/class
        assert "## Kael — Human Fighter (Level 3)" in ctx
        # Should NOT be raw JSON (no opening brace at start of state block)
        state_block = ctx.split("<context>\n")[1].split("\n</context>")[0]
        assert not state_block.strip().startswith("{")

    def test_combat_route_uses_format_combat_context(self):
        """Combat agent should get mechanics-heavy context."""
        orch = self._make_orchestrator()
        ctx = orch._build_agent_context("combat", "I attack the goblin")
        assert "HP: 25/30 | AC: 16" in ctx
        assert "Fighting style/personality: Cautious and pragmatic" in ctx

    def test_npc_route_uses_format_npc_context(self):
        """NPC agent should get format_npc_context() output, not raw JSON."""
        orch = self._make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        # NPC route now uses format_npc_context() — check structured markdown
        assert "<!-- START: npc -->" in ctx
        assert "## Kael" in ctx
        assert "Personality:" in ctx
        # NPC context includes relationships
        assert "Sera" in ctx

    def test_world_state_route_uses_format_world_state_context(self):
        """World state agent should get a structured world overview."""
        orch = self._make_orchestrator()
        ctx = orch._build_agent_context("world_state", "I pick up the key")
        assert "## World State" in ctx
        assert "Location:" in ctx
        assert "find_the_courier" in ctx

    def test_unknown_agent_falls_back_to_raw_json(self):
        """An unrecognized agent name should fall back to state.to_json()."""
        orch = self._make_orchestrator()
        ctx = orch._build_agent_context("unknown_agent", "something")
        # Extract content between <context> tags
        state_block = ctx.split("<context>\n")[1].split("\n</context>")[0]
        # to_json() produces a JSON string
        assert state_block.strip().startswith("{")

    def test_narrator_with_no_characters_falls_back(self):
        """If no characters exist, narrator should fall back to raw JSON."""
        state = GameState()  # no characters
        orch = self._make_orchestrator(state)
        ctx = orch._build_agent_context("narrator", "hello")
        state_block = ctx.split("<context>\n")[1].split("\n</context>")[0]
        assert state_block.strip().startswith("{")

    def test_combat_with_no_characters_falls_back(self):
        """If no characters exist, combat should fall back to raw JSON."""
        state = GameState()
        orch = self._make_orchestrator(state)
        ctx = orch._build_agent_context("combat", "I attack")
        state_block = ctx.split("<context>\n")[1].split("\n</context>")[0]
        assert state_block.strip().startswith("{")

    def test_player_input_preserved_in_context(self):
        """Player input should always appear in the <user-input> section."""
        orch = self._make_orchestrator()
        for agent in ["narrator", "combat", "npc", "world_state"]:
            ctx = orch._build_agent_context(agent, "I open the chest")
            assert "<user-input>\nI open the chest\n</user-input>" in ctx

    def test_context_structure_has_game_state_and_player_action(self):
        """Every context string should have <context> and <user-input> sections."""
        orch = self._make_orchestrator()
        for agent in ["narrator", "combat", "npc", "world_state", "unknown"]:
            ctx = orch._build_agent_context(agent, "test")
            assert "<context>" in ctx
            assert "<user-input>" in ctx


# ===========================================================================
# 2. CachedRenderQueue wiring — Orchestrator uses cache
# ===========================================================================


class TestCachedRenderQueueWiring:
    """Verify Orchestrator creates a CachedRenderQueue (not plain RenderQueue)."""

    def test_orchestrator_creates_cached_render_queue(self):
        """When a renderer is provided, Orchestrator should use CachedRenderQueue."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.renderer.null import NullRenderer

        state = _make_state()
        orch = Orchestrator(state, renderer=NullRenderer())
        assert isinstance(orch.render_queue, CachedRenderQueue)

    def test_orchestrator_no_render_queue_without_renderer(self):
        """Without a renderer, render_queue should be None."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(state)
        assert orch.render_queue is None


class TestCachedRenderQueueCacheHit:
    """Verify CachedRenderQueue skips the renderer on cache hits."""

    @pytest.mark.asyncio
    async def test_cache_hit_skips_renderer(self, tmp_path):
        """A cached cue should not invoke the renderer."""
        from sidequest.media.cache import SceneCache

        cue = _make_cue()
        cached_result = _make_render_result(cue, tmp_path)

        # Pre-populate cache
        cache = SceneCache(cache_dir=tmp_path / "cache", max_size_bytes=10 * 1024 * 1024)
        cache.put(cue, cached_result)

        renderer = MagicMock()
        renderer.render = AsyncMock()
        on_complete = AsyncMock()

        q = CachedRenderQueue(renderer, cache, on_complete)
        await q.start()
        await q.submit(cue)

        # Give the worker time to process
        await asyncio.sleep(0.1)
        await q.stop()

        # Renderer should NOT have been called
        renderer.render.assert_not_called()
        # on_complete should have been called with cached result
        on_complete.assert_called_once()
        result = on_complete.call_args[0][0]
        assert result.worker == "cache"

    @pytest.mark.asyncio
    async def test_cache_miss_invokes_renderer_and_caches(self, tmp_path):
        """A cache miss should invoke the renderer and store the result."""
        from sidequest.media.cache import SceneCache

        cue = _make_cue()
        rendered = _make_render_result(cue, tmp_path)

        cache = SceneCache(cache_dir=tmp_path / "cache", max_size_bytes=10 * 1024 * 1024)

        renderer = MagicMock()
        renderer.render = AsyncMock(return_value=rendered)
        on_complete = AsyncMock()

        q = CachedRenderQueue(renderer, cache, on_complete)
        await q.start()
        await q.submit(cue)

        await asyncio.sleep(0.1)
        await q.stop()

        # Renderer should have been called
        renderer.render.assert_called_once_with(cue)
        on_complete.assert_called_once()

        # Cache should now contain the entry
        assert cache.get(cue) is not None

    @pytest.mark.asyncio
    async def test_second_submit_hits_cache(self, tmp_path):
        """Submitting the same cue twice: first renders, second hits cache."""
        from sidequest.media.cache import SceneCache

        cue = _make_cue()
        rendered = _make_render_result(cue, tmp_path)

        cache = SceneCache(cache_dir=tmp_path / "cache", max_size_bytes=10 * 1024 * 1024)

        renderer = MagicMock()
        renderer.render = AsyncMock(return_value=rendered)
        on_complete = AsyncMock()

        q = CachedRenderQueue(renderer, cache, on_complete)
        await q.start()

        await q.submit(cue)
        await asyncio.sleep(0.1)

        await q.submit(cue)
        await asyncio.sleep(0.1)

        await q.stop()

        # Renderer called only once (first time), cache hit on second
        assert renderer.render.call_count == 1
        assert on_complete.call_count == 2

        # Second call should have gotten the cached version
        second_result = on_complete.call_args_list[1][0][0]
        assert second_result.worker == "cache"


# ===========================================================================
# 3. Slash command registration in SidequestBot
# ===========================================================================


class TestSlashCommandRegistration:
    """Verify /start, /save, /map slash commands are registered on the bot."""

    def _make_bot(self):
        from sidequest.discord.bot import SidequestBot
        return SidequestBot()

    def _registered_names(self, bot) -> set[str]:
        return {cmd.name for cmd in bot._application_commands_to_add}

    def test_bot_has_start_command(self):
        """Bot should register a /start slash command."""
        bot = self._make_bot()
        assert "start" in self._registered_names(bot)

    def test_bot_has_save_command(self):
        """Bot should register a /save slash command."""
        bot = self._make_bot()
        assert "save" in self._registered_names(bot)

    def test_bot_has_map_command(self):
        """Bot should register a /map slash command."""
        bot = self._make_bot()
        assert "map" in self._registered_names(bot)

    def test_all_three_commands_registered(self):
        """All three slash commands should be registered together."""
        bot = self._make_bot()
        names = self._registered_names(bot)
        assert {"start", "save", "map"}.issubset(names)

    def test_bot_without_orchestrator(self):
        """Bot should start with no orchestrator — commands guard against this."""
        bot = self._make_bot()
        assert bot.orchestrator is None
