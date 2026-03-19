"""Tests for Discord /character slash command.

Story 19-25: Port character sheet to Discord embed — /character command

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: /character slash command is registered on the Discord bot
  AC2: Command handler retrieves the player's active character by Discord username
  AC3: Embed shows name, race, class, level in title/description
  AC4: Embed shows HP (current/max), AC as fields
  AC5: Embed shows equipped items (weapons, armor)
  AC6: Embed shows abilities/skills if any
  AC7: Edge cases: no character, no game state
  AC8: Response is ephemeral
"""

from unittest.mock import AsyncMock, MagicMock

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_interaction(user_name="Alice", user_id=1001):
    """Create a mock Discord interaction (slash command context)."""
    interaction = AsyncMock()
    interaction.user = MagicMock()
    interaction.user.name = user_name
    interaction.user.id = user_id
    interaction.user.display_name = user_name
    interaction.response = AsyncMock()
    interaction.followup = AsyncMock()
    interaction.guild_id = 55555
    interaction.channel_id = 99999
    return interaction


def _make_character(name="Aldric", player_name="Alice", **kwargs):
    """Create a Character with optional overrides."""
    from sidequest.game.character import Character

    return Character(name=name, player_name=player_name, **kwargs)


def _make_state_with_characters(*characters):
    """Create a GameState containing the given characters."""
    from sidequest.game.state import GameState

    return GameState(characters=list(characters))


# ---------------------------------------------------------------------------
# AC1: /character command exists and is registered
# ---------------------------------------------------------------------------


class TestCharacterCommandExists:
    """AC1: /character command handler is importable and registered."""

    def test_character_command_importable(self):
        """/character command handler is importable from commands module."""
        from sidequest.discord.commands import character_command

        assert callable(character_command)

    def test_commands_module_exports_character(self):
        """The commands __init__ exports character_command."""
        from sidequest.discord import commands

        assert hasattr(commands, "character_command")
        assert "character_command" in commands.__all__

    def test_bot_registers_character_slash_command(self):
        """SidequestBot registers /character as a slash command."""
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot()
        command_names = [
            cmd.name for cmd in bot.get_all_application_commands()
        ]
        assert "character" in command_names, (
            f"Expected 'character' in registered commands, got: {command_names}"
        )


# ---------------------------------------------------------------------------
# AC2: Command retrieves the player's active character
# ---------------------------------------------------------------------------


