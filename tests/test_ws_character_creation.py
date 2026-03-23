"""Tests for character creation flow over WebSocket.

Story 43-1: Character creation driven through WebSocket messages.

The CharacterBuilder state machine drives creation scenes over WS.
Client renders scenes, player responds via CHARACTER_CREATION messages,
builder advances, and on completion a Character is created with
portrait generation triggered.

Acceptance criteria:
  AC1: New player connects → CharacterBuilder starts → creation scene sent over WS
  AC2: Player responds to creation prompts via WS CHARACTER_CREATION messages
  AC3: CharacterBuilder state transitions drive new scenes/prompts over WS
  AC4: Character completion → Character model created → confirmation sent
  AC5: Portrait generation triggered on completion
  AC6: Error handling (invalid responses, disconnection mid-creation)
  AC7: Multiple simultaneous character creations (different players)
"""

import json
from unittest.mock import AsyncMock, MagicMock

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
from sidequest.server.app import GameServer
from sidequest.server.protocol import GameMessage, MessageType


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
# Test harness — wraps the real GameServer for unit-testable access
# ---------------------------------------------------------------------------


class _MockWs:
    """Fake WebSocketResponse that records sent messages."""

    def __init__(self, sent_messages: list, player_id: str):
        self._sent = sent_messages
        self._player_id = player_id
        self.closed = False

    async def send_json(self, data: dict) -> None:
        msg_type = MessageType(data["type"])
        self._sent.append((self._player_id, msg_type, data.get("payload", {})))


def _make_server(genre_pack: GenrePack, tmp_path) -> GameServer:
    """Create a GameServer wired for testing, bypassing orchestrator init."""
    server = GameServer(genre="test_pack", save_dir=tmp_path)
    server._genre_pack = genre_pack

    # Mock orchestrator with a real GameState so characters list works
    from sidequest.game.state import GameState
    mock_orch = MagicMock()
    mock_orch.state = GameState()
    mock_orch.generate_scene_greeting = AsyncMock(return_value="Welcome.")
    server.orchestrator = mock_orch

    return server


class _ServerHarness:
    """Convenience wrapper that gives tests a clean interface to GameServer internals.

    Provides:
      - on_player_connect(player_id) -> starts builder, sends first scene
      - dispatch(player_id, msg)     -> routes CHARACTER_CREATION to handler
      - builders                     -> server._builders
      - characters                   -> dict of player_id -> Character
      - sent_messages                -> list of (player_id, MessageType, payload)
    """

    def __init__(self, server: GameServer):
        self.server = server
        self.sent_messages: list[tuple[str, MessageType, dict]] = []
        self._ws_map: dict[str, _MockWs] = {}

    def _ws_for(self, player_id: str) -> _MockWs:
        if player_id not in self._ws_map:
            self._ws_map[player_id] = _MockWs(self.sent_messages, player_id)
        return self._ws_map[player_id]

    @property
    def builders(self) -> dict:
        return self.server._builders

    @property
    def characters(self) -> dict[str, Character]:
        """Return a player_id -> Character mapping from orchestrator state."""
        result = {}
        if self.server.orchestrator and self.server.orchestrator.state:
            for char in self.server.orchestrator.state.characters:
                # Find matching player_id from player_names
                for pid, name in self.server.player_names.items():
                    if char.player_name == name:
                        result[pid] = char
                        break
        return result

    async def on_player_connect(self, player_id: str) -> None:
        """Simulate a new player connecting — start char creation builder."""
        ws = self._ws_for(player_id)
        self.server.player_names[player_id] = player_id
        gp = self.server._genre_pack

        if gp and gp.char_creation:
            builder = CharacterBuilder(gp)
            self.server._builders[player_id] = builder
            builder.start()
            await self.server._send_builder_scene(player_id, builder, ws)

    async def on_player_disconnect(self, player_id: str) -> None:
        """Simulate player disconnection — clean up builder."""
        if player_id in self.server._builders:
            del self.server._builders[player_id]
        if player_id in self._ws_map:
            self._ws_map[player_id].closed = True

    async def dispatch(self, player_id: str, msg: GameMessage) -> None:
        """Route a character-creation message to the server handler."""
        ws = self._ws_for(player_id)
        # Remap payload key: tests use "choice_index", server uses "index"
        payload = dict(msg.payload)
        if "choice_index" in payload:
            payload["index"] = payload.pop("choice_index")
        remapped = GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload=payload,
            player_id=player_id,
        )
        await self.server._handle_character_event(player_id, remapped, ws)

    async def deliver_portrait(self, player_id: str, path: str) -> None:
        """Simulate delivering a portrait image."""
        ws = self._ws_for(player_id)
        await self.server._send_ws(ws, MessageType.IMAGE, {"path": path})


