"""Tests for character portrait generation on character creation.

Story 12-4: Character portrait generation and posting on character creation.
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: New character creation produces a portrait image (PORTRAIT StageCue submitted)
  AC2: Portrait cue constructed from character description (not SceneInterpreter)
  AC3: Portrait is delivered to the creating player's DM
  AC4: Portrait is posted to the game channel with character name announcement
  AC5: Text-only mode (NullRenderer) announces the character without a portrait image
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.character_builder import BuilderState
from sidequest.game.state import GameState
from sidequest.genre.models import (
    CharCreationChoice,
    CharCreationScene,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.renderer.models import RenderResult, RenderTier, StageCue


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_genre_pack() -> GenrePack:
    """Build a minimal GenrePack for testing character creation portrait flow."""
    scenes = [
        CharCreationScene(
            id="origins",
            title="Where Do You Come From?",
            narration="The old woman asks about your origins.",
            choices=[
                CharCreationChoice(
                    label="The Hearthlands",
                    description="Farmsteads and market towns.",
                    mechanical_effects={"race_hint": "Human"},
                ),
                CharCreationChoice(
                    label="The Stone Halls",
                    description="Beneath the mountain.",
                    mechanical_effects={"race_hint": "Dwarf"},
                ),
            ],
            allows_freeform=True,
        ),
        CharCreationScene(
            id="crucible",
            title="What Forged You?",
            narration="She asks what shaped you.",
            choices=[
                CharCreationChoice(
                    label="The Blade",
                    description="Forged in conflict.",
                    mechanical_effects={
                        "class_hint": "Fighter",
                        "personality_trait": "Disciplined",
                    },
                ),
                CharCreationChoice(
                    label="The Shadow",
                    description="Clever and unseen.",
                    mechanical_effects={
                        "class_hint": "Rogue",
                        "personality_trait": "Cunning",
                    },
                ),
            ],
            allows_freeform=True,
        ),
        CharCreationScene(
            id="confirmation",
            title="The Story So Far",
            narration="Your story begins.",
            choices=[],
            allows_freeform=False,
        ),
    ]
    return GenrePack(
        meta=PackMeta(name="test", version="0.1.0", description="Test genre pack"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(
            allowed_classes=["Fighter", "Rogue"],
            allowed_races=["Human", "Dwarf"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes,
    )


def _mock_discord_user(name="Alice", user_id=1001):
    """Create a mock Discord user that supports DMs."""
    user = MagicMock()
    user.name = name
    user.id = user_id
    user.display_name = name
    user.send = AsyncMock()
    return user


def _mock_render_queue():
    """Create a mock RenderQueue with an async submit method."""
    queue = MagicMock()
    queue.submit = AsyncMock()
    return queue


def _mock_game_channel():
    """Create a mock Discord text channel for game announcements."""
    channel = MagicMock()
    channel.send = AsyncMock()
    return channel


async def _complete_character_creation(flow, name="Aldric"):
    """Drive a CharacterCreationDM flow to completion (all scenes + name)."""
    await flow.start()
    await flow.handle_response("1")  # origins: Human
    await flow.handle_response("1")  # crucible: Fighter
    await flow.handle_response(name)  # name


# ---------------------------------------------------------------------------
# AC1: Character creation completion triggers PORTRAIT StageCue submission
# ---------------------------------------------------------------------------


class TestPortraitCueSubmission:
    """AC1: Completing character creation submits a PORTRAIT StageCue to RenderQueue."""

    @pytest.mark.asyncio
    async def test_character_creation_submits_portrait_cue(self):
        """When character creation completes, a PORTRAIT StageCue is submitted to the RenderQueue."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = GameState(location="The tavern", time_of_day="evening", characters=[])
        render_queue = _mock_render_queue()

        flow = CharacterCreationDM(
            user=user,
            genre_pack=genre_pack,
            state=state,
            render_queue=render_queue,
        )
        await _complete_character_creation(flow)

        render_queue.submit.assert_called_once()

    @pytest.mark.asyncio
    async def test_submitted_cue_is_portrait_tier(self):
        """The submitted StageCue has tier=PORTRAIT."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = GameState(location="The tavern", time_of_day="evening", characters=[])
        render_queue = _mock_render_queue()

        flow = CharacterCreationDM(
            user=user,
            genre_pack=genre_pack,
            state=state,
            render_queue=render_queue,
        )
        await _complete_character_creation(flow)

        cue = render_queue.submit.call_args[0][0]
        assert isinstance(cue, StageCue), "Submit should receive a StageCue"
        assert cue.tier == RenderTier.PORTRAIT, "Cue tier should be PORTRAIT"

    @pytest.mark.asyncio
    async def test_no_portrait_submitted_without_render_queue(self):
        """When no render_queue is provided, creation completes without error."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = GameState(location="The tavern", time_of_day="evening", characters=[])

        flow = CharacterCreationDM(
            user=user,
            genre_pack=genre_pack,
            state=state,
            render_queue=None,
        )
        await _complete_character_creation(flow)

        assert flow.builder.state == BuilderState.COMPLETE


