"""Tests for starting equipment confirmation embed (story 19-22).

Verifies format_starting_equipment_embed() builds a Discord embed
showing a character's starting gear after creation.
"""

from unittest.mock import AsyncMock

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item, ItemCategory


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_character(name="Aldric", **kwargs):
    return Character(name=name, **kwargs)


def _make_inventory(**kwargs):
    return Inventory(**kwargs)


# ---------------------------------------------------------------------------
# format_starting_equipment_embed tests
# ---------------------------------------------------------------------------


class TestFormatStartingEquipmentEmbed:
    """Unit tests for the starting equipment embed formatter."""

    def test_importable(self):
        from sidequest.discord.character_create import format_starting_equipment_embed

        assert callable(format_starting_equipment_embed)

    def test_embed_title_contains_character_name(self):
        from sidequest.discord.character_create import format_starting_equipment_embed

        char = _make_character(name="Aldric")
        embed = format_starting_equipment_embed(char)
        assert "Aldric" in embed.title

    def test_embed_description_contains_class_and_race(self):
        from sidequest.discord.character_create import format_starting_equipment_embed

        char = _make_character(name="Aldric", race="Elf", char_class="Ranger")
        embed = format_starting_equipment_embed(char)
        assert "Elf" in embed.description
        assert "Ranger" in embed.description

    def test_embed_shows_weapons(self):
        from sidequest.discord.character_create import format_starting_equipment_embed

        char = _make_character(
            inventory=_make_inventory(
                items=[Item(name="Iron Sword", category=ItemCategory.WEAPON)]
            ),
        )
        embed = format_starting_equipment_embed(char)
        embed_text = str(embed.to_dict())
        assert "Iron Sword" in embed_text

    def test_embed_shows_armor(self):
        from sidequest.discord.character_create import format_starting_equipment_embed

        char = _make_character(
            inventory=_make_inventory(
                items=[Item(name="Leather Armor", category=ItemCategory.ARMOR)]
            ),
        )
        embed = format_starting_equipment_embed(char)
        embed_text = str(embed.to_dict())
        assert "Leather Armor" in embed_text

    def test_embed_shows_other_items(self):
        from sidequest.discord.character_create import format_starting_equipment_embed

        char = _make_character(
            inventory=_make_inventory(
                items=[Item(name="Healing Potion", category=ItemCategory.CONSUMABLE)]
            ),
        )
        embed = format_starting_equipment_embed(char)
        embed_text = str(embed.to_dict())
        assert "Healing Potion" in embed_text

    def test_embed_shows_unstructured_items(self):
        from sidequest.discord.character_create import format_starting_equipment_embed

        char = _make_character(
            inventory=_make_inventory(unstructured=["a bedroll", "flint and steel"]),
        )
        embed = format_starting_equipment_embed(char)
        embed_text = str(embed.to_dict())
        assert "bedroll" in embed_text
        assert "flint and steel" in embed_text

    def test_embed_shows_gold(self):
        from sidequest.discord.character_create import format_starting_equipment_embed

        char = _make_character(inventory=_make_inventory(gold=50))
        embed = format_starting_equipment_embed(char)
        embed_text = str(embed.to_dict())
        assert "50" in embed_text
        assert "gold" in embed_text.lower()

    def test_embed_empty_inventory(self):
        from sidequest.discord.character_create import format_starting_equipment_embed

        char = _make_character(inventory=_make_inventory())
        embed = format_starting_equipment_embed(char)
        embed_text = str(embed.to_dict())
        assert "empty" in embed_text.lower()

    def test_full_starting_kit(self):
        """Full starting kit with weapons, armor, items, unstructured, and gold."""
        from sidequest.discord.character_create import format_starting_equipment_embed

        char = _make_character(
            name="Bron",
            race="Dwarf",
            char_class="Fighter",
            inventory=_make_inventory(
                items=[
                    Item(name="Battleaxe", category=ItemCategory.WEAPON),
                    Item(name="Chain Mail", category=ItemCategory.ARMOR),
                    Item(name="Torch", category=ItemCategory.TOOL),
                ],
                unstructured=["dried rations"],
                gold=25,
            ),
        )
        embed = format_starting_equipment_embed(char)
        embed_text = str(embed.to_dict())

        assert "Bron" in embed.title
        for name in ["Battleaxe", "Chain Mail", "Torch", "dried rations", "25"]:
            assert name in embed_text, f"Expected '{name}' in embed"


# ---------------------------------------------------------------------------
# Integration: embed is sent during character creation
# ---------------------------------------------------------------------------


class TestStartingEquipmentWiring:
    """Verify the embed is sent after character creation completes."""

    @pytest.mark.asyncio
    async def test_embed_sent_after_build(self):
        """CharacterCreationDM sends starting equipment embed after build()."""
        from sidequest.discord.character_create import CharacterCreationDM
        from sidequest.game.character_builder import BuilderState
        from sidequest.game.state import GameState
        from sidequest.genre.loader import GenrePackLoader

        loader = GenrePackLoader()
        genre_pack = loader.load("low_fantasy")
        state = GameState()

        user = AsyncMock()
        user.display_name = "TestPlayer"
        user.id = 12345

        dm = CharacterCreationDM(user=user, genre_pack=genre_pack, state=state)

        # Drive through all scenes by picking choice 0 for each
        dm.builder.start()
        while dm.builder.state not in (BuilderState.CONFIRMATION, BuilderState.COMPLETE):
            scene = dm.builder.current_scene
            if scene is None:
                break
            dm.builder.apply_choice(0)

        assert dm.builder.state == BuilderState.CONFIRMATION
        dm._awaiting_name = True
        await dm.handle_response("TestHero")

        # Check that user.send was called with an embed kwarg
        embed_calls = [
            call
            for call in user.send.call_args_list
            if call.kwargs.get("embed") is not None
        ]
        assert len(embed_calls) >= 1, (
            f"Expected at least one embed send, got calls: {user.send.call_args_list}"
        )
        embed = embed_calls[0].kwargs["embed"]
        assert "TestHero" in embed.title