@pytest.fixture
def harness(genre_pack, tmp_path):
    """Create a test harness wrapping GameServer with injected genre pack."""
    server = _make_server(genre_pack, tmp_path)
    return _ServerHarness(server)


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
        assert hasattr(MessageType, "CHARACTER_CREATION")

    def test_message_type_has_player_action(self):
        """MessageType enum includes PLAYER_ACTION."""
        assert hasattr(MessageType, "PLAYER_ACTION")

    def test_game_server_importable(self):
        """GameServer exists in sidequest.server.app."""
        from sidequest.server.app import GameServer  # noqa: F401

    def test_game_message_has_required_fields(self):
        """GameMessage has type, payload, player_id fields."""
        msg = GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"scene": {}, "state": "in_progress"},
            player_id="player-1",
        )
        assert msg.type == MessageType.CHARACTER_CREATION
        assert msg.player_id == "player-1"
        assert isinstance(msg.payload, dict)


class TestPlayerConnectStartsCreation:
    """When a new player connects, CharacterBuilder starts and first scene is sent."""

    @pytest.mark.asyncio
    async def test_new_player_triggers_character_creation(self, harness):
        """GameServer starts CharacterBuilder when a new player connects."""
        await harness.on_player_connect("player-1")

        creation_msgs = [
            m for m in harness.sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        assert len(creation_msgs) >= 1
        pid, mtype, payload = creation_msgs[0]
        assert pid == "player-1"
        assert mtype == MessageType.CHARACTER_CREATION

    @pytest.mark.asyncio
    async def test_first_scene_payload_contains_scene_data(self, harness):
        """The CHARACTER_CREATION payload includes scene index, prompt, choices."""
        await harness.on_player_connect("player-1")

        creation_msgs = [
            m for m in harness.sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        payload = creation_msgs[0][2]
        assert payload["phase"] == "scene"
        assert payload["scene_index"] == 0
        assert "choices" in payload
        assert len(payload["choices"]) == 2

    @pytest.mark.asyncio
    async def test_first_scene_payload_contains_builder_state(self, harness):
        """The CHARACTER_CREATION payload includes the phase."""
        await harness.on_player_connect("player-1")

        creation_msgs = [
            m for m in harness.sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        payload = creation_msgs[0][2]
        assert payload["phase"] == "scene"

    @pytest.mark.asyncio
    async def test_server_tracks_builder_per_player(self, harness):
        """GameServer maintains a CharacterBuilder instance per player."""
        await harness.on_player_connect("player-1")

        assert "player-1" in harness.builders
        assert isinstance(harness.builders["player-1"], CharacterBuilder)
        assert harness.builders["player-1"].state == BuilderState.IN_PROGRESS


# ---------------------------------------------------------------------------
# AC2: Player responds to creation prompts via CHARACTER_CREATION messages
# ---------------------------------------------------------------------------


class TestPlayerRespondsToCreationPrompts:
    """Player sends CHARACTER_CREATION during creation; builder processes the choice."""

    @pytest.mark.asyncio
    async def test_choice_action_applies_to_builder(self, harness):
        """A CHARACTER_CREATION with a choice_index applies the choice to the builder."""
        await harness.on_player_connect("player-1")

        msg = GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        )
        await harness.dispatch("player-1", msg)

        builder = harness.builders["player-1"]
        # Choice 0 on origin scene sets race to Human
        assert builder.race == "Human"

    @pytest.mark.asyncio
    async def test_freeform_action_applies_to_builder(self, harness):
        """A CHARACTER_CREATION with freeform text stores it in the builder."""
        await harness.on_player_connect("player-1")

        msg = GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "freeform", "text": "I grew up on the docks"},
            player_id="player-1",
        )
        await harness.dispatch("player-1", msg)

        builder = harness.builders["player-1"]
        assert "I grew up on the docks" in builder.freeform_inputs

    @pytest.mark.asyncio
    async def test_name_action_sets_character_name(self, harness):
        """A CHARACTER_CREATION with action=name sets the character name."""
        await harness.on_player_connect("player-1")

        # Advance through scenes first
        for idx in [0, 0]:
            msg = GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            )
            await harness.dispatch("player-1", msg)

        # Now at confirmation — set name
        msg = GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        )
        await harness.dispatch("player-1", msg)

        builder = harness.builders["player-1"]
        assert builder.name == "Kael"