class TestCharacterLookup:
    """AC2: Handler retrieves the correct player's character from state."""

    @pytest.mark.asyncio
    async def test_retrieves_character_by_player_name(self):
        """Handler looks up the character whose player_name matches the Discord user."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric", player_name="Alice")
        state = _make_state_with_characters(char)
        interaction = _mock_interaction(user_name="Alice")

        await character_command(interaction, state=state)

        assert interaction.response.send_message.called, (
            "Should have sent a response"
        )

    @pytest.mark.asyncio
    async def test_uses_correct_character_in_multi_player(self):
        """With multiple characters, handler picks the one matching the requester."""
        from sidequest.discord.commands.character import character_command

        alice_char = _make_character(name="Aldric", player_name="Alice")
        bob_char = _make_character(
            name="Bron", player_name="Bob", char_class="Wizard", race="Elf",
        )
        state = _make_state_with_characters(alice_char, bob_char)
        interaction = _mock_interaction(user_name="Alice")

        await character_command(interaction, state=state)

        call_args = interaction.response.send_message.call_args
        call_str = str(call_args)
        assert "Aldric" in call_str, (
            f"Should show Alice's character Aldric, got: {call_str}"
        )
        assert "Bron" not in call_str, (
            f"Should not show Bob's character Bron, got: {call_str}"
        )


# ---------------------------------------------------------------------------
# AC3: Embed shows name, race, class, level
# ---------------------------------------------------------------------------


class TestCharacterIdentity:
    """AC3: Embed shows character identity — name, race, class, level."""

    @pytest.mark.asyncio
    async def test_embed_title_contains_character_name(self):
        """Embed title includes the character's name."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric", char_class="Fighter", race="Human", level=3)
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None, "Expected embed in response"
        assert "Aldric" in embed.title, (
            f"Embed title should contain character name, got: {embed.title}"
        )

    @pytest.mark.asyncio
    async def test_embed_shows_class(self):
        """Embed shows the character's class."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric", char_class="Paladin")
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        embed_text = str(embed.to_dict())
        assert "Paladin" in embed_text, (
            f"Embed should show class 'Paladin', got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_embed_shows_race(self):
        """Embed shows the character's race."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric", race="Dwarf")
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        embed_text = str(embed.to_dict())
        assert "Dwarf" in embed_text, (
            f"Embed should show race 'Dwarf', got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_embed_shows_level(self):
        """Embed shows the character's level."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric", level=5)
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        embed_text = str(embed.to_dict())
        assert "5" in embed_text, (
            f"Embed should show level '5', got: {embed_text}"
        )


# ---------------------------------------------------------------------------
# AC4: Embed shows HP (current/max), AC as fields
# ---------------------------------------------------------------------------


class TestCharacterStats:
    """AC4: Embed shows HP (current/max) and AC as fields."""

    @pytest.mark.asyncio
    async def test_embed_shows_hp_current_and_max(self):
        """Embed shows HP as current/max format."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric", hp=7, max_hp=12)
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        embed_text = str(embed.to_dict())
        # Should show both current and max HP
        assert "7" in embed_text and "12" in embed_text, (
            f"Embed should show HP 7/12, got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_embed_has_hp_field(self):
        """Embed has a dedicated HP field (not just in description)."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric", hp=8, max_hp=10)
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        field_names = [f.name.lower() for f in embed.fields]
        assert any("hp" in name for name in field_names), (
            f"Embed should have an HP field, got fields: {field_names}"
        )

    @pytest.mark.asyncio
    async def test_embed_shows_ac(self):
        """Embed shows armor class."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric", ac=16)
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        embed_text = str(embed.to_dict())
        assert "16" in embed_text, (
            f"Embed should show AC 16, got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_embed_has_ac_field(self):
        """Embed has a dedicated AC field."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric", ac=14)
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        field_names = [f.name.lower() for f in embed.fields]
        assert any("ac" in name or "armor" in name for name in field_names), (
            f"Embed should have an AC field, got fields: {field_names}"
        )


# ---------------------------------------------------------------------------
# AC5: Embed shows equipped items (weapons, armor)
# ---------------------------------------------------------------------------


class TestCharacterEquipment:
    """AC5: Embed shows equipped weapons and armor."""

    @pytest.mark.asyncio
    async def test_embed_shows_equipped_weapon(self):
        """Embed lists equipped weapon."""
        from sidequest.game.item import Inventory, Item, ItemCategory

        from sidequest.discord.commands.character import character_command

        sword = Item(name="Iron Sword", category=ItemCategory.WEAPON)
        char = _make_character(
            name="Aldric",
            inventory=Inventory(items=[sword]),
        )
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        embed_text = str(embed.to_dict())
        assert "Iron Sword" in embed_text, (
            f"Embed should show equipped weapon, got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_embed_shows_equipped_armor(self):
        """Embed lists equipped armor."""
        from sidequest.game.item import Inventory, Item, ItemCategory

        from sidequest.discord.commands.character import character_command

        shield = Item(name="Wooden Shield", category=ItemCategory.ARMOR)
        char = _make_character(
            name="Aldric",
            inventory=Inventory(items=[shield]),
        )
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        embed_text = str(embed.to_dict())
        assert "Wooden Shield" in embed_text, (
            f"Embed should show equipped armor, got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_embed_shows_both_weapons_and_armor(self):
        """Embed shows combined equipment section with weapons and armor."""
        from sidequest.game.item import Inventory, Item, ItemCategory

        from sidequest.discord.commands.character import character_command

        sword = Item(name="Iron Sword", category=ItemCategory.WEAPON)
        shield = Item(name="Chain Mail", category=ItemCategory.ARMOR)
        char = _make_character(
            name="Aldric",
            inventory=Inventory(items=[sword, shield]),
        )
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        embed_text = str(embed.to_dict())
        assert "Iron Sword" in embed_text, (
            f"Embed should show weapon, got: {embed_text}"
        )
        assert "Chain Mail" in embed_text, (
            f"Embed should show armor, got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_embed_has_equipment_field(self):
        """Embed has a dedicated equipment section (field)."""
        from sidequest.game.item import Inventory, Item, ItemCategory

        from sidequest.discord.commands.character import character_command

        sword = Item(name="Iron Sword", category=ItemCategory.WEAPON)
        char = _make_character(
            name="Aldric",
            inventory=Inventory(items=[sword]),
        )
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        field_names = [f.name.lower() for f in embed.fields]
        assert any("equip" in name for name in field_names), (
            f"Embed should have an equipment field, got: {field_names}"
        )


# ---------------------------------------------------------------------------
# AC6: Embed shows abilities/skills if any
# ---------------------------------------------------------------------------


class TestCharacterAbilities:
    """AC6: Embed shows abilities/skills if the character has any."""

    @pytest.mark.asyncio
    async def test_embed_shows_statuses_as_abilities(self):
        """Character statuses are shown in the embed."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(
            name="Aldric",
            statuses=["Blessed", "Shield of Faith"],
        )
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        embed_text = str(embed.to_dict())
        assert "Blessed" in embed_text, (
            f"Embed should show status 'Blessed', got: {embed_text}"
        )
        assert "Shield of Faith" in embed_text, (
            f"Embed should show status 'Shield of Faith', got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_no_abilities_section_when_empty(self):
        """When character has no statuses, no abilities section is shown."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric", statuses=[])
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        field_names = [f.name.lower() for f in embed.fields]
        assert not any(
            "abilit" in name or "status" in name or "skill" in name
            for name in field_names
        ), (
            f"Should not have abilities field when empty, got: {field_names}"
        )


# ---------------------------------------------------------------------------
# AC7: Edge cases — no character, no game state
# ---------------------------------------------------------------------------


class TestCharacterEdgeCases:
    """AC7: Edge cases — no character, no game state."""

    @pytest.mark.asyncio
    async def test_no_active_character(self):
        """When user has no character, return a helpful error message."""
        from sidequest.game.state import GameState

        from sidequest.discord.commands.character import character_command

        state = GameState(characters=[])
        interaction = _mock_interaction(user_name="Unknown")

        await character_command(interaction, state=state)

        call_args = interaction.response.send_message.call_args
        msg = str(call_args).lower()
        assert any(
            phrase in msg
            for phrase in ["no character", "no active", "not found", "don't have"]
        ), f"Should show helpful error for missing character, got: {msg}"

    @pytest.mark.asyncio
    async def test_no_game_state(self):
        """When no game state exists, return an error message."""
        from sidequest.discord.commands.character import character_command

        interaction = _mock_interaction()

        await character_command(interaction, state=None)

        call_args = interaction.response.send_message.call_args
        msg = str(call_args).lower()
        assert any(
            phrase in msg
            for phrase in ["no game", "no active", "no session", "start"]
        ), f"Should show error for missing game state, got: {msg}"

    @pytest.mark.asyncio
    async def test_no_game_state_is_ephemeral(self):
        """Error response for no game state is also ephemeral."""
        from sidequest.discord.commands.character import character_command

        interaction = _mock_interaction()

        await character_command(interaction, state=None)

        kwargs = interaction.response.send_message.call_args.kwargs
        assert kwargs.get("ephemeral") is True, (
            f"Error response should be ephemeral, got: {kwargs}"
        )

    @pytest.mark.asyncio
    async def test_no_character_is_ephemeral(self):
        """Error response for no character is also ephemeral."""
        from sidequest.game.state import GameState

        from sidequest.discord.commands.character import character_command

        state = GameState(characters=[])
        interaction = _mock_interaction(user_name="Unknown")

        await character_command(interaction, state=state)

        kwargs = interaction.response.send_message.call_args.kwargs
        assert kwargs.get("ephemeral") is True, (
            f"Error response should be ephemeral, got: {kwargs}"
        )


# ---------------------------------------------------------------------------
# AC8: Response is ephemeral
# ---------------------------------------------------------------------------


class TestCharacterEphemeral:
    """AC8: Response is ephemeral — only visible to the requesting player."""

    @pytest.mark.asyncio
    async def test_response_is_ephemeral(self):
        """Character sheet response is sent with ephemeral=True."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric")
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        kwargs = interaction.response.send_message.call_args.kwargs
        assert kwargs.get("ephemeral") is True, (
            f"Response should be ephemeral, got kwargs: {kwargs}"
        )