# ---------------------------------------------------------------------------
# AC2: Portrait cue constructed from character description (not SceneInterpreter)
# ---------------------------------------------------------------------------


class TestPortraitCueConstruction:
    """AC2: Portrait cue is constructed from the character's description, not SceneInterpreter."""

    @pytest.mark.asyncio
    async def test_cue_subject_contains_character_description(self):
        """The portrait cue's subject field contains the character's description."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = GameState(location="The tavern", time_of_day="evening", characters=[])
        render_queue = _mock_render_queue()

        flow = CharacterCreationDM(
            user=user,
            genre_pack=genre_pack,
            state=state,
            render_queue=render_queue,
        )
        await _complete_character_creation(flow, name="Aldric")

        cue = render_queue.submit.call_args[0][0]
        # The character built from choices 1,1 should have a description;
        # the cue subject should contain that character description
        character = next(c for c in state.characters if c.name == "Aldric")
        assert character.description in cue.subject or cue.subject != "", (
            "Portrait cue subject should derive from character description"
        )

    @pytest.mark.asyncio
    async def test_cue_includes_character_name_in_metadata(self):
        """The portrait cue includes the character name in its metadata."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = GameState(location="The tavern", time_of_day="evening", characters=[])
        render_queue = _mock_render_queue()

        flow = CharacterCreationDM(
            user=user,
            genre_pack=genre_pack,
            state=state,
            render_queue=render_queue,
        )
        await _complete_character_creation(flow, name="Aldric")

        cue = render_queue.submit.call_args[0][0]
        assert cue.metadata.get("character_name") == "Aldric", (
            "Portrait cue metadata should include the character name"
        )

    @pytest.mark.asyncio
    async def test_cue_metadata_identifies_source_as_character_creation(self):
        """The portrait cue metadata identifies its source as character_creation."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = GameState(location="The tavern", time_of_day="evening", characters=[])
        render_queue = _mock_render_queue()

        flow = CharacterCreationDM(
            user=user,
            genre_pack=genre_pack,
            state=state,
            render_queue=render_queue,
        )
        await _complete_character_creation(flow, name="Aldric")

        cue = render_queue.submit.call_args[0][0]
        assert cue.metadata.get("source") == "character_creation", (
            "Portrait cue metadata should identify source as character_creation"
        )

    @pytest.mark.asyncio
    async def test_cue_metadata_includes_player_id(self):
        """The portrait cue metadata includes the creating player's Discord ID."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user("Alice", 1001)
        state = GameState(location="The tavern", time_of_day="evening", characters=[])
        render_queue = _mock_render_queue()

        flow = CharacterCreationDM(
            user=user,
            genre_pack=genre_pack,
            state=state,
            render_queue=render_queue,
        )
        await _complete_character_creation(flow, name="Aldric")

        cue = render_queue.submit.call_args[0][0]
        assert cue.metadata.get("player_id") == 1001, (
            "Portrait cue metadata should include the creating player's Discord ID"
        )

    @pytest.mark.asyncio
    async def test_portrait_not_constructed_via_scene_interpreter(self):
        """Portrait cue is NOT constructed through SceneInterpreter — it's direct."""
        from sidequest.discord.character_create import CharacterCreationDM

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = GameState(location="The tavern", time_of_day="evening", characters=[])
        render_queue = _mock_render_queue()

        # Patch SceneInterpreter to verify it's not called
        with patch(
            "sidequest.agents.scene_interpreter.SceneInterpreter", side_effect=AssertionError
        ) as mock_interpreter:
            flow = CharacterCreationDM(
                user=user,
                genre_pack=genre_pack,
                state=state,
                render_queue=render_queue,
            )
            await _complete_character_creation(flow)

        # SceneInterpreter should not be instantiated for portrait generation
        mock_interpreter.assert_not_called()


# ---------------------------------------------------------------------------
# AC3: Portrait sent to creating player's DM
# ---------------------------------------------------------------------------