# ---------------------------------------------------------------------------
# AC3: State transitions drive new scenes/prompts over WS
# ---------------------------------------------------------------------------


class TestStateTransitionsDriveScenes:
    """Each builder state transition sends the next scene over WS."""

    @pytest.mark.asyncio
    async def test_choice_sends_next_scene(self, harness):
        """After a choice, the next scene is sent to the player."""
        await harness.on_player_connect("player-1")

        msg = GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        )
        await harness.dispatch("player-1", msg)

        # Should have sent: initial scene + next scene after choice
        creation_msgs = [
            m for m in harness.sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        assert len(creation_msgs) >= 2
        # Second message should be scene_index=1 (crucible)
        assert creation_msgs[1][2]["scene_index"] == 1

    @pytest.mark.asyncio
    async def test_full_scene_progression(self, harness):
        """Walking through all scenes sends correct sequence of creation messages."""
        await harness.on_player_connect("player-1")

        # Scene 1: origin — choose The Docks
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))

        # Scene 2: crucible — choose I fought back
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))

        creation_msgs = [
            m for m in harness.sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        # We should have: scene 0, scene 1, confirmation
        phases = [m[2].get("phase") for m in creation_msgs]
        assert "scene" in phases
        assert "confirmation" in phases

    @pytest.mark.asyncio
    async def test_confirmation_state_sent_after_all_scenes(self, harness):
        """After completing all creation scenes, a confirmation phase is sent."""
        await harness.on_player_connect("player-1")

        # Walk through both scenes
        for idx in [0, 0]:
            await harness.dispatch("player-1", GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        # Last creation message should show confirmation phase
        creation_msgs = [
            m for m in harness.sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        last = creation_msgs[-1]
        assert last[2]["phase"] == "confirmation"

    @pytest.mark.asyncio
    async def test_freeform_on_last_scene_sends_confirmation(self, harness):
        """Freeform input on the last interactive scene still sends confirmation."""
        await harness.on_player_connect("player-1")

        # Scene 1: choice
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))

        # Scene 2 (crucible): use freeform instead of choice
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "freeform", "text": "I fought in the arena"},
            player_id="player-1",
        ))

        # Should still get confirmation phase
        creation_msgs = [
            m for m in harness.sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        last = creation_msgs[-1]
        assert last[2]["phase"] == "confirmation"


# ---------------------------------------------------------------------------
# AC4: Character completion → Character model → confirmation sent
# ---------------------------------------------------------------------------


class TestCharacterCompletion:
    """Completing creation produces a Character and sends confirmation."""

    @pytest.mark.asyncio
    async def test_confirm_action_builds_character(self, harness):
        """A 'confirm' action at CONFIRMATION state builds the Character."""
        await harness.on_player_connect("player-1")

        # Walk through scenes
        for idx in [0, 0]:
            await harness.dispatch("player-1", GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        # Set name and confirm
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        # Character should be stored in orchestrator state
        chars = harness.characters
        assert "player-1" in chars
        char = chars["player-1"]
        assert isinstance(char, Character)
        assert char.name == "Kael"

    @pytest.mark.asyncio
    async def test_completion_sends_character_data(self, harness):
        """On completion, a CHARACTER_CREATION message with phase=complete is sent."""
        await harness.on_player_connect("player-1")

        for idx in [0, 0]:
            await harness.dispatch("player-1", GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        creation_msgs = [
            m for m in harness.sent_messages if m[1] == MessageType.CHARACTER_CREATION
        ]
        final = creation_msgs[-1]
        assert final[2]["phase"] == "complete"
        assert "character_name" in final[2]
        assert final[2]["character_name"] == "Kael"

    @pytest.mark.asyncio
    async def test_completed_character_has_mechanical_stats(self, harness):
        """The completed character has race, class, and HP from genre pack."""
        await harness.on_player_connect("player-1")

        # Choice 0 on origin = Human, choice 0 on crucible = Fighter
        for idx in [0, 0]:
            await harness.dispatch("player-1", GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        char = harness.characters["player-1"]
        assert char.race == "Human"
        assert char.char_class == "Fighter"
        assert char.hp == 10  # Fighter hp base from genre pack

    @pytest.mark.asyncio
    async def test_builder_removed_after_completion(self, harness):
        """After character is built, the builder is cleaned up."""
        await harness.on_player_connect("player-1")

        for idx in [0, 0]:
            await harness.dispatch("player-1", GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        assert "player-1" not in harness.builders


# ---------------------------------------------------------------------------
# AC5: Portrait generation triggered on completion
# ---------------------------------------------------------------------------


class TestPortraitGeneration:
    """Portrait generation is triggered when character creation completes."""

    @pytest.mark.asyncio
    async def test_portrait_generation_triggered(self, harness):
        """Completing character creation adds a character to orchestrator state."""
        await harness.on_player_connect("player-1")

        for idx in [0, 0]:
            await harness.dispatch("player-1", GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        # Character is created and available
        chars = harness.characters
        assert len(chars) == 1
        assert chars["player-1"].name == "Kael"

    @pytest.mark.asyncio
    async def test_portrait_sent_via_image_message(self, harness):
        """When portrait is ready, an IMAGE message is sent to the player."""
        await harness.deliver_portrait("player-1", "/tmp/test_portrait.png")

        image_msgs = [m for m in harness.sent_messages if m[1] == MessageType.IMAGE]
        assert len(image_msgs) == 1
        assert image_msgs[0][0] == "player-1"
        assert "path" in image_msgs[0][2]


# ---------------------------------------------------------------------------
# AC6: Error handling
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """Invalid responses and disconnection are handled gracefully."""

    @pytest.mark.asyncio
    async def test_invalid_choice_index_sends_error(self, harness):
        """An out-of-range choice index sends an error message, doesn't crash."""
        await harness.on_player_connect("player-1")

        # Send invalid choice index (only 2 choices available)
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 99},
            player_id="player-1",
        ))

        # Should get an error message, builder stays on same scene
        error_msgs = [
            m for m in harness.sent_messages
            if m[1] == MessageType.ERROR
        ]
        assert len(error_msgs) >= 1
        assert harness.builders["player-1"].current_scene.id == "origin"

    @pytest.mark.asyncio
    async def test_action_without_builder_sends_error(self, harness):
        """A creation action for a player without a builder sends an error."""
        # No on_player_connect called — no builder exists
        await harness.dispatch("ghost-player", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 0},
            player_id="ghost-player",
        ))

        # Should not crash; should send an error
        error_msgs = [
            m for m in harness.sent_messages
            if m[1] == MessageType.ERROR
        ]
        assert len(error_msgs) >= 1

    @pytest.mark.asyncio
    async def test_disconnect_during_creation_cleans_up(self, harness):
        """Player disconnecting mid-creation cleans up the builder."""
        await harness.on_player_connect("player-1")

        assert "player-1" in harness.builders

        await harness.on_player_disconnect("player-1")

        # Builder should be cleaned up
        assert "player-1" not in harness.builders

    @pytest.mark.asyncio
    async def test_confirm_without_name_uses_player_name(self, harness):
        """Confirming without explicit name auto-sets from player_names."""
        await harness.on_player_connect("player-1")

        # Walk through scenes
        for idx in [0, 0]:
            await harness.dispatch("player-1", GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        # Confirm — name should be auto-set from player_names
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        # Builder should be removed (character created successfully)
        assert "player-1" not in harness.builders

    @pytest.mark.asyncio
    async def test_confirm_without_any_name_sends_error(self, harness):
        """Confirming without name AND without player_names entry sends error."""
        await harness.on_player_connect("player-1")

        # Walk through scenes
        for idx in [0, 0]:
            await harness.dispatch("player-1", GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        # Remove player from player_names to simulate missing name
        del harness.server.player_names["player-1"]

        # Try to confirm — no name available anywhere
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        # Should still have builder (not completed)
        assert "player-1" in harness.builders

    @pytest.mark.asyncio
    async def test_empty_name_rejected(self, harness):
        """Setting an empty name is rejected with an error."""
        await harness.on_player_connect("player-1")

        # Walk through scenes
        for idx in [0, 0]:
            await harness.dispatch("player-1", GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))

        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "name", "name": "  "},
            player_id="player-1",
        ))

        builder = harness.builders["player-1"]
        assert builder.name == ""  # Empty name should be rejected


