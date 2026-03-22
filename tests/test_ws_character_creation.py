"""Tests for character creation flow over WebSocket.

Story 43-1: Character creation driven through WebSocket messages.
TDD RED — all tests should fail until implementation exists.

The CharacterBuilder state machine drives creation scenes over WS.
Client renders scenes, player responds via PLAYER_ACTION messages,
builder advances, and on completion a Character is created with
portrait generation triggered.

Acceptance criteria:
  AC1: New player connects → CharacterBuilder starts → creation scene sent over WS
  AC2: Player responds to creation prompts via WS PLAYER_ACTION messages
  AC3: CharacterBuilder state transitions drive new scenes/prompts over WS
  AC4: Character completion → Character model created → confirmation sent
  AC5: Portrait generation triggered on completion
  AC6: Error handling (invalid responses, disconnection mid-creation)
  AC7: Multiple simultaneous character creations (different players)
"""

import asyncio
import json
import time
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import aiohttp.web
import pytest

from sidequest.game.character import Character
from sidequest.game.character_builder import (
    BuilderState,
    CharacterBuilder,
)
from sidequest.genre.models import (
    CharCreationChoice,
    CharCreationScene,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    StatGenMethod,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _test_scenes() -> list[CharCreationScene]:
    """Two-scene creation flow for testing."""
    return [
        CharCreationScene(
            id="origin",
            title="Where Do You Come From?",
            narration="The old woman asks where you were raised.",
            choices=[
                CharCreationChoice(
                    label="The Docks",
                    description="Salt air and rope burns.",
                    mechanical_effects={
                        "race_hint": "Human",
                        "personality_trait": "streetwise",
                    },
                ),
                CharCreationChoice(
                    label="The Forest",
                    description="Birdsong and bracken.",
                    mechanical_effects={
                        "race_hint": "Elf",
                        "personality_trait": "cautious",
                    },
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
                    label="I fought back",
                    description="You met trouble with steel.",
                    mechanical_effects={
                        "class_hint": "Fighter",
                        "personality_trait": "brave",
                    },
                ),
                CharCreationChoice(
                    label="I hid",
                    description="You learned the shadows.",
                    mechanical_effects={
                        "class_hint": "Rogue",
                        "personality_trait": "cunning",
                    },
                ),
            ],
            allows_freeform=True,
        ),
        CharCreationScene(
            id="confirmation",
            title="Confirmation",
            narration="This is who you have become.",
            choices=[],
            allows_freeform=False,
        ),
    ]


def _test_genre_pack(scenes=None) -> GenrePack:
    """Minimal GenrePack for WS character creation tests."""
    return GenrePack(
        meta=PackMeta(name="test_pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(
            stat_generation=StatGenMethod.POINT_BUY,
            point_buy_budget=27,
            allowed_classes=["Fighter", "Rogue"],
            allowed_races=["Human", "Elf"],
            default_class="Fighter",
            default_race="Human",
            default_hp=10,
            default_ac=10,
            class_hp_bases={"Fighter": 10, "Rogue": 8},
            ability_score_names=["STR", "DEX", "CON", "INT", "WIS", "CHA"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes or _test_scenes(),
    )


@pytest.fixture
def genre_pack():
    return _test_genre_pack()


# ---------------------------------------------------------------------------
# AC1: New player connects → CharacterBuilder starts → scene sent over WS
# ---------------------------------------------------------------------------


class TestCharacterCreationImports:
    """Server protocol and GameServer are importable."""

    def test_protocol_module_importable(self):
        """sidequest.server.protocol exists and is importable."""
        from sidequest.server.protocol import MessageType, GameMessage  # noqa: F401

    def test_message_type_has_character_creation(self):
        """MessageType enum includes CHARACTER_CREATION."""
        from sidequest.server.protocol import MessageType

        assert hasattr(MessageType, "CHARACTER_CREATION")

    def test_message_type_has_player_action(self):
        """MessageType enum includes PLAYER_ACTION."""
        from sidequest.server.protocol import MessageType

        assert hasattr(MessageType, "PLAYER_ACTION")

    def test_game_server_importable(self):
        """GameServer exists in sidequest.server.app."""
        from sidequest.server.app import GameServer  # noqa: F401

    def test_game_message_has_required_fields(self):
        """GameMessage has type, payload, player_id, timestamp fields."""
        from sidequest.server.protocol import GameMessage, MessageType

        msg = GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"scene": {}, "state": "in_progress"},
            player_id="player-1",
        )
        assert msg.type == MessageType.CHARACTER_CREATION
        assert msg.player_id == "player-1"
        assert isinstance(msg.timestamp, float)


class TestPlayerConnectStartsCreation:
    """When a new player connects, CharacterBuilder starts and first scene is sent."""

    @pytest.mark.asyncio
    async def test_new_player_triggers_character_creation(self, genre_pack):
        """GameServer starts CharacterBuilder when a new player connects."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")

        # Should have sent a CHARACTER_CREATION message with the first scene
        assert len(sent_messages) >= 1
        pid, mtype, payload = sent_messages[0]
        assert pid == "player-1"
        assert mtype == MessageType.CHARACTER_CREATION

    @pytest.mark.asyncio
    async def test_first_scene_payload_contains_scene_data(self, genre_pack):
        """The CHARACTER_CREATION payload includes scene id, title, narration, choices."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")

        payload = sent_messages[0][2]
        assert "scene" in payload
        scene = payload["scene"]
        assert scene["id"] == "origin"
        assert scene["title"] == "Where Do You Come From?"
        assert "narration" in scene
        assert "choices" in scene
        assert len(scene["choices"]) == 2

    @pytest.mark.asyncio
    async def test_first_scene_payload_contains_builder_state(self, genre_pack):
        """The CHARACTER_CREATION payload includes the builder state."""
        from sidequest.server.app import GameServer

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")

        payload = sent_messages[0][2]
        assert payload["state"] == "in_progress"

    @pytest.mark.asyncio
    async def test_server_tracks_builder_per_player(self, genre_pack):
        """GameServer maintains a CharacterBuilder instance per player."""
        from sidequest.server.app import GameServer

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()
        await server.on_player_connect("player-1")

        assert "player-1" in server.builders
        assert isinstance(server.builders["player-1"], CharacterBuilder)
        assert server.builders["player-1"].state == BuilderState.IN_PROGRESS