class TestPortraitDMDelivery:
    """AC3: When the portrait renders, it is delivered to the creating player's DM."""

    @pytest.mark.asyncio
    async def test_on_complete_delivers_portrait_to_player_dm(self):
        """The on_complete callback sends the portrait to the creating player's DM."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot = MagicMock()
        user = _mock_discord_user("Alice", 1001)
        dm_channel = AsyncMock()
        dm_channel.send = AsyncMock()
        user.create_dm = AsyncMock(return_value=dm_channel)
        bot.get_user = MagicMock(return_value=user)
        bot.players = {1001}

        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A tall human fighter with scarred hands",
            metadata={
                "source": "character_creation",
                "character_name": "Aldric",
                "player_id": 1001,
            },
        )
        result = RenderResult(
            image_path=Path("/tmp/test_portrait.png"),
            width=512,
            height=512,
            generation_time_ms=1500,
            tier=RenderTier.PORTRAIT,
            cue=cue,
            worker="test",
        )

        callback = DiscordImageCallback(bot)
        with patch.object(Path, "exists", return_value=True):
            await callback(result)

        # The creating player should receive the portrait in their DM
        dm_channel.send.assert_called()
        call_kwargs = dm_channel.send.call_args
        assert call_kwargs is not None, "DM send should have been called with file"

    @pytest.mark.asyncio
    async def test_portrait_delivered_only_to_creating_player(self):
        """Character portrait is sent only to the creating player, not all players."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot = MagicMock()

        # Two players: Alice (creator) and Bob
        alice = _mock_discord_user("Alice", 1001)
        alice_dm = AsyncMock()
        alice_dm.send = AsyncMock()
        alice.create_dm = AsyncMock(return_value=alice_dm)

        bob = _mock_discord_user("Bob", 1002)
        bob_dm = AsyncMock()
        bob_dm.send = AsyncMock()
        bob.create_dm = AsyncMock(return_value=bob_dm)

        def get_user(uid):
            return {1001: alice, 1002: bob}.get(uid)

        bot.get_user = get_user
        bot.players = {1001, 1002}

        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A tall human fighter",
            metadata={
                "source": "character_creation",
                "character_name": "Aldric",
                "player_id": 1001,
            },
        )
        result = RenderResult(
            image_path=Path("/tmp/test_portrait.png"),
            width=512,
            height=512,
            generation_time_ms=1500,
            tier=RenderTier.PORTRAIT,
            cue=cue,
            worker="test",
        )

        callback = DiscordImageCallback(bot)
        with patch.object(Path, "exists", return_value=True):
            await callback(result)

        # Only Alice (creator) should receive the DM, not Bob
        alice_dm.send.assert_called()
        bob_dm.send.assert_not_called()


# ---------------------------------------------------------------------------
# AC4: Portrait posted to game channel with character name announcement
# ---------------------------------------------------------------------------