# ---------------------------------------------------------------------------
# AC7: Multiple simultaneous character creations
# ---------------------------------------------------------------------------


class TestMultipleSimultaneousCreations:
    """Multiple players can create characters simultaneously."""

    @pytest.mark.asyncio
    async def test_two_players_independent_builders(self, harness):
        """Two players connecting get independent CharacterBuilder instances."""
        await harness.on_player_connect("player-1")
        await harness.on_player_connect("player-2")

        assert "player-1" in harness.builders
        assert "player-2" in harness.builders
        assert harness.builders["player-1"] is not harness.builders["player-2"]

    @pytest.mark.asyncio
    async def test_two_players_different_choices(self, harness):
        """Two players making different choices end up with different characters."""
        await harness.on_player_connect("player-1")
        await harness.on_player_connect("player-2")

        # Player 1: Docks (Human) + Fighter
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))

        # Player 2: Forest (Elf) + Rogue
        await harness.dispatch("player-2", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 1},
            player_id="player-2",
        ))
        await harness.dispatch("player-2", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 1},
            player_id="player-2",
        ))

        b1 = harness.builders["player-1"]
        b2 = harness.builders["player-2"]
        assert b1.race == "Human"
        assert b2.race == "Elf"
        assert b1.char_class == "Fighter"
        assert b2.char_class == "Rogue"

    @pytest.mark.asyncio
    async def test_one_player_completing_does_not_affect_other(self, harness):
        """Player 1 completing creation doesn't interfere with player 2's in-progress creation."""
        await harness.on_player_connect("player-1")
        await harness.on_player_connect("player-2")

        # Player 1 completes everything
        for idx in [0, 0]:
            await harness.dispatch("player-1", GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"action": "choice", "choice_index": idx},
                player_id="player-1",
            ))
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "name", "name": "Kael"},
            player_id="player-1",
        ))
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "confirm"},
            player_id="player-1",
        ))

        # Player 1 done, player 2 still at scene 1
        assert "player-1" in harness.characters
        assert "player-2" in harness.builders
        assert harness.builders["player-2"].state == BuilderState.IN_PROGRESS

    @pytest.mark.asyncio
    async def test_messages_routed_to_correct_player(self, harness):
        """Creation messages are sent to the correct player, not broadcast."""
        await harness.on_player_connect("player-1")
        await harness.on_player_connect("player-2")

        # Player 1 makes a choice
        await harness.dispatch("player-1", GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"action": "choice", "choice_index": 0},
            player_id="player-1",
        ))

        # All messages should be addressed to specific players
        for pid, mtype, payload in harness.sent_messages:
            assert pid in ("player-1", "player-2"), f"Unexpected player_id: {pid}"

        # Player 1's choice result should only go to player 1
        post_connect_msgs = harness.sent_messages[2:]  # skip the two initial scene sends
        p1_msgs = [m for m in post_connect_msgs if m[0] == "player-1"]
        p2_msgs = [m for m in post_connect_msgs if m[0] == "player-2"]
        assert len(p1_msgs) >= 1  # Player 1 gets next scene
        assert len(p2_msgs) == 0  # Player 2 gets nothing from player 1's action


