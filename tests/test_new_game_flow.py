"""Tests for Session Picker New Game flow — wire on_new_session_requested.

Story 8-20: Wire the SessionPickerScreen "New Game" button to launch
the character creation flow so players can start new games from the
session picker without restarting the app.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: The "New Game" button in SessionPickerScreen calls into character creation flow
  AC2: Character creation state is properly initialized
  AC3: SessionPickerScreen is dismissed after new game flow starts
  AC4: Player can complete character creation and start a new game session
  AC5: Existing session loading functionality remains unaffected
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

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

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_genre_pack(
    *,
    scenes: list[CharCreationScene] | None = None,
) -> GenrePack:
    """Build a minimal GenrePack for testing."""
    allowed_classes = ["Fighter", "Ranger", "Rogue"]
    allowed_races = ["Human", "Dwarf", "Elf"]
    if scenes is None:
        scenes = [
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
                        description="When trouble came, you met it with steel.",
                        mechanical_effects={
                            "class_hint": "Fighter",
                            "personality_trait": "brave",
                        },
                    ),
                ],
                allows_freeform=True,
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirmation",
                narration="This is the person you have become.",
                choices=[],
                allows_freeform=False,
            ),
        ]

    return GenrePack(
        meta=PackMeta(name="test_pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(
            allowed_classes=allowed_classes,
            allowed_races=allowed_races,
        ),
        prompts=PromptExtensions(),
        char_creation=scenes,
    )


def _create_save(
    save_dir: Path, name: str, location: str, characters: list[str]
) -> Path:
    """Create a save directory with state.json and metadata.json."""
    slot = save_dir / name
    slot.mkdir(parents=True, exist_ok=True)

    state = GameState(
        location=location,
        characters=[Character(name=c, char_class="Fighter") for c in characters],
    )
    state.save(slot / "state.json")

    metadata = {
        "timestamp": datetime.now().isoformat(),
        "character_names": characters,
        "location": location,
        "save_name": name,
    }
    (slot / "metadata.json").write_text(json.dumps(metadata, indent=2))
    return slot


# ---------------------------------------------------------------------------
# AC1: New Game button calls into character creation flow
# ---------------------------------------------------------------------------


class TestNewGameTriggersCharacterCreation:
    """AC1: Pressing New Game launches the CharacterCreationScreen."""

    async def test_new_game_pushes_character_creation_screen(self, tmp_path):
        """After New Game button fires, CharacterCreationScreen should be pushed."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.character_creation import CharacterCreationScreen
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        app = SidequestApp(genre_pack=genre_pack, saves_dir=tmp_path)
        # Prevent automatic character creation on mount (no game_state needed)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            # Press the New Game button
            picker.query_one("#new-game-button").press()
            await pilot.pause()

            # The SessionPickerScreen should be gone
            assert not isinstance(app.screen, SessionPickerScreen)
            # CharacterCreationScreen should now be the active screen
            assert isinstance(app.screen, CharacterCreationScreen)

    async def test_new_game_uses_app_genre_pack(self, tmp_path):
        """CharacterCreationScreen should be initialized with app's genre pack."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.character_creation import CharacterCreationScreen
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        app = SidequestApp(genre_pack=genre_pack, saves_dir=tmp_path)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            # Verify the creation screen has the correct genre pack
            creation_screen = app.screen
            assert isinstance(creation_screen, CharacterCreationScreen)
            assert creation_screen._genre_pack is genre_pack

    async def test_new_game_without_genre_pack_does_not_crash(self, tmp_path):
        """If no genre pack is set, New Game should handle gracefully."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        app = SidequestApp(genre_pack=None, saves_dir=tmp_path)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            # Should not raise — graceful handling when no genre pack
            picker.query_one("#new-game-button").press()
            await pilot.pause()

            # SessionPickerScreen should still be dismissed
            assert not isinstance(app.screen, SessionPickerScreen)


# ---------------------------------------------------------------------------
# AC2: Character creation state is properly initialized
# ---------------------------------------------------------------------------