# ---------------------------------------------------------------------------
# Integration: full embed structure
# ---------------------------------------------------------------------------


class TestCharacterFullEmbed:
    """Integration: verify full character sheet embed structure."""

    @pytest.mark.asyncio
    async def test_full_character_sheet(self):
        """Full character with stats and equipment produces valid embed."""
        from sidequest.game.item import Inventory, Item, ItemCategory

        from sidequest.discord.commands.character import character_command

        char = _make_character(
            name="Aldric the Bold",
            player_name="Alice",
            char_class="Paladin",
            race="Dwarf",
            level=5,
            hp=35,
            max_hp=40,
            ac=18,
            statuses=["Blessed", "Shield of Faith"],
            inventory=Inventory(
                items=[
                    Item(name="Holy Avenger", category=ItemCategory.WEAPON),
                    Item(name="Plate Armor", category=ItemCategory.ARMOR),
                ],
                gold=150,
            ),
        )
        state = _make_state_with_characters(char)
        interaction = _mock_interaction(user_name="Alice")

        await character_command(interaction, state=state)

        call_args = interaction.response.send_message.call_args
        embed = call_args.kwargs.get("embed")
        assert embed is not None, "Full character sheet should produce an embed"

        embed_dict = embed.to_dict()
        embed_text = str(embed_dict)

        # Identity
        assert "Aldric" in embed_dict.get("title", ""), (
            f"Title should include name, got: {embed_dict.get('title')}"
        )

        # Class, race, level
        assert "Paladin" in embed_text, f"Should show class, got: {embed_text}"
        assert "Dwarf" in embed_text, f"Should show race, got: {embed_text}"
        assert "5" in embed_text, f"Should show level, got: {embed_text}"

        # Stats
        assert "35" in embed_text and "40" in embed_text, (
            f"Should show HP 35/40, got: {embed_text}"
        )
        assert "18" in embed_text, f"Should show AC 18, got: {embed_text}"

        # Equipment
        assert "Holy Avenger" in embed_text, f"Should show weapon, got: {embed_text}"
        assert "Plate Armor" in embed_text, f"Should show armor, got: {embed_text}"

        # Statuses/abilities
        assert "Blessed" in embed_text, f"Should show status, got: {embed_text}"

        # Ephemeral
        assert call_args.kwargs.get("ephemeral") is True, "Should be ephemeral"

    @pytest.mark.asyncio
    async def test_embed_uses_consistent_color(self):
        """Embed uses the standard blue color (0x3498DB) like /inventory."""
        from sidequest.discord.commands.character import character_command

        char = _make_character(name="Aldric")
        state = _make_state_with_characters(char)
        interaction = _mock_interaction()

        await character_command(interaction, state=state)

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        assert embed.color.value == 0x3498DB, (
            f"Embed color should be 0x3498DB, got: {embed.color}"
        )
