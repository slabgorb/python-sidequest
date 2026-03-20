"""Character creation via DM — drives CharacterBuilder state machine.

Story 9-6: Wraps CharacterBuilder and presents scenes to players via Discord DM,
handling responses and adding completed characters to GameState.
"""

from __future__ import annotations

import logging
from typing import Any

import nextcord

from sidequest.game.character import Character
from sidequest.game.character_builder import (
    BuilderState,
    CharacterBuilder,
)
from sidequest.game.item import ItemCategory
from sidequest.game.state import GameState
from sidequest.genre.models import GenrePack
from sidequest.renderer.models import RenderTier, StageCue

logger = logging.getLogger(__name__)


def format_starting_equipment_embed(character: Character) -> nextcord.Embed:
    """Build a Discord embed showing a character's starting equipment."""
    embed = nextcord.Embed(
        title=f"{character.name}'s Starting Equipment",
        description=(
            f"**{character.name}** the {character.race} "
            f"{character.char_class} is ready for adventure!"
        ),
        color=0x2ECC71,
    )

    inv = character.inventory

    # Equipment — weapons and armor
    weapons = inv.items_by_category(ItemCategory.WEAPON)
    armor = inv.items_by_category(ItemCategory.ARMOR)
    if weapons or armor:
        equip_lines: list[str] = []
        for item in weapons:
            equip_lines.append(f"Weapon: {item.name}")
        for item in armor:
            equip_lines.append(f"Armor: {item.name}")
        embed.add_field(
            name="Equipment", value="\n".join(equip_lines), inline=False
        )

    # Other structured items
    other_items = [
        item
        for item in inv.items
        if item.category not in (ItemCategory.WEAPON, ItemCategory.ARMOR)
    ]
    if other_items:
        embed.add_field(
            name="Items",
            value="\n".join(item.name for item in other_items),
            inline=False,
        )

    # Unstructured items
    if inv.unstructured:
        embed.add_field(
            name="Other", value="\n".join(inv.unstructured), inline=False
        )

    # Currency
    if inv.gold > 0:
        embed.add_field(
            name="Currency", value=f"{inv.gold} gold", inline=False
        )

    # Completely empty
    if not inv.items and not inv.unstructured and inv.gold == 0:
        embed.add_field(
            name="Pack",
            value="You travel light — your pack is empty.",
            inline=False,
        )

    return embed


class CharacterCreationDM:
    """Drives character creation through DM conversation with a player."""

    def __init__(
        self,
        user,
        genre_pack: GenrePack,
        state: GameState,
        render_queue: Any | None = None,
        game_channel: Any | None = None,
    ) -> None:
        self.user = user
        self.genre_pack = genre_pack
        self.state = state
        self.builder = CharacterBuilder(genre_pack)
        self._awaiting_name = False
        self._render_queue = render_queue
        self._game_channel = game_channel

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

        if self.builder.state == BuilderState.AWAITING_FOLLOWUP:
            await self._handle_followup(text)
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
        if self.builder.state == BuilderState.AWAITING_FOLLOWUP:
            scene = self.builder.current_scene
            if scene and scene.hook_prompt:
                await self.user.send(scene.hook_prompt)
        elif self.builder.state == BuilderState.CONFIRMATION:
            self._awaiting_name = True
            await self.user.send("What is your character's name?")
        elif self.builder.state == BuilderState.IN_PROGRESS:
            await self._present_scene()

    async def _handle_followup(self, text: str) -> None:
        """Handle the player's answer to a deepening followup question."""
        stripped = text.strip()
        if not stripped:
            await self.user.send("Please share a bit more — even a short answer helps deepen your character.")
            return

        self.builder.apply_followup(stripped)
        await self._after_advance()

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

        # Show starting equipment confirmation
        equipment_embed = format_starting_equipment_embed(character)
        await self.user.send(embed=equipment_embed)

        # Submit portrait render cue if a render queue is available
        if self._render_queue is not None:
            cue = StageCue(
                tier=RenderTier.PORTRAIT,
                subject=character.description or f"{character.race} {character.char_class}",
                metadata={
                    "source": "character_creation",
                    "character_name": character.name,
                    "player_id": self.user.id,
                },
            )
            await self._render_queue.submit(cue)

        # For NullRenderer / text-only mode: announce to game channel without image
        if self._game_channel is not None and self._render_queue is not None:
            from sidequest.renderer.null import NullRenderer

            renderer = getattr(self._render_queue, "_renderer", None)
            if isinstance(renderer, NullRenderer):
                await self._game_channel.send(
                    content=f"**{character.name}** the {character.race} {character.char_class} has entered the world!"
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