class TestCharacterCreationStateInit:
    """AC2: Character creation state is properly initialized from New Game."""

    async def test_builder_starts_in_idle_state(self, tmp_path):
        """The CharacterBuilder inside creation screen starts IDLE."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.character_creation import CharacterCreationScreen
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        app = SidequestApp(genre_pack=genre_pack, saves_dir=tmp_path)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            creation_screen = app.screen
            assert isinstance(creation_screen, CharacterCreationScreen)
            # Builder should be freshly initialized
            assert creation_screen._builder.state == BuilderState.IDLE

    async def test_builder_has_no_prior_choices(self, tmp_path):
        """A new builder from New Game has empty choices and inputs."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.character_creation import CharacterCreationScreen
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        app = SidequestApp(genre_pack=genre_pack, saves_dir=tmp_path)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            creation_screen = app.screen
            assert isinstance(creation_screen, CharacterCreationScreen)
            builder = creation_screen._builder
            assert builder.choices_made == []
            assert builder.freeform_inputs == []
            assert builder.name == ""

    async def test_previous_game_state_does_not_leak(self, tmp_path):
        """When starting New Game with existing state, old state doesn't leak into builder."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.character_creation import CharacterCreationScreen
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        existing_state = GameState(
            location="Deep Cave",
            characters=[Character(name="OldHero", char_class="Wizard")],
        )
        app = SidequestApp(
            genre_pack=genre_pack, game_state=existing_state, saves_dir=tmp_path
        )

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path, game_state=existing_state)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            creation_screen = app.screen
            assert isinstance(creation_screen, CharacterCreationScreen)
            # Builder should be fresh — no old character data
            assert creation_screen._builder.name == ""
            assert creation_screen._builder.race == ""
            assert creation_screen._builder.char_class == ""

    async def test_builder_scenes_match_genre_pack(self, tmp_path):
        """Builder should have scenes from the genre pack."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.character_creation import CharacterCreationScreen
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        app = SidequestApp(genre_pack=genre_pack, saves_dir=tmp_path)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            creation_screen = app.screen
            assert isinstance(creation_screen, CharacterCreationScreen)
            assert len(creation_screen._builder.scenes) == len(genre_pack.char_creation)


# ---------------------------------------------------------------------------
# AC3: SessionPickerScreen is dismissed after new game flow starts
# ---------------------------------------------------------------------------


class TestSessionPickerDismissed:
    """AC3: SessionPickerScreen is dismissed when New Game starts."""

    async def test_picker_not_on_screen_stack_after_new_game(self, tmp_path):
        """SessionPickerScreen should not remain in the screen stack."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        app = SidequestApp(genre_pack=genre_pack, saves_dir=tmp_path)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            # Verify picker is gone from the stack
            for screen in app.screen_stack:
                assert not isinstance(screen, SessionPickerScreen)

    async def test_picker_dismissed_before_creation_screen_push(self, tmp_path):
        """The picker should be dismissed so creation screen sits on top of the default."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.character_creation import CharacterCreationScreen
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        app = SidequestApp(genre_pack=genre_pack, saves_dir=tmp_path)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            # Current screen should be CharacterCreationScreen
            assert isinstance(app.screen, CharacterCreationScreen)
            # Screen stack should be: default + creation (no picker)
            picker_count = sum(
                1 for s in app.screen_stack if isinstance(s, SessionPickerScreen)
            )
            assert picker_count == 0


# ---------------------------------------------------------------------------
# AC4: Player can complete character creation and start a new game session
# ---------------------------------------------------------------------------


