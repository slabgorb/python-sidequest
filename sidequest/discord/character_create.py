"""Character creation via DM — drives CharacterBuilder state machine.

Story 9-6: Wraps CharacterBuilder and presents scenes to players via Discord DM,
handling responses and adding completed characters to GameState.
"""

from __future__ import annotations

from sidequest.game.character_builder import (
    BuilderState,
    CharacterBuilder,
)
from sidequest.game.state import GameState
from sidequest.genre.models import GenrePack


class CharacterCreationDM:
    """Drives character creation through DM conversation with a player."""

    def __init__(self, user, genre_pack: GenrePack, state: GameState) -> None:
        self.user = user
        self.genre_pack = genre_pack
        self.state = state
        self.builder = CharacterBuilder(genre_pack)
        self._awaiting_name = False

    async def start(self) -> None:
        """Begin the creation flow: start the builder and present the first scene."""
        scene = self.builder.start()
        if scene is not None:
            await self._present_scene()

    async def handle_response(self, text: str) -> None:
        """Process a player's response during character creation."""
        if self.builder.state == BuilderState.COMPLETE:
            return

        if self._awaiting_name:
            await self._handle_name(text)
            return

        if self.builder.state == BuilderState.CONFIRMATION:
            await self._handle_name(text)
            return

        # IN_PROGRESS: try numeric choice first, then freeform
        scene = self.builder.current_scene
        if scene is None:
            return

        stripped = text.strip()

        # Try numeric
        try:
            num = int(stripped)
            choice_index = num - 1
            if choice_index < 0 or choice_index >= len(scene.choices):
                await self.user.send(
                    f"Invalid choice. Please pick a number between 1 and {len(scene.choices)}."
                )
                return
            self.builder.apply_choice(choice_index)
            await self._after_advance()
            return
        except ValueError:
            pass

        # Non-numeric: try freeform
        if scene.allows_freeform:
            self.builder.apply_freeform(stripped)
            await self._after_advance()
        else:
            await self.user.send(
                f"Please pick a number between 1 and {len(scene.choices)}."
            )

    async def _after_advance(self) -> None:
        """After advancing the builder, present next scene or ask for name."""
        if self.builder.state == BuilderState.CONFIRMATION:
            self._awaiting_name = True
            await self.user.send("What is your character's name?")
        elif self.builder.state == BuilderState.IN_PROGRESS:
            await self._present_scene()

    async def _handle_name(self, text: str) -> None:
        """Handle name input at the confirmation stage."""
        stripped = text.strip()
        if not stripped:
            await self.user.send("Name cannot be empty. Please enter a name.")
            return

        try:
            self.builder.set_name(stripped)
        except ValueError:
            await self.user.send("Name cannot be empty. Please enter a name.")
            return

        character = self.builder.build()
        character.player_name = self.user.display_name
        self.state.characters.append(character)
        await self.user.send(
            f"Character created: **{character.name}** the {character.race} {character.char_class}!"
        )

    async def _present_scene(self) -> None:
        """Send the current scene's narration and choices as a DM."""
        scene = self.builder.current_scene
        if scene is None:
            return

        lines = [f"**{scene.title}**\n", scene.narration, ""]

        for i, choice in enumerate(scene.choices, 1):
            lines.append(f"{i}. **{choice.label}** — {choice.description}")

        if scene.allows_freeform:
            lines.append(
                "\nYou can also type your own answer to describe your character."
            )

        await self.user.send("\n".join(lines))


async def start_character_creation_dm(
    user, genre_pack: GenrePack, state: GameState
) -> CharacterCreationDM:
    """Entry point: create and start a CharacterCreationDM flow."""
    flow = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)
    await flow.start()
    return flow
