"""Tests for 41-2: World state agent — include current state context on every call.

TDD RED — all tests should fail until implementation exists.

The `_bg_state_update()` method sends a bare prompt with only the player action
and narrator response to the world_state agent. It does NOT include current game
state context (via `format_world_state_context()`), cartography context, or hooks
context. This makes the agent hallucinate state changes because it has no idea
what the current state even is.

The fix: `_bg_state_update()` must include the same context that
`_build_agent_context("world_state", ...)` provides — formatted world state,
cartography context when available, and character hooks.

Acceptance criteria:
  AC1: World state agent receives formatted game state context in every call
  AC2: Context includes location, characters, inventory, quest log, atmosphere
  AC3: Cartography context is included when genre pack has cartography config
  AC4: Tests verify context is formatted and passed to agent session
  AC5: No regression in existing state update behavior
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.agents.world_state import (
    format_cartography_context,
    format_world_state_context,
)
from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    CartographyConfig,
    DangerLevel,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RegionDef,
    RouteDef,
    RulesConfig,
    TravelDistance,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_character(
    name: str = "Kael",
    race: str = "Human",
    char_class: str = "Fighter",
    hp: int = 20,
    max_hp: int = 20,
) -> Character:
    return Character(
        name=name,
        race=race,
        char_class=char_class,
        hp=hp,
        max_hp=max_hp,
    )


def _make_state(
    location: str = "The Village square",
    time_of_day: str = "morning",
    quest_log: dict | None = None,
) -> GameState:
    return GameState(
        characters=[_make_character()],
        location=location,
        time_of_day=time_of_day,
        quest_log=quest_log or {},
    )


def _make_cartography() -> CartographyConfig:
    return CartographyConfig(
        world_name="Testworld",
        starting_region="village",
        regions={
            "village": RegionDef(
                name="The Village",
                description="A small farming village.",
                origin="origins",
                adjacent=["forest"],
            ),
            "forest": RegionDef(
                name="The Dark Forest",
                description="Dense, shadowy woods.",
                origin="origins",
                adjacent=["village"],
            ),
        },
        routes=[
            RouteDef(
                from_id="village",
                to_id="forest",
                name="Forest Path",
                distance=TravelDistance.SHORT,
                danger=DangerLevel.MODERATE,
                description="A winding trail.",
            ),
        ],
    )


def _make_pack(cartography: CartographyConfig | None = None) -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test_pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        cartography=cartography,
    )


def _make_orchestrator(state=None, pack=None):
    from sidequest.orchestrator import Orchestrator

    return Orchestrator(
        state=state or _make_state(),
        genre_pack=pack,
    )


# ===========================================================================
# AC1: World state agent receives formatted game state context in every call
# ===========================================================================


class TestBgStateUpdateIncludesGameState:
    """_bg_state_update must send formatted game state context to the agent."""

    @pytest.mark.asyncio
    async def test_send_includes_world_state_context(self):
        """The prompt sent to world_state agent must contain formatted state."""
        state = _make_state(location="The Tavern", time_of_day="evening")
        orch = _make_orchestrator(state=state, pack=_make_pack())

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{"op": "replace", "path": "/location", "value": "The Tavern"}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I enter the tavern", "You push open the door.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "Location: The Tavern" in sent_prompt, (
            f"Formatted state context not found in prompt sent to world_state agent. "
            f"Got: {sent_prompt[:200]}"
        )

    @pytest.mark.asyncio
    async def test_send_includes_time_of_day(self):
        """The prompt must contain the current time of day from game state."""
        state = _make_state(time_of_day="midnight")
        orch = _make_orchestrator(state=state, pack=_make_pack())

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I rest", "You settle in.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "Time: midnight" in sent_prompt

    @pytest.mark.asyncio
    async def test_send_includes_character_info(self):
        """The prompt must contain character details (name, class, HP)."""
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=_make_pack())

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I attack", "You swing your sword.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "Kael" in sent_prompt, "Character name must appear in context"
        assert "Fighter" in sent_prompt, "Character class must appear in context"


# ===========================================================================
# AC2: Context includes location, characters, inventory, quest log, atmosphere
# ===========================================================================


class TestBgStateUpdateContextCompleteness:
    """The context sent must include all relevant state sections."""

    @pytest.mark.asyncio
    async def test_quest_log_included_when_present(self):
        """Quest log entries must appear in the context."""
        state = _make_state(quest_log={"Find the lost sword": "active"})
        orch = _make_orchestrator(state=state, pack=_make_pack())

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I search the ruins", "You find nothing yet.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "Find the lost sword" in sent_prompt, (
            "Quest log must be included in context"
        )

    @pytest.mark.asyncio
    async def test_world_state_markers_present(self):
        """The formatted context must include world_state boundary markers."""
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=_make_pack())

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I look around", "You see the village.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "<!-- START: world_state -->" in sent_prompt, (
            "Formatted context must include world_state boundary markers"
        )

    @pytest.mark.asyncio
    async def test_player_action_still_included(self):
        """The original player action must still be in the prompt (no regression)."""
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=_make_pack())

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I cast fireball", "Flames erupt.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "I cast fireball" in sent_prompt

    @pytest.mark.asyncio
    async def test_narrator_response_still_included(self):
        """The narrator response must still be in the prompt (no regression)."""
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=_make_pack())

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I wave", "The innkeeper waves back.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "The innkeeper waves back." in sent_prompt


# ===========================================================================
# AC3: Cartography context included when genre pack has cartography config
# ===========================================================================


class TestBgStateUpdateCartography:
    """Cartography context must be appended when genre pack has cartography."""

    @pytest.mark.asyncio
    async def test_cartography_included_when_configured(self):
        """When genre pack has cartography, it must appear in the prompt."""
        carto = _make_cartography()
        pack = _make_pack(cartography=carto)
        state = _make_state()
        state.current_region = "village"
        state.discovered_regions = ["village"]
        state.discovered_routes = []
        orch = _make_orchestrator(state=state, pack=pack)

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I walk north", "You head toward the forest.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "<!-- START: cartography -->" in sent_prompt, (
            "Cartography context must be included when genre pack has cartography"
        )

    @pytest.mark.asyncio
    async def test_cartography_omitted_when_no_config(self):
        """When genre pack has no cartography, no cartography markers should appear."""
        pack = _make_pack(cartography=None)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I walk north", "You keep walking.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "<!-- START: cartography -->" not in sent_prompt

    @pytest.mark.asyncio
    async def test_cartography_omitted_when_no_genre_pack(self):
        """When orchestrator has no genre pack at all, no crash and no cartography."""
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=None)

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I walk north", "You keep walking.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "<!-- START: cartography -->" not in sent_prompt


# ===========================================================================
# AC4: Tests verify context is formatted and passed to agent session
# ===========================================================================


class TestBgStateUpdateUsesFormatFunction:
    """_bg_state_update must use format_world_state_context, not ad-hoc formatting."""

    @pytest.mark.asyncio
    async def test_uses_format_world_state_context_output(self):
        """The prompt must contain the exact output of format_world_state_context."""
        state = _make_state(location="Castle Entrance", time_of_day="dusk")
        orch = _make_orchestrator(state=state, pack=_make_pack())

        expected_context = format_world_state_context(state)

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I approach the castle", "The gates loom above.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert expected_context in sent_prompt, (
            f"The prompt must contain the exact output of format_world_state_context. "
            f"Expected substring:\n{expected_context[:100]}...\n"
            f"Got:\n{sent_prompt[:200]}..."
        )


# ===========================================================================
# AC5: No regression in existing state update behavior
# ===========================================================================


class TestBgStateUpdateNoRegression:
    """Existing behavior (patch application, trope tick, session stats) must survive."""

    @pytest.mark.asyncio
    async def test_apply_state_update_still_called(self):
        """_apply_state_update must still be called with the agent response."""
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=_make_pack())

        mock_session = AsyncMock()
        agent_response = '{"op": "replace", "path": "/location", "value": "Forest"}'
        mock_session.send = AsyncMock(return_value=agent_response)
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        with patch.object(orch.state_processor, "_apply_state_update", return_value=True) as mock_apply:
            await orch._bg_state_update("I walk to forest", "You enter the woods.")
            mock_apply.assert_called_once_with(agent_response)

    @pytest.mark.asyncio
    async def test_turn_count_incremented(self):
        """Turn count must still be incremented after state update."""
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=_make_pack())
        initial_turns = orch.turn_count

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I rest", "You rest by the fire.")

        assert orch.turn_count == initial_turns + 1

    @pytest.mark.asyncio
    async def test_json_patch_instruction_still_present(self):
        """The prompt must still instruct the agent to output a JSON patch."""
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=_make_pack())

        mock_session = AsyncMock()
        mock_session.send = AsyncMock(return_value='{}')
        orch.sessions["world_state"] = mock_session
        orch.state_processor.sessions["world_state"] = mock_session

        await orch._bg_state_update("I look around", "You see the village.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "JSON" in sent_prompt, (
            "Prompt must still instruct agent to output JSON patch"
        )