class TestCompleteNewGameFlow:
    """AC4: Full end-to-end: New Game -> char creation -> new session starts."""

    async def test_character_creation_callback_sets_game_state(self, tmp_path):
        """After completing character creation via New Game, app.game_state has new character."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        old_state = GameState(
            location="Old Location",
            characters=[Character(name="OldChar", char_class="Wizard")],
        )
        app = SidequestApp(
            genre_pack=genre_pack, game_state=old_state, saves_dir=tmp_path
        )

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path, game_state=old_state)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            # Simulate completing character creation
            # The _on_character_created callback should wire up
            new_char = Character(name="NewHero", char_class="Fighter", race="Human")
            app._on_character_created(new_char)
            await pilot.pause()

            # Game state should now have the new character
            assert app.game_state is not None
            assert len(app.game_state.characters) == 1
            assert app.game_state.characters[0].name == "NewHero"

    async def test_new_game_replaces_old_game_state(self, tmp_path):
        """A new game should create fresh GameState, not append to old one."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        old_state = GameState(
            location="Dungeon Level 5",
            characters=[Character(name="OldChar", char_class="Wizard")],
            quest_log={"old_quest": "completed"},
        )
        app = SidequestApp(
            genre_pack=genre_pack, game_state=old_state, saves_dir=tmp_path
        )

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path, game_state=old_state)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            new_char = Character(name="FreshHero", char_class="Rogue", race="Elf")
            app._on_character_created(new_char)
            await pilot.pause()

            # Old quest log should not persist
            assert "old_quest" not in app.game_state.quest_log
            # Old characters should be gone
            assert all(c.name != "OldChar" for c in app.game_state.characters)

    async def test_on_new_session_requested_is_not_noop(self, tmp_path):
        """The handler must actually do something — not just pass."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import NewSessionRequested

        genre_pack = _make_genre_pack()
        app = SidequestApp(genre_pack=genre_pack, saves_dir=tmp_path)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            # Manually post the message
            app.post_message(NewSessionRequested())
            await pilot.pause()

            # After handling NewSessionRequested, the app should have
            # pushed a CharacterCreationScreen
            from sidequest.ui.character_creation import CharacterCreationScreen

            assert isinstance(app.screen, CharacterCreationScreen)


# ---------------------------------------------------------------------------
# AC5: Existing session loading functionality remains unaffected
# ---------------------------------------------------------------------------


class TestExistingLoadUnaffected:
    """AC5: Session loading via the Load button still works correctly."""

    async def test_load_still_restores_game_state(self, tmp_path):
        """Loading an existing session should still work as before."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        _create_save(tmp_path, "save_1", "The Tavern", ["Elara"])

        state = GameState(location="Starting Area")
        app = SidequestApp(saves_dir=tmp_path, game_state=state)

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path, game_state=state)
            app.push_screen(picker)
            await pilot.pause()

            # Select and load
            await pilot.click("#load-button")
            await pilot.pause()

            # Screen should be dismissed
            assert not isinstance(app.screen, SessionPickerScreen)
            # State should be loaded (via SessionLoaded message or direct mutation)
            assert state.location == "The Tavern" or picker._loaded_state is not None

    async def test_load_does_not_push_character_creation(self, tmp_path):
        """Loading an existing session should NOT push CharacterCreationScreen."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.character_creation import CharacterCreationScreen
        from sidequest.ui.session_picker import SessionPickerScreen

        _create_save(tmp_path, "save_1", "The Castle", ["Gorm"])

        state = GameState(location="Starting Area")
        app = SidequestApp(saves_dir=tmp_path, game_state=state)

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path, game_state=state)
            app.push_screen(picker)
            await pilot.pause()

            await pilot.click("#load-button")
            await pilot.pause()

            # Should NOT show character creation after load
            assert not isinstance(app.screen, CharacterCreationScreen)

    async def test_session_loaded_handler_still_updates_state(self, tmp_path):
        """The on_session_loaded handler should still update app.game_state."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionLoaded

        app = SidequestApp(saves_dir=tmp_path)
        loaded_state = GameState(
            location="Loaded Location",
            characters=[Character(name="LoadedChar", char_class="Cleric")],
        )

        async with app.run_test(size=(120, 40)) as pilot:
            app.on_session_loaded(SessionLoaded(loaded_state))
            await pilot.pause()

            assert app.game_state is loaded_state
            assert app.game_state.location == "Loaded Location"

    async def test_new_game_and_load_coexist(self, tmp_path):
        """Both New Game and Load buttons exist simultaneously on the picker."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.session_picker import SessionPickerScreen

        _create_save(tmp_path, "save_1", "Village", ["Pip"])

        app = SidequestApp(saves_dir=tmp_path)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            # Both buttons should exist
            load_btn = picker.query_one("#load-button")
            new_game_btn = picker.query_one("#new-game-button")
            assert load_btn is not None
            assert new_game_btn is not None


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestNewGameEdgeCases:
    """Edge cases and boundary conditions for the New Game flow."""

    async def test_new_game_with_empty_saves_dir(self, tmp_path):
        """New Game should work even when no saves exist."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.character_creation import CharacterCreationScreen
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        app = SidequestApp(genre_pack=genre_pack, saves_dir=tmp_path)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            assert isinstance(app.screen, CharacterCreationScreen)

    async def test_cancel_character_creation_returns_to_default(self, tmp_path):
        """If user cancels character creation from New Game, return to default screen."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.character_creation import CharacterCreationScreen
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        app = SidequestApp(genre_pack=genre_pack, saves_dir=tmp_path)
        app.game_state = GameState()

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            assert isinstance(app.screen, CharacterCreationScreen)

            # Cancel via escape
            await pilot.press("escape")
            await pilot.pause()

            # Should be back at the default screen, not the picker
            assert not isinstance(app.screen, CharacterCreationScreen)
            assert not isinstance(app.screen, SessionPickerScreen)

    async def test_new_game_callback_wired_correctly(self, tmp_path):
        """The push_screen callback should be _on_character_created."""
        from sidequest.ui.app import SidequestApp
        from sidequest.ui.character_creation import CharacterCreationScreen
        from sidequest.ui.session_picker import SessionPickerScreen

        genre_pack = _make_genre_pack()
        app = SidequestApp(genre_pack=genre_pack, saves_dir=tmp_path)
        app.game_state = GameState()

        # Patch _on_character_created to track if it's wired as callback
        callback_called = []
        original = app._on_character_created

        def tracking_callback(character):
            callback_called.append(character)
            return original(character)

        app._on_character_created = tracking_callback

        async with app.run_test(size=(120, 40)) as pilot:
            picker = SessionPickerScreen(saves_dir=tmp_path)
            app.push_screen(picker)
            await pilot.pause()

            picker.query_one("#new-game-button").press()
            await pilot.pause()

            assert isinstance(app.screen, CharacterCreationScreen)

            # Dismiss with a character to trigger callback
            new_char = Character(name="TestHero", char_class="Fighter")
            app.screen.dismiss(new_char)
            await pilot.pause()

            # Callback should have been called with the character
            assert len(callback_called) == 1
            assert callback_called[0].name == "TestHero"