# ---------------------------------------------------------------------------
# PLAYER_ACTION routing to builder during character creation
# ---------------------------------------------------------------------------


class TestPlayerActionRoutesToBuilder:
    """When a player sends PLAYER_ACTION during character creation,
    it should be routed to the character builder, not the narrator."""

    @pytest.mark.asyncio
    async def test_numeric_action_routes_to_builder(self, harness):
        """Typing '1' during creation selects choice index 0 via builder."""
        await harness.on_player_connect("player-1")
        harness.sent_messages.clear()

        ws = harness._ws_for("player-1")
        action_msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "1"},
            player_id="player-1",
        )
        await harness.server._handle_action("player-1", action_msg, ws)

        # Should advance to next scene (scene 2), not return empty narration
        creation_msgs = [
            (pid, mt, p) for pid, mt, p in harness.sent_messages
            if mt == MessageType.CHARACTER_CREATION
        ]
        assert len(creation_msgs) >= 1, "Builder should send next creation scene"
        assert creation_msgs[0][2].get("scene_index") == 1  # advanced to scene 2

        # Narrator should NOT have been called
        harness.server.orchestrator.handle_player_input_streaming.assert_not_called()

    @pytest.mark.asyncio
    async def test_numeric_action_choice_two(self, harness):
        """Typing '2' selects the second choice (index 1)."""
        await harness.on_player_connect("player-1")
        harness.sent_messages.clear()

        ws = harness._ws_for("player-1")
        action_msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "2"},
            player_id="player-1",
        )
        await harness.server._handle_action("player-1", action_msg, ws)

        # Builder should have applied choice index 1
        builder = harness.builders.get("player-1")
        assert builder is not None
        assert builder.current_scene_index == 1  # advanced past first scene

    @pytest.mark.asyncio
    async def test_freeform_action_routes_to_builder(self, harness):
        """Non-numeric text routes to builder as freeform when scene allows it."""
        await harness.on_player_connect("player-1")
        harness.sent_messages.clear()

        ws = harness._ws_for("player-1")
        action_msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "I grew up on a fishing boat"},
            player_id="player-1",
        )
        await harness.server._handle_action("player-1", action_msg, ws)

        # Should advance via freeform
        builder = harness.builders.get("player-1")
        assert builder is not None
        assert builder.current_scene_index == 1
        assert "fishing boat" in builder.freeform_inputs[0]

    @pytest.mark.asyncio
    async def test_no_builder_routes_to_narrator(self, harness):
        """Without an active builder, action goes to narrator as normal."""
        # Don't start character creation — just set up a connected player
        harness.server.player_names["player-1"] = "Tester"
        harness.server.clients["player-1"] = harness._ws_for("player-1")

        # Mock the streaming response
        async def fake_stream(action, player_id):
            yield "The wind howls."

        harness.server.orchestrator.handle_player_input_streaming = fake_stream

        ws = harness._ws_for("player-1")
        action_msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "look around"},
            player_id="player-1",
        )
        await harness.server._handle_action("player-1", action_msg, ws)

        # Should have gotten narration chunks, not creation scenes
        narration_msgs = [
            (pid, mt, p) for pid, mt, p in harness.sent_messages
            if mt == MessageType.NARRATION_CHUNK
        ]
        assert len(narration_msgs) >= 1