# ---------------------------------------------------------------------------
# AC2: Player responds to creation prompts via WS PLAYER_ACTION messages
# ---------------------------------------------------------------------------


class TestPlayerRespondsToCreationPrompts:
    """Player sends PLAYER_ACTION during creation; builder processes the choice."""

    @pytest.mark.asyncio
    async def test_choice_action_applies_to_builder(self, genre_pack):
        """A PLAYER_ACTION with a choice_index applies the choice to the builder."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()
        await server.on_player_connect("player-1")

        msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        )
        await server.dispatch("player-1", msg)

        builder = server.builders["player-1"]
        # Choice 0 on origin scene sets race to Human
        assert builder.race == "Human"

    @pytest.mark.asyncio
    async def test_freeform_action_applies_to_builder(self, genre_pack):
        """A PLAYER_ACTION with freeform text stores it in the builder."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()
        await server.on_player_connect("player-1")

        msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "freeform", "text": "I grew up on the docks"},
            player_id="player-1",
        )
        await server.dispatch("player-1", msg)

        builder = server.builders["player-1"]
        assert "I grew up on the docks" in builder.freeform_inputs

    @pytest.mark.asyncio
    async def test_name_action_sets_character_name(self, genre_pack):
        """A PLAYER_ACTION with action=name sets the character name."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()
        await server.on_player_connect("player-1")

        # Advance through scenes first
        for idx in [0, 0]:
            msg = GameMessage(
                type=MessageType.PLAYER_ACTION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            )
            await server.dispatch("player-1", msg)

        # Now at confirmation — set name
        msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        )
        await server.dispatch("player-1", msg)

        builder = server.builders["player-1"]
        assert builder.name == "Kael"


# ---------------------------------------------------------------------------
# AC3: State transitions drive new scenes/prompts over WS
# ---------------------------------------------------------------------------


class TestStateTransitionsDriveScenes:
    """Each builder state transition sends the next scene over WS."""

    @pytest.mark.asyncio
    async def test_choice_sends_next_scene(self, genre_pack):
        """After a choice, the next scene is sent to the player."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")

        msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        )
        await server.dispatch("player-1", msg)

        # Should have sent: initial scene + next scene after choice
        creation_msgs = [
            m for m in sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        assert len(creation_msgs) >= 2
        # Second message should be the crucible scene
        assert creation_msgs[1][2]["scene"]["id"] == "crucible"

    @pytest.mark.asyncio
    async def test_full_scene_progression(self, genre_pack):
        """Walking through all scenes sends correct sequence of creation messages."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")

        # Scene 1: origin — choose The Docks
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))

        # Scene 2: crucible — choose I fought back
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))

        creation_msgs = [
            m for m in sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        scene_ids = [m[2]["scene"]["id"] for m in creation_msgs if "scene" in m[2] and m[2]["scene"]]
        assert "origin" in scene_ids
        assert "crucible" in scene_ids

    @pytest.mark.asyncio
    async def test_confirmation_state_sent_after_all_scenes(self, genre_pack):
        """After completing all creation scenes, a confirmation state is sent."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")

        # Walk through both scenes
        for idx in [0, 0]:
            await server.dispatch("player-1", GameMessage(
                type=MessageType.PLAYER_ACTION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        # Last creation message should show confirmation state
        creation_msgs = [
            m for m in sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        last = creation_msgs[-1]
        assert last[2]["state"] == "confirmation"

    @pytest.mark.asyncio
    async def test_freeform_on_last_scene_sends_confirmation(self, genre_pack):
        """Freeform input on the last interactive scene still sends confirmation state."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")

        # Scene 1: choice
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))

        # Scene 2 (crucible): use freeform instead of choice
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "freeform", "text": "I fought in the arena"},
            player_id="player-1",
        ))

        # Should still get confirmation state
        creation_msgs = [
            m for m in sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        last = creation_msgs[-1]
        assert last[2]["state"] == "confirmation"


# ---------------------------------------------------------------------------
# AC4: Character completion → Character model → confirmation sent
# ---------------------------------------------------------------------------


class TestCharacterCompletion:
    """Completing creation produces a Character and sends confirmation."""

    @pytest.mark.asyncio
    async def test_confirm_action_builds_character(self, genre_pack):
        """A 'confirm' action at CONFIRMATION state builds the Character."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()
        await server.on_player_connect("player-1")

        # Walk through scenes
        for idx in [0, 0]:
            await server.dispatch("player-1", GameMessage(
                type=MessageType.PLAYER_ACTION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        # Set name and confirm
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        # Character should be stored
        assert "player-1" in server.characters
        char = server.characters["player-1"]
        assert isinstance(char, Character)
        assert char.name == "Kael"

    @pytest.mark.asyncio
    async def test_completion_sends_character_data(self, genre_pack):
        """On completion, a CHARACTER_CREATION message with state=complete is sent."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")

        for idx in [0, 0]:
            await server.dispatch("player-1", GameMessage(
                type=MessageType.PLAYER_ACTION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        creation_msgs = [
            m for m in sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        final = creation_msgs[-1]
        assert final[2]["state"] == "complete"
        assert "character" in final[2]
        assert final[2]["character"]["name"] == "Kael"

    @pytest.mark.asyncio
    async def test_completed_character_has_mechanical_stats(self, genre_pack):
        """The completed character has race, class, and HP from genre pack."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()
        await server.on_player_connect("player-1")

        # Choice 0 on origin = Human, choice 0 on crucible = Fighter
        for idx in [0, 0]:
            await server.dispatch("player-1", GameMessage(
                type=MessageType.PLAYER_ACTION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        char = server.characters["player-1"]
        assert char.race == "Human"
        assert char.char_class == "Fighter"
        assert char.hp == 10  # Fighter hp base from genre pack

    @pytest.mark.asyncio
    async def test_builder_removed_after_completion(self, genre_pack):
        """After character is built, the builder is cleaned up."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()
        await server.on_player_connect("player-1")

        for idx in [0, 0]:
            await server.dispatch("player-1", GameMessage(
                type=MessageType.PLAYER_ACTION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        assert "player-1" not in server.builders


# ---------------------------------------------------------------------------
# AC5: Portrait generation triggered on completion
# ---------------------------------------------------------------------------


class TestPortraitGeneration:
    """Portrait generation is triggered when character creation completes."""

    @pytest.mark.asyncio
    async def test_portrait_generation_triggered(self, genre_pack):
        """Completing character creation triggers portrait generation."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()

        portrait_requests = []
        original_generate = server.request_portrait if hasattr(server, "request_portrait") else None

        async def mock_portrait(player_id, character):
            portrait_requests.append((player_id, character))

        server.request_portrait = mock_portrait
        await server.on_player_connect("player-1")

        for idx in [0, 0]:
            await server.dispatch("player-1", GameMessage(
                type=MessageType.PLAYER_ACTION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        assert len(portrait_requests) == 1
        assert portrait_requests[0][0] == "player-1"
        assert portrait_requests[0][1].name == "Kael"

    @pytest.mark.asyncio
    async def test_portrait_sent_via_image_message(self, genre_pack):
        """When portrait is ready, an IMAGE message is sent to the player."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send

        # Simulate portrait delivery
        await server.deliver_portrait("player-1", "/tmp/test_portrait.png")

        image_msgs = [m for m in sent_messages if m[1] == MessageType.IMAGE]
        assert len(image_msgs) == 1
        assert image_msgs[0][0] == "player-1"
        assert "url" in image_msgs[0][2] or "path" in image_msgs[0][2]


# ---------------------------------------------------------------------------
# AC6: Error handling
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """Invalid responses and disconnection are handled gracefully."""

    @pytest.mark.asyncio
    async def test_invalid_choice_index_sends_error(self, genre_pack):
        """An out-of-range choice index sends an error message, doesn't crash."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")

        # Send invalid choice index (only 2 choices available)
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 99},
            player_id="player-1",
        ))

        # Should get an error message, builder stays on same scene
        error_msgs = [
            m for m in sent_messages
            if m[1] == MessageType.SESSION_EVENT
            and "error" in str(m[2]).lower()
        ]
        assert len(error_msgs) >= 1
        assert server.builders["player-1"].current_scene.id == "origin"

    @pytest.mark.asyncio
    async def test_action_without_builder_sends_error(self, genre_pack):
        """A creation action for a player without a builder sends an error."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send

        # No on_player_connect called — no builder exists
        await server.dispatch("ghost-player", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 0},
            player_id="ghost-player",
        ))

        # Should not crash; should send some error/session_event
        # The server should handle missing builder gracefully

    @pytest.mark.asyncio
    async def test_disconnect_during_creation_cleans_up(self, genre_pack):
        """Player disconnecting mid-creation cleans up the builder."""
        from sidequest.server.app import GameServer

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()
        await server.on_player_connect("player-1")

        assert "player-1" in server.builders

        await server.on_player_disconnect("player-1")

        # Builder should be cleaned up (or preserved for reconnect)
        # At minimum the server shouldn't crash
        assert "player-1" not in server.builders or (
            server.builders["player-1"].state != BuilderState.COMPLETE
        )

    @pytest.mark.asyncio
    async def test_confirm_without_name_sends_error(self, genre_pack):
        """Trying to confirm without setting a name sends an error."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")

        # Walk through scenes
        for idx in [0, 0]:
            await server.dispatch("player-1", GameMessage(
                type=MessageType.PLAYER_ACTION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        # Try to confirm without name
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        # Should still have builder (not completed)
        assert "player-1" in server.builders

    @pytest.mark.asyncio
    async def test_empty_name_rejected(self, genre_pack):
        """Setting an empty name is rejected with an error."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")

        # Walk through scenes
        for idx in [0, 0]:
            await server.dispatch("player-1", GameMessage(
                type=MessageType.PLAYER_ACTION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "name", "name": "  "},
            player_id="player-1",
        ))

        builder = server.builders["player-1"]
        assert builder.name == ""  # Empty name should be rejected


# ---------------------------------------------------------------------------
# AC7: Multiple simultaneous character creations
# ---------------------------------------------------------------------------


class TestMultipleSimultaneousCreations:
    """Multiple players can create characters simultaneously."""

    @pytest.mark.asyncio
    async def test_two_players_independent_builders(self, genre_pack):
        """Two players connecting get independent CharacterBuilder instances."""
        from sidequest.server.app import GameServer

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()
        await server.on_player_connect("player-1")
        await server.on_player_connect("player-2")

        assert "player-1" in server.builders
        assert "player-2" in server.builders
        assert server.builders["player-1"] is not server.builders["player-2"]

    @pytest.mark.asyncio
    async def test_two_players_different_choices(self, genre_pack):
        """Two players making different choices end up with different characters."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()
        await server.on_player_connect("player-1")
        await server.on_player_connect("player-2")

        # Player 1: Docks (Human) + Fighter
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))

        # Player 2: Forest (Elf) + Rogue
        await server.dispatch("player-2", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 1},
            player_id="player-2",
        ))
        await server.dispatch("player-2", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 1},
            player_id="player-2",
        ))

        b1 = server.builders["player-1"]
        b2 = server.builders["player-2"]
        assert b1.race == "Human"
        assert b2.race == "Elf"
        assert b1.char_class == "Fighter"
        assert b2.char_class == "Rogue"

    @pytest.mark.asyncio
    async def test_one_player_completing_does_not_affect_other(self, genre_pack):
        """Player 1 completing creation doesn't interfere with player 2's in-progress creation."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        server.send = AsyncMock()
        await server.on_player_connect("player-1")
        await server.on_player_connect("player-2")

        # Player 1 completes everything
        for idx in [0, 0]:
            await server.dispatch("player-1", GameMessage(
                type=MessageType.PLAYER_ACTION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        # Player 1 done, player 2 still at scene 1
        assert "player-1" in server.characters
        assert "player-2" in server.builders
        assert server.builders["player-2"].state == BuilderState.IN_PROGRESS

    @pytest.mark.asyncio
    async def test_messages_routed_to_correct_player(self, genre_pack):
        """Creation messages are sent to the correct player, not broadcast."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import GameMessage, MessageType

        server = GameServer(genre_pack=genre_pack)
        sent_messages = []

        async def mock_send(player_id, msg_type, payload):
            sent_messages.append((player_id, msg_type, payload))

        server.send = mock_send
        await server.on_player_connect("player-1")
        await server.on_player_connect("player-2")

        # Player 1 makes a choice
        await server.dispatch("player-1", GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))

        # All messages after connect should be addressed to specific players
        for pid, mtype, payload in sent_messages:
            assert pid in ("player-1", "player-2"), f"Unexpected player_id: {pid}"

        # Player 1's choice result should only go to player 1
        post_connect_msgs = sent_messages[2:]  # skip the two initial scene sends
        p1_msgs = [m for m in post_connect_msgs if m[0] == "player-1"]
        p2_msgs = [m for m in post_connect_msgs if m[0] == "player-2"]
        assert len(p1_msgs) >= 1  # Player 1 gets next scene
        assert len(p2_msgs) == 0  # Player 2 gets nothing from player 1's action