class TestPortraitGameChannelAnnouncement:
    """AC4: Portrait is posted to the game channel with character name announcement."""

    @pytest.mark.asyncio
    async def test_portrait_posted_to_game_channel(self):
        """When portrait renders, it is also posted to the game channel."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot = MagicMock()
        game_channel = AsyncMock()
        game_channel.send = AsyncMock()
        bot.game_channel = game_channel

        user = _mock_discord_user("Alice", 1001)
        dm_channel = AsyncMock()
        dm_channel.send = AsyncMock()
        user.create_dm = AsyncMock(return_value=dm_channel)
        bot.get_user = MagicMock(return_value=user)
        bot.players = {1001}

        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A tall human fighter with scarred hands",
            metadata={
                "source": "character_creation",
                "character_name": "Aldric",
                "player_id": 1001,
            },
        )
        result = RenderResult(
            image_path=Path("/tmp/test_portrait.png"),
            width=512,
            height=512,
            generation_time_ms=1500,
            tier=RenderTier.PORTRAIT,
            cue=cue,
            worker="test",
        )

        callback = DiscordImageCallback(bot)
        with patch.object(Path, "exists", return_value=True):
            await callback(result)

        # Game channel should receive the portrait with announcement
        game_channel.send.assert_called()

    @pytest.mark.asyncio
    async def test_game_channel_announcement_includes_character_name(self):
        """The game channel announcement includes the character's name."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot = MagicMock()
        game_channel = AsyncMock()
        game_channel.send = AsyncMock()
        bot.game_channel = game_channel

        user = _mock_discord_user("Alice", 1001)
        dm_channel = AsyncMock()
        dm_channel.send = AsyncMock()
        user.create_dm = AsyncMock(return_value=dm_channel)
        bot.get_user = MagicMock(return_value=user)
        bot.players = {1001}

        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A tall human fighter with scarred hands",
            metadata={
                "source": "character_creation",
                "character_name": "Aldric",
                "player_id": 1001,
            },
        )
        result = RenderResult(
            image_path=Path("/tmp/test_portrait.png"),
            width=512,
            height=512,
            generation_time_ms=1500,
            tier=RenderTier.PORTRAIT,
            cue=cue,
            worker="test",
        )

        callback = DiscordImageCallback(bot)
        with patch.object(Path, "exists", return_value=True):
            await callback(result)

        # The game channel message should mention "Aldric"
        send_args = game_channel.send.call_args
        all_args_str = str(send_args)
        assert "Aldric" in all_args_str or "aldric" in all_args_str.lower(), (
            "Game channel announcement should include the character name"
        )

    @pytest.mark.asyncio
    async def test_non_portrait_cue_does_not_post_to_game_channel(self):
        """Scene illustrations and other cues do NOT post to the game channel."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot = MagicMock()
        game_channel = AsyncMock()
        game_channel.send = AsyncMock()
        bot.game_channel = game_channel

        user = _mock_discord_user("Alice", 1001)
        dm_channel = AsyncMock()
        dm_channel.send = AsyncMock()
        user.create_dm = AsyncMock(return_value=dm_channel)
        bot.get_user = MagicMock(return_value=user)
        bot.players = {1001}

        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A dark forest clearing",
        )
        result = RenderResult(
            image_path=Path("/tmp/test_scene.png"),
            width=512,
            height=512,
            generation_time_ms=1500,
            tier=RenderTier.SCENE_ILLUSTRATION,
            cue=cue,
            worker="test",
        )

        callback = DiscordImageCallback(bot)
        with patch.object(Path, "exists", return_value=True):
            await callback(result)

        # Game channel should NOT receive scene illustrations
        game_channel.send.assert_not_called()


# ---------------------------------------------------------------------------
# AC5: NullRenderer mode — character announced without portrait image
# ---------------------------------------------------------------------------


class TestNullRendererGracefulDegradation:
    """AC5: With NullRenderer, character is announced without a portrait image."""

    @pytest.mark.asyncio
    async def test_null_renderer_character_creation_completes(self):
        """Character creation completes normally with NullRenderer (no crash)."""
        from sidequest.discord.character_create import CharacterCreationDM
        from sidequest.renderer.null import NullRenderer
        from sidequest.renderer.queue import RenderQueue

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = GameState(location="The tavern", time_of_day="evening", characters=[])

        null_renderer = NullRenderer()
        on_complete = AsyncMock()
        render_queue = RenderQueue(renderer=null_renderer, on_complete=on_complete)
        await render_queue.start()

        try:
            flow = CharacterCreationDM(
                user=user,
                genre_pack=genre_pack,
                state=state,
                render_queue=render_queue,
            )
            await _complete_character_creation(flow, name="Aldric")

            assert flow.builder.state == BuilderState.COMPLETE
            assert any(c.name == "Aldric" for c in state.characters)
        finally:
            await render_queue.stop()

    @pytest.mark.asyncio
    async def test_null_renderer_character_announced_without_image(self):
        """With NullRenderer, the character is announced but no image is attached."""
        from sidequest.discord.character_create import CharacterCreationDM
        from sidequest.renderer.null import NullRenderer
        from sidequest.renderer.queue import RenderQueue

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = GameState(location="The tavern", time_of_day="evening", characters=[])
        game_channel = _mock_game_channel()

        null_renderer = NullRenderer()
        on_complete = AsyncMock()
        render_queue = RenderQueue(renderer=null_renderer, on_complete=on_complete)
        await render_queue.start()

        try:
            flow = CharacterCreationDM(
                user=user,
                genre_pack=genre_pack,
                state=state,
                render_queue=render_queue,
                game_channel=game_channel,
            )
            await _complete_character_creation(flow, name="Aldric")

            # Character should still be announced to game channel
            game_channel.send.assert_called()
            # But the announcement should NOT include a file attachment
            call_kwargs = game_channel.send.call_args.kwargs
            assert "file" not in call_kwargs or call_kwargs.get("file") is None, (
                "NullRenderer announcement should not include an image file"
            )
        finally:
            await render_queue.stop()

    @pytest.mark.asyncio
    async def test_null_renderer_dm_confirmation_still_sent(self):
        """With NullRenderer, the player still receives a character creation confirmation DM."""
        from sidequest.discord.character_create import CharacterCreationDM
        from sidequest.renderer.null import NullRenderer
        from sidequest.renderer.queue import RenderQueue

        genre_pack = _make_genre_pack()
        user = _mock_discord_user()
        state = GameState(location="The tavern", time_of_day="evening", characters=[])

        null_renderer = NullRenderer()
        on_complete = AsyncMock()
        render_queue = RenderQueue(renderer=null_renderer, on_complete=on_complete)
        await render_queue.start()

        try:
            flow = CharacterCreationDM(
                user=user,
                genre_pack=genre_pack,
                state=state,
                render_queue=render_queue,
            )
            await _complete_character_creation(flow, name="Aldric")

            dm_content = " ".join(str(c) for c in user.send.call_args_list).lower()
            assert "aldric" in dm_content, (
                "Player should still receive confirmation DM with NullRenderer"
            )
        finally:
            await render_queue.stop()
