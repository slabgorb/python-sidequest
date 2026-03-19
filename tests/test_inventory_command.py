"""Tests for Discord /inventory slash command.

Story 19-21: Wire /inventory Discord command — show character items,
equipment, and currency inline.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: /inventory slash command is registered on the Discord bot
  AC2: Command handler retrieves the player's active character from session state
  AC3: Handler extracts inventory, equipment, and currency from the character
  AC4: Response formatted as Discord embed with character name title,
       equipment section, inventory section, currency totals
  AC5: Edge cases: no active character, empty inventory, unequipped slots
  AC6: Response is ephemeral (only visible to the requesting player)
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
    """Create a Character with optional inventory data."""
    from sidequest.game.character import Character

    return Character(name=name, player_name=player_name, **kwargs)


def _make_inventory(**kwargs):
    """Create an Inventory with optional items/gold."""
    from sidequest.game.item import Inventory

    return Inventory(**kwargs)


def _make_item(**kwargs):
    """Create an Item with defaults."""
    from sidequest.game.item import Item

    defaults = {"name": "Torch", "description": "A simple torch"}
    defaults.update(kwargs)
    return Item(**defaults)


def _make_state_with_character(character):
    """Create a GameState containing the given character."""
    from sidequest.game.state import GameState

    return GameState(characters=[character])


# ---------------------------------------------------------------------------
# AC1: /inventory command exists and is registered
# ---------------------------------------------------------------------------


class TestInventoryCommandExists:
    """AC1: /inventory command handler is importable and registered."""

    def test_inventory_command_importable(self):
        """/inventory command handler is importable from commands module."""
        from sidequest.discord.commands import inventory_command

        assert callable(inventory_command)

    def test_commands_module_exports_inventory(self):
        """The commands __init__ exports inventory_command."""
        from sidequest.discord import commands

        assert hasattr(commands, "inventory_command")

    def test_bot_registers_inventory_slash_command(self):
        """SidequestBot registers /inventory as a slash command."""
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot()
        # nextcord stores slash commands; check the command is registered
        command_names = [
            cmd.name for cmd in bot.get_all_application_commands()
        ]
        assert "inventory" in command_names, (
            f"Expected 'inventory' in registered commands, got: {command_names}"
        )


# ---------------------------------------------------------------------------
# AC2: Command retrieves the player's active character
# ---------------------------------------------------------------------------


class TestInventoryRetrievesCharacter:
    """AC2: Handler retrieves the correct player's character from state."""

    @pytest.mark.asyncio
    async def test_retrieves_character_by_player_name(self):
        """Handler looks up the character whose player_name matches the Discord user."""
        from sidequest.game.item import Item, ItemCategory

        from sidequest.discord.commands.inventory import inventory_command

        char = _make_character(
            name="Aldric",
            player_name="Alice",
            inventory=_make_inventory(
                items=[
                    Item(name="Sword", category=ItemCategory.WEAPON),
                ],
                gold=50,
            ),
        )
        state = _make_state_with_character(char)
        interaction = _mock_interaction(user_name="Alice")

        await inventory_command(interaction, state=state)

        # Should have responded (not errored)
        assert (
            interaction.response.send_message.called
            or interaction.followup.send.called
        )

    @pytest.mark.asyncio
    async def test_uses_correct_character_in_multi_player(self):
        """With multiple characters, handler picks the one matching the requester."""
        from sidequest.game.item import Item, ItemCategory
        from sidequest.game.state import GameState

        from sidequest.discord.commands.inventory import inventory_command

        alice_char = _make_character(
            name="Aldric",
            player_name="Alice",
            inventory=_make_inventory(
                items=[Item(name="Staff", category=ItemCategory.WEAPON)],
                gold=100,
            ),
        )
        bob_char = _make_character(
            name="Bron",
            player_name="Bob",
            inventory=_make_inventory(
                items=[Item(name="Axe", category=ItemCategory.WEAPON)],
                gold=25,
            ),
        )
        state = GameState(characters=[alice_char, bob_char])
        interaction = _mock_interaction(user_name="Alice")

        await inventory_command(interaction, state=state)

        # Response should mention Aldric (Alice's character), not Bron
        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        call_str = str(call_args)
        assert "Aldric" in call_str, (
            f"Should show Alice's character Aldric, got: {call_str}"
        )
        assert "Bron" not in call_str, (
            f"Should not show Bob's character Bron, got: {call_str}"
        )


