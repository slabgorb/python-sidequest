"""Tests for Character Creation CLI Flow.

Story 2-6: Character Creation CLI Flow (5pts)
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Interactive CLI character creation — sidequest --genre low_fantasy flows through scenes
  AC2: Scene progression — displays scene, handles input, captures choices, advances
  AC3: Freeform escape hatch — "?" routes to freeform input
  AC4: Character object assembly — hydrated + validated Character after final scene
  AC5: Session save on completion — character saved to persistence
"""

from io import StringIO
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from rich.console import Console

from sidequest.game.character import Character
from sidequest.game.character_builder import (
    CharacterBuilder,
)
from sidequest.game.state import GameState
from sidequest.genre.loader import GenrePackLoader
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


def _make_genre_pack(
    *,
    scenes: list[CharCreationScene] | None = None,
) -> GenrePack:
    """Build a minimal GenrePack for CLI flow testing."""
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
                            "background": "Urchin",
                            "personality_trait": "streetwise",
                        },
                    ),
                    CharCreationChoice(
                        label="The Academy",
                        description="Dusty books and cold stone halls.",
                        mechanical_effects={
                            "race_hint": "Dwarf",
                            "background": "Sage",
                            "personality_trait": "curious",
                        },
                    ),
                ],
                allows_freeform=True,
            ),
            CharCreationScene(
                id="crucible",
                title="What Forged You?",
                narration="She asks what shaped you into who you are.",
                choices=[
                    CharCreationChoice(
                        label="I fought back",
                        description="When trouble came, you met it with steel.",
                        mechanical_effects={
                            "class_hint": "Fighter",
                            "personality_trait": "brave",
                        },
                    ),
                    CharCreationChoice(
                        label="I ran",
                        description="Survival meant knowing when to disappear.",
                        mechanical_effects={
                            "class_hint": "Ranger",
                            "personality_trait": "pragmatic",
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
        meta=PackMeta(
            name="test_pack",
            version="1.0.0",
            description="Test genre pack",
        ),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(
            stat_generation=StatGenMethod.POINT_BUY,
            point_buy_budget=27,
            allowed_classes=["Fighter", "Ranger", "Rogue"],
            allowed_races=["Human", "Dwarf", "Elf"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes,
    )


@pytest.fixture
def genre_pack() -> GenrePack:
    return _make_genre_pack()


@pytest.fixture
def low_fantasy_pack() -> GenrePack:
    """Load the actual low_fantasy genre pack from disk."""
    loader = GenrePackLoader(Path(__file__).parent.parent / "genre_packs")
    return loader.load("low_fantasy")


# ---------------------------------------------------------------------------
# AC1: Interactive CLI character creation — main wires genre pack + creation flow
# ---------------------------------------------------------------------------


class TestCharacterCreationFlowExists:
    """character_creation_flow() should exist and produce a list of Characters."""

    def test_character_creation_flow_importable(self):
        """The function should be importable from main."""
        from sidequest.main import character_creation_flow

        assert callable(character_creation_flow)

    def test_character_creation_flow_signature(self, genre_pack):
        """character_creation_flow(genre_pack) -> list[Character]."""
        from sidequest.main import character_creation_flow

        # Mock interactive input: name, pick choice 1 for origin, choice 1
        # for crucible, then accept, then don't add another player
        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask") as mock_confirm,
        ):
            mock_ask.side_effect = ["Gareth", "1", "1"]
            mock_confirm.side_effect = [True, False]  # accept char, no more players
            result = character_creation_flow(genre_pack)

        assert isinstance(result, list)
        assert all(isinstance(c, Character) for c in result)

    def test_run_single_creation_importable(self):
        """run_single_creation should be importable from main."""
        from sidequest.main import run_single_creation

        assert callable(run_single_creation)


class TestMainGenrePackWiring:
    """main() should load the genre pack and pass it to the creation flow."""

    def test_main_loads_genre_pack(self):
        """main() should use GenrePackLoader with the --genre argument."""
        from sidequest.main import main

        with (
            patch("sidequest.main.GenrePackLoader") as mock_loader_cls,
            patch("sidequest.main.character_creation_flow") as mock_flow,
            patch("sidequest.main.Orchestrator"),
            patch("sidequest.main.welcome"),
            patch("sys.argv", ["sidequest", "--genre", "low_fantasy"]),
        ):
            mock_loader = MagicMock()
            mock_pack = _make_genre_pack()
            mock_loader.load.return_value = mock_pack
            mock_loader_cls.return_value = mock_loader
            mock_flow.return_value = []  # no characters -> exits early

            main()

            mock_loader.load.assert_called_once_with("low_fantasy")

    def test_main_passes_genre_pack_to_creation_flow(self):
        """The loaded genre pack should be passed to character_creation_flow."""
        from sidequest.main import main

        with (
            patch("sidequest.main.GenrePackLoader") as mock_loader_cls,
            patch("sidequest.main.character_creation_flow") as mock_flow,
            patch("sidequest.main.welcome"),
            patch("sys.argv", ["sidequest", "--genre", "low_fantasy"]),
        ):
            mock_loader = MagicMock()
            mock_pack = _make_genre_pack()
            mock_loader.load.return_value = mock_pack
            mock_loader_cls.return_value = mock_loader
            mock_flow.return_value = []

            main()

            mock_flow.assert_called_once_with(mock_pack)

    def test_main_passes_genre_pack_to_orchestrator(self):
        """Orchestrator should receive the genre pack."""
        from sidequest.main import main

        with (
            patch("sidequest.main.GenrePackLoader") as mock_loader_cls,
            patch("sidequest.main.character_creation_flow") as mock_flow,
            patch("sidequest.main.Orchestrator") as mock_orch_cls,
            patch("sidequest.main.welcome"),
            patch("sidequest.main.Prompt.ask", side_effect=["quit"]),
            patch("sys.argv", ["sidequest", "--genre", "low_fantasy"]),
        ):
            mock_loader = MagicMock()
            mock_pack = _make_genre_pack()
            mock_loader.load.return_value = mock_pack
            mock_loader_cls.return_value = mock_loader
            char = Character(name="Test", char_class="Fighter")
            mock_flow.return_value = [char]
            mock_orch = MagicMock()
            mock_orch.start = AsyncMock()
            mock_orch.handle_player_input = AsyncMock()
            mock_orch.stop = AsyncMock()
            mock_orch_cls.return_value = mock_orch

            main()

            # Orchestrator should be created with genre_pack
            call_kwargs = mock_orch_cls.call_args
            assert call_kwargs.kwargs.get("genre_pack") is mock_pack or (
                len(call_kwargs.args) > 1 and call_kwargs.args[1] is mock_pack
            )


# ---------------------------------------------------------------------------
# AC2: Scene progression — display, input, capture, advance
# ---------------------------------------------------------------------------


class TestDisplayScene:
    """display_scene() renders a scene with narration and numbered choices."""

    def test_display_scene_importable(self):
        from sidequest.main import display_scene

        assert callable(display_scene)

    def test_display_scene_shows_narration(self, genre_pack):
        """Scene narration text should appear in the output."""
        from sidequest.main import display_scene

        output = StringIO()
        test_console = Console(file=output, force_terminal=True, width=120)
        scene = genre_pack.char_creation[0]

        display_scene(scene, console=test_console)

        rendered = output.getvalue()
        assert "old woman" in rendered.lower() or "where" in rendered.lower()

    def test_display_scene_shows_scene_title(self, genre_pack):
        """Scene title should appear in the output."""
        from sidequest.main import display_scene

        output = StringIO()
        test_console = Console(file=output, force_terminal=True, width=120)
        scene = genre_pack.char_creation[0]

        display_scene(scene, console=test_console)

        rendered = output.getvalue()
        assert "Where Do You Come From?" in rendered or "origin" in rendered.lower()

    def test_display_scene_shows_numbered_choices(self, genre_pack):
        """Choices should be displayed as a numbered list."""
        from sidequest.main import display_scene

        output = StringIO()
        test_console = Console(file=output, force_terminal=True, width=120)
        scene = genre_pack.char_creation[0]

        display_scene(scene, console=test_console)

        rendered = output.getvalue()
        # Should have numbered choices like "1." or "[1]"
        assert "1" in rendered
        assert "2" in rendered
        # Choice labels should appear
        assert "Docks" in rendered or "docks" in rendered.lower()

    def test_display_scene_no_choices_for_confirmation(self, genre_pack):
        """Confirmation scene with no choices should still render narration."""
        from sidequest.main import display_scene

        output = StringIO()
        test_console = Console(file=output, force_terminal=True, width=120)
        scene = genre_pack.char_creation[2]  # confirmation scene

        display_scene(scene, console=test_console)

        rendered = output.getvalue()
        assert len(rendered) > 0


class TestSceneProgression:
    """run_single_creation walks through all scenes in order."""

    def test_walks_all_scenes(self, genre_pack):
        """Each scene should be visited in sequence via the builder."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            # Name, then scene choices (1 for each scene), all 1-indexed
            mock_ask.side_effect = ["Gareth", "1", "1"]

            result = run_single_creation(builder, genre_pack)

        assert result is not None
        assert isinstance(result, Character)

    def test_scene_input_choice_by_number(self, genre_pack):
        """Typing a number selects the corresponding choice."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            mock_ask.side_effect = ["Gareth", "2", "1"]  # pick choice 2 for origin

            result = run_single_creation(builder, genre_pack)

        # Choice 2 in origin = "The Academy" with race_hint=Dwarf
        assert result is not None
        assert result.race == "Dwarf"

    def test_reject_character_returns_none(self, genre_pack):
        """Declining at confirmation returns None."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=False),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            mock_ask.side_effect = ["Gareth", "1", "1"]

            result = run_single_creation(builder, genre_pack)

        assert result is None


# ---------------------------------------------------------------------------
# AC3: Freeform escape hatch — "?" or freeform text routes to apply_freeform
# ---------------------------------------------------------------------------


class TestFreeformEscapeHatch:
    """Non-numeric input or "?" should route to freeform."""

    def test_freeform_text_accepted(self, genre_pack):
        """Typing non-numeric text routes to builder.apply_freeform."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            # Scene 1: freeform, Scene 2: choice
            mock_ask.side_effect = [
                "Gareth",
                "I grew up on the streets",
                "1",
            ]

            result = run_single_creation(builder, genre_pack)

        assert result is not None
        assert "I grew up on the streets" in builder.freeform_inputs

    def test_question_mark_triggers_freeform_prompt(self, genre_pack):
        """Typing '?' should prompt for freeform input."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            # "?" triggers freeform prompt, then provide freeform text,
            # then a normal choice for scene 2
            mock_ask.side_effect = [
                "Gareth",
                "?",
                "I was raised by wolves in the northern wastes",
                "1",
            ]

            result = run_single_creation(builder, genre_pack)

        assert result is not None
        assert any("wolves" in inp for inp in builder.freeform_inputs)

    def test_mixed_freeform_and_choices(self, genre_pack):
        """Can mix freeform and structured choices across scenes."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            mock_ask.side_effect = [
                "Sera",
                "I grew up on the waterfront",  # freeform for scene 1
                "2",  # choice for scene 2
            ]

            result = run_single_creation(builder, genre_pack)

        assert result is not None
        assert len(builder.freeform_inputs) == 1
        assert len(builder.choices_made) == 1


# ---------------------------------------------------------------------------
# AC4: Character object assembly — validated Character with narrative + mechanical
# ---------------------------------------------------------------------------


class TestCharacterAssembly:
    """Built character has all narrative + mechanical fields populated."""

    def test_built_character_has_name(self, genre_pack):
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            mock_ask.side_effect = ["Gareth", "1", "1"]
            result = run_single_creation(builder, genre_pack)

        assert result.name == "Gareth"

    def test_built_character_has_class_from_choice(self, genre_pack):
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            mock_ask.side_effect = ["Gareth", "1", "1"]  # Fighter
            result = run_single_creation(builder, genre_pack)

        assert result.char_class == "Fighter"

    def test_built_character_has_race_from_choice(self, genre_pack):
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            mock_ask.side_effect = ["Gareth", "1", "1"]  # Human
            result = run_single_creation(builder, genre_pack)

        assert result.race == "Human"

    def test_built_character_has_stats(self, genre_pack):
        """Stats should be generated during the creation flow."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            mock_ask.side_effect = ["Gareth", "1", "1"]
            run_single_creation(builder, genre_pack)

        # Stats should have been generated
        assert len(builder.stats) == 6

    def test_built_character_passes_validation(self, genre_pack):
        """The Character instance should pass Pydantic validation."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            mock_ask.side_effect = ["Gareth", "1", "1"]
            result = run_single_creation(builder, genre_pack)

        # If we got here without Pydantic raising, validation passed
        assert isinstance(result, Character)
        assert result.name  # not empty
        assert result.char_class  # not empty
        assert result.race  # not empty

    def test_built_character_has_personality(self, genre_pack):
        """Personality fragments from choices should make it into the character."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            mock_ask.side_effect = ["Gareth", "1", "1"]
            result = run_single_creation(builder, genre_pack)

        # Should have personality from the two choices (streetwise, brave)
        assert result.personality != ""


class TestDisplayCharacterSummary:
    """display_character_summary renders the character in Rich format."""

    def test_display_character_summary_importable(self):
        from sidequest.main import display_character_summary

        assert callable(display_character_summary)

    def test_display_character_summary_shows_name(self):
        from sidequest.main import display_character_summary

        char = Character(name="Gareth", char_class="Fighter", race="Human")
        output = StringIO()
        test_console = Console(file=output, force_terminal=True, width=120)

        display_character_summary(char, console=test_console)

        rendered = output.getvalue()
        assert "Gareth" in rendered

    def test_display_character_summary_shows_class(self):
        from sidequest.main import display_character_summary

        char = Character(name="Gareth", char_class="Fighter", race="Human")
        output = StringIO()
        test_console = Console(file=output, force_terminal=True, width=120)

        display_character_summary(char, console=test_console)

        rendered = output.getvalue()
        assert "Fighter" in rendered

    def test_display_character_summary_shows_race(self):
        from sidequest.main import display_character_summary

        char = Character(name="Gareth", char_class="Fighter", race="Human")
        output = StringIO()
        test_console = Console(file=output, force_terminal=True, width=120)

        display_character_summary(char, console=test_console)

        rendered = output.getvalue()
        assert "Human" in rendered


# ---------------------------------------------------------------------------
# AC5: Session save on completion — character added to GameState
# ---------------------------------------------------------------------------


class TestCharacterAddedToGameState:
    """Created characters should be added to GameState for the game loop."""

    def test_characters_passed_to_game_state(self, genre_pack):
        """main() should create a GameState with the created characters."""
        from sidequest.main import main

        with (
            patch("sidequest.main.GenrePackLoader") as mock_loader_cls,
            patch("sidequest.main.character_creation_flow") as mock_flow,
            patch("sidequest.main.Orchestrator") as mock_orch_cls,
            patch("sidequest.main.welcome"),
            patch("sidequest.main.Prompt.ask", side_effect=["quit"]),
            patch("sys.argv", ["sidequest", "--genre", "low_fantasy"]),
        ):
            mock_loader = MagicMock()
            mock_loader.load.return_value = _make_genre_pack()
            mock_loader_cls.return_value = mock_loader

            char = Character(name="Gareth", char_class="Fighter")
            mock_flow.return_value = [char]
            mock_orch = MagicMock()
            mock_orch.start = AsyncMock()
            mock_orch.handle_player_input = AsyncMock()
            mock_orch.stop = AsyncMock()
            mock_orch_cls.return_value = mock_orch

            main()

            # GameState should have been created with our character
            state_arg = (
                mock_orch_cls.call_args.kwargs.get("state")
                or mock_orch_cls.call_args.args[0]
            )
            assert isinstance(state_arg, GameState)
            assert len(state_arg.characters) == 1
            assert state_arg.characters[0].name == "Gareth"

    def test_multiple_characters_in_game_state(self, genre_pack):
        """Multiple created characters should all appear in GameState."""
        from sidequest.main import character_creation_flow

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask") as mock_confirm,
        ):
            # Two characters: first accepts, add another, second accepts, no more
            mock_ask.side_effect = [
                "Gareth",
                "1",
                "1",  # first character
                "Sera",
                "2",
                "2",  # second character
            ]
            mock_confirm.side_effect = [
                True,  # accept first character
                True,  # add another player
                True,  # accept second character
                False,  # no more players
            ]
            result = character_creation_flow(genre_pack)

        assert len(result) == 2
        assert result[0].name == "Gareth"
        assert result[1].name == "Sera"


# ---------------------------------------------------------------------------
# Edge cases and error handling
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Graceful handling of edge cases in the CLI flow."""

    def test_ctrl_c_during_creation_exits_cleanly(self, genre_pack):
        """KeyboardInterrupt during creation should not crash."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.display_scene"),
        ):
            mock_ask.side_effect = KeyboardInterrupt()

            # Should not raise — returns None or handles gracefully
            result = run_single_creation(builder, genre_pack)

        assert result is None

    def test_genre_pack_not_found_graceful(self):
        """If the genre pack doesn't exist, main should handle it gracefully."""
        from sidequest.main import main

        with (
            patch("sidequest.main.GenrePackLoader") as mock_loader_cls,
            patch("sidequest.main.welcome"),
            patch("sys.argv", ["sidequest", "--genre", "nonexistent"]),
        ):
            mock_loader = MagicMock()
            mock_loader.load.side_effect = FileNotFoundError("Pack not found")
            mock_loader_cls.return_value = mock_loader

            # Should not crash — handles missing pack gracefully
            try:
                main()
            except SystemExit:
                pass  # Acceptable to exit with a message

    def test_no_characters_created(self, genre_pack):
        """If all characters are rejected, returns empty list."""
        from sidequest.main import character_creation_flow

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask") as mock_confirm,
        ):
            mock_ask.side_effect = ["Gareth", "1", "1"]
            mock_confirm.side_effect = [False, False]  # reject char, no more players

            result = character_creation_flow(genre_pack)

        assert result == []

    def test_empty_name_reprompts(self, genre_pack):
        """Empty name input should reprompt rather than crash."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(genre_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            # First name attempt empty, second attempt valid
            mock_ask.side_effect = ["", "Gareth", "1", "1"]

            result = run_single_creation(builder, genre_pack)

        assert result is not None
        assert result.name == "Gareth"


# ---------------------------------------------------------------------------
# Integration: full flow with low_fantasy pack
# ---------------------------------------------------------------------------


class TestIntegrationWithLowFantasy:
    """Full creation flow using the actual low_fantasy genre pack."""

    def test_full_flow_with_real_pack(self, low_fantasy_pack):
        """Walk through all 5 scenes of low_fantasy and produce a character."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(low_fantasy_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            # Name, then 4 scenes with numbered choices, all "1"
            mock_ask.side_effect = [
                "Aldric",  # name
                "1",  # origins: The Hearthlands (Human, Farmer)
                "1",  # crucible: The Blade (Fighter, Disciplined)
                "1",  # companion: A Sworn Companion (Loyal)
                "1",  # the_road: A Debt Unpaid (Determined)
            ]

            result = run_single_creation(builder, low_fantasy_pack)

        assert result is not None
        assert isinstance(result, Character)
        assert result.name == "Aldric"
        assert result.race == "Human"
        assert result.char_class == "Fighter"

    def test_freeform_with_real_pack(self, low_fantasy_pack):
        """Freeform input should work with the real pack."""
        from sidequest.main import run_single_creation

        builder = CharacterBuilder(low_fantasy_pack)

        with (
            patch("sidequest.main.Prompt.ask") as mock_ask,
            patch("sidequest.main.Confirm.ask", return_value=True),
            patch("sidequest.main.display_scene"),
            patch("sidequest.main.display_character_summary"),
        ):
            mock_ask.side_effect = [
                "Kael",
                "I was raised by wolves in the northern wastes",  # freeform
                "1",  # crucible
                "1",  # companion
                "1",  # the_road
            ]

            result = run_single_creation(builder, low_fantasy_pack)

        assert result is not None
        assert result.name == "Kael"
        assert "wolves" in builder.freeform_inputs[0]

    def test_display_scenes_render_without_errors(self, low_fantasy_pack):
        """All 5 low_fantasy scenes should render without errors."""
        from sidequest.main import display_scene

        output = StringIO()
        test_console = Console(file=output, force_terminal=True, width=120)

        for scene in low_fantasy_pack.char_creation:
            display_scene(scene, console=test_console)

        rendered = output.getvalue()
        # Should have rendered something substantial for 5 scenes
        assert len(rendered) > 100