# ---------------------------------------------------------------------------
# AC3+4: Embed format with equipment, inventory, currency sections
# ---------------------------------------------------------------------------


class TestInventoryEmbedFormat:
    """AC3+4: Response is a Discord embed with structured sections."""

    @pytest.mark.asyncio
    async def test_response_uses_embed(self):
        """Response is sent as a Discord embed, not plain text."""
        from sidequest.discord.commands.inventory import inventory_command

        char = _make_character(
            name="Aldric",
            inventory=_make_inventory(gold=10),
        )
        state = _make_state_with_character(char)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        # Should pass an embed keyword argument
        assert call_args is not None
        kwargs = call_args.kwargs if call_args.kwargs else {}
        args = call_args.args if call_args.args else ()
        has_embed = "embed" in kwargs or any(
            hasattr(a, "title") for a in args
        )
        assert has_embed, (
            f"Response should use a Discord embed, got: {call_args}"
        )

    @pytest.mark.asyncio
    async def test_embed_title_is_character_name(self):
        """Embed title includes the character's name."""
        from sidequest.discord.commands.inventory import inventory_command

        char = _make_character(name="Aldric")
        state = _make_state_with_character(char)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        embed = call_args.kwargs.get("embed")
        assert embed is not None, "Expected embed in response"
        assert "Aldric" in embed.title, (
            f"Embed title should contain character name, got: {embed.title}"
        )

    @pytest.mark.asyncio
    async def test_embed_shows_items(self):
        """Embed includes an inventory/items section listing carried items."""
        from sidequest.game.item import Item, ItemCategory

        from sidequest.discord.commands.inventory import inventory_command

        char = _make_character(
            name="Aldric",
            inventory=_make_inventory(
                items=[
                    Item(name="Healing Potion", category=ItemCategory.CONSUMABLE),
                    Item(name="Rope", category=ItemCategory.TOOL),
                ],
            ),
        )
        state = _make_state_with_character(char)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        embed = call_args.kwargs.get("embed")
        assert embed is not None

        # Check embed fields or description for item names
        embed_text = str(embed.to_dict())
        assert "Healing Potion" in embed_text, (
            f"Embed should list 'Healing Potion', got: {embed_text}"
        )
        assert "Rope" in embed_text, (
            f"Embed should list 'Rope', got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_embed_shows_equipment(self):
        """Embed includes an equipment section for equipped items."""
        from sidequest.game.item import Item, ItemCategory

        from sidequest.discord.commands.inventory import inventory_command

        sword = Item(name="Iron Sword", category=ItemCategory.WEAPON)
        shield = Item(name="Wooden Shield", category=ItemCategory.ARMOR)
        char = _make_character(
            name="Aldric",
            inventory=_make_inventory(items=[sword, shield]),
        )
        state = _make_state_with_character(char)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        embed = call_args.kwargs.get("embed")
        assert embed is not None

        embed_text = str(embed.to_dict())
        assert "Iron Sword" in embed_text, (
            f"Embed should show equipped weapon, got: {embed_text}"
        )
        assert "Wooden Shield" in embed_text, (
            f"Embed should show equipped armor, got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_embed_shows_currency(self):
        """Embed includes a currency section showing gold totals."""
        from sidequest.discord.commands.inventory import inventory_command

        char = _make_character(
            name="Aldric",
            inventory=_make_inventory(gold=42),
        )
        state = _make_state_with_character(char)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        embed = call_args.kwargs.get("embed")
        assert embed is not None

        embed_text = str(embed.to_dict())
        assert "42" in embed_text, (
            f"Embed should show gold amount (42), got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_embed_shows_unstructured_items(self):
        """Embed includes unstructured (bare string) inventory items."""
        from sidequest.discord.commands.inventory import inventory_command

        char = _make_character(
            name="Aldric",
            inventory=_make_inventory(
                unstructured=["a dusty map", "dried rations"],
            ),
        )
        state = _make_state_with_character(char)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        embed = call_args.kwargs.get("embed")
        assert embed is not None

        embed_text = str(embed.to_dict())
        assert "dusty map" in embed_text, (
            f"Embed should list unstructured item, got: {embed_text}"
        )


# ---------------------------------------------------------------------------
# AC5: Edge cases
# ---------------------------------------------------------------------------


class TestInventoryEdgeCases:
    """AC5: Edge cases — no character, empty inventory."""

    @pytest.mark.asyncio
    async def test_no_active_character(self):
        """When user has no character, return a helpful error message."""
        from sidequest.game.state import GameState

        from sidequest.discord.commands.inventory import inventory_command

        state = GameState(characters=[])
        interaction = _mock_interaction(user_name="Unknown")

        await inventory_command(interaction, state=state)

        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        msg = str(call_args).lower()
        assert any(
            phrase in msg
            for phrase in ["no character", "no active", "not found", "don't have"]
        ), f"Should show helpful error for missing character, got: {msg}"

    @pytest.mark.asyncio
    async def test_no_game_state(self):
        """When no game state exists, return an error message."""
        from sidequest.discord.commands.inventory import inventory_command

        interaction = _mock_interaction()

        await inventory_command(interaction, state=None)

        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        msg = str(call_args).lower()
        assert any(
            phrase in msg
            for phrase in ["no game", "no active", "no session", "start"]
        ), f"Should show error for missing game state, got: {msg}"

    @pytest.mark.asyncio
    async def test_empty_inventory(self):
        """Character with empty inventory shows a graceful message."""
        from sidequest.discord.commands.inventory import inventory_command

        char = _make_character(
            name="Aldric",
            inventory=_make_inventory(),  # empty
        )
        state = _make_state_with_character(char)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        assert call_args is not None, "Should still send a response for empty inventory"

        embed_or_msg = str(call_args).lower()
        # Should not error; should still produce a response mentioning the character
        assert "aldric" in embed_or_msg, (
            f"Empty inventory response should still name the character, got: {embed_or_msg}"
        )


# ---------------------------------------------------------------------------
# AC6: Ephemeral response
# ---------------------------------------------------------------------------


class TestInventoryEphemeral:
    """AC6: Response is ephemeral — only visible to the requesting player."""

    @pytest.mark.asyncio
    async def test_response_is_ephemeral(self):
        """Inventory response is sent with ephemeral=True."""
        from sidequest.discord.commands.inventory import inventory_command

        char = _make_character(name="Aldric")
        state = _make_state_with_character(char)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        assert call_args is not None
        kwargs = call_args.kwargs if call_args.kwargs else {}
        assert kwargs.get("ephemeral") is True, (
            f"Response should be ephemeral, got kwargs: {kwargs}"
        )


# ---------------------------------------------------------------------------
# Integration: embed structure validation
# ---------------------------------------------------------------------------


class TestInventoryEmbedStructure:
    """AC7: Integration test — verify full embed structure and content."""

    @pytest.mark.asyncio
    async def test_full_inventory_embed(self):
        """Full inventory with items, unstructured, and gold produces valid embed."""
        from sidequest.game.item import Item, ItemCategory

        from sidequest.discord.commands.inventory import inventory_command

        char = _make_character(
            name="Aldric the Bold",
            inventory=_make_inventory(
                items=[
                    Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50),
                    Item(name="Leather Armor", category=ItemCategory.ARMOR, value=30),
                    Item(name="Healing Potion", category=ItemCategory.CONSUMABLE),
                ],
                unstructured=["a torn letter", "handful of herbs"],
                gold=75,
            ),
        )
        state = _make_state_with_character(char)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        call_args = (
            interaction.response.send_message.call_args
            or interaction.followup.send.call_args
        )
        embed = call_args.kwargs.get("embed")
        assert embed is not None, "Full inventory should produce an embed"

        embed_dict = embed.to_dict()
        embed_text = str(embed_dict)

        # Title should include character name
        assert "Aldric" in embed_dict.get("title", ""), (
            f"Title should include character name, got: {embed_dict.get('title')}"
        )

        # Should contain all items
        for item_name in ["Iron Sword", "Leather Armor", "Healing Potion"]:
            assert item_name in embed_text, (
                f"Embed should contain '{item_name}', got: {embed_text}"
            )

        # Should contain unstructured items
        assert "torn letter" in embed_text, (
            f"Embed should contain unstructured items, got: {embed_text}"
        )

        # Should show gold
        assert "75" in embed_text, (
            f"Embed should show gold amount, got: {embed_text}"
        )
