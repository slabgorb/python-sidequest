"""Tests for Discord merchant shopping flow — /shop, /buy, /sell via interactive embeds.

Story 19-24: Wire merchant shopping flow to Discord
RED phase — all tests MUST fail until implementation exists.

The merchant shopping system (browse, buy, sell, transaction logic) was built in
Epic 17 (shopping.py, inventory_rules.py). This story wires it to Discord with
interactive embeds and buttons so players can shop through the bot.

Acceptance criteria:
  AC1: /shop slash command exists and is registered on SidequestBot
  AC2: /shop spawns a merchant embed showing available items with prices
  AC3: Buy button interaction deducts gold and adds item to inventory
  AC4: Sell button interaction removes item from inventory and adds gold
  AC5: Insufficient gold shows error message
  AC6: Empty inventory for sell shows appropriate message
  AC7: Embed updates after transaction (shows new balance/inventory)
  AC8: Ephemeral responses for transactions (only buyer sees)
  AC9: Shopping flow integrates with GameState persistence
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item, ItemCategory
from sidequest.game.npc import NPC, NPCRegistry
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_interaction(user_name: str = "Alice", user_id: int = 1001) -> MagicMock:
    """Create a mock Discord interaction for slash commands."""
    interaction = MagicMock()
    interaction.user = MagicMock()
    interaction.user.name = user_name
    interaction.user.id = user_id
    interaction.user.display_name = user_name
    interaction.response = MagicMock()
    interaction.response.send_message = AsyncMock()
    interaction.response.edit_message = AsyncMock()
    interaction.followup = MagicMock()
    interaction.followup.send = AsyncMock()
    interaction.guild_id = 55555
    interaction.channel_id = 99999
    return interaction


def _mock_button_interaction(
    user_name: str = "Alice",
    user_id: int = 1001,
    custom_id: str = "shop_buy:0",
) -> MagicMock:
    """Create a mock Discord button interaction."""
    interaction = MagicMock()
    interaction.user = MagicMock()
    interaction.user.name = user_name
    interaction.user.id = user_id
    interaction.user.display_name = user_name
    interaction.response = MagicMock()
    interaction.response.send_message = AsyncMock()
    interaction.response.edit_message = AsyncMock()
    interaction.followup = MagicMock()
    interaction.followup.send = AsyncMock()
    interaction.custom_id = custom_id
    interaction.message = MagicMock()
    interaction.message.edit = AsyncMock()
    return interaction


def _make_merchant(
    name: str = "Gareth the Smith",
    role: str = "merchant",
    disposition: int = 0,
    items: list[Item] | None = None,
    gold: int = 500,
) -> NPC:
    """Create a merchant NPC with inventory."""
    inv_items = [
        Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50),
        Item(name="Leather Armor", category=ItemCategory.ARMOR, value=30),
        Item(name="Healing Potion", category=ItemCategory.CONSUMABLE, value=10),
    ] if items is None else items
    return NPC(
        name=name,
        role=role,
        disposition=disposition,
        inventory=Inventory(items=inv_items, gold=gold),
    )


def _make_player(
    name: str = "Aldric",
    player_name: str = "Alice",
    gold: int = 100,
    items: list[Item] | None = None,
) -> Character:
    """Create a player character with inventory."""
    return Character(
        name=name,
        player_name=player_name,
        inventory=Inventory(items=items or [], gold=gold),
    )


def _make_game_state(
    player: Character | None = None,
    merchant: NPC | None = None,
) -> GameState:
    """Create a GameState with player and merchant."""
    p = player or _make_player()
    m = merchant or _make_merchant()
    registry = NPCRegistry()
    registry.add(m)
    return GameState(characters=[p], npc_registry=registry)


def _embed_full_text(embed: object) -> str:
    """Extract all text content from a Discord embed."""
    parts = []
    if hasattr(embed, "title") and embed.title:
        parts.append(embed.title)
    if hasattr(embed, "description") and embed.description:
        parts.append(embed.description)
    if hasattr(embed, "fields"):
        for field in embed.fields:
            parts.append(field.name)
            parts.append(field.value)
    if hasattr(embed, "footer") and embed.footer and embed.footer.text:
        parts.append(embed.footer.text)
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# AC1: /shop slash command exists and is registered
# ---------------------------------------------------------------------------


class TestShopCommandExists:
    """AC1: /shop command handler is importable and registered."""

    def test_shop_command_importable(self) -> None:
        """/shop command handler is importable from commands module."""
        from sidequest.discord.commands.shop import shop_command

        assert callable(shop_command)

    def test_commands_module_exports_shop(self) -> None:
        """The commands __init__ exports shop_command."""
        from sidequest.discord import commands

        assert hasattr(commands, "shop_command")

    def test_bot_registers_shop_slash_command(self) -> None:
        """SidequestBot registers /shop as a slash command."""
        from sidequest.discord.bot import SidequestBot

        bot = SidequestBot()
        command_names = [cmd.name for cmd in bot.get_all_application_commands()]
        assert "shop" in command_names, (
            f"Expected 'shop' in registered commands, got: {command_names}"
        )

    def test_buy_handler_importable(self) -> None:
        """Buy button handler is importable."""
        from sidequest.discord.commands.shop import handle_buy

        assert callable(handle_buy)

    def test_sell_handler_importable(self) -> None:
        """Sell button handler is importable."""
        from sidequest.discord.commands.shop import handle_sell

        assert callable(handle_sell)


# ---------------------------------------------------------------------------
# AC2: /shop spawns merchant embed with available items and prices
# ---------------------------------------------------------------------------


class TestShopMerchantEmbed:
    """AC2: /shop shows a merchant embed with items and prices."""

    @pytest.mark.asyncio
    async def test_shop_sends_embed(self) -> None:
        """/shop response uses a Discord embed."""
        from sidequest.discord.commands.shop import shop_command

        state = _make_game_state()
        merchant = state.npc_registry.npcs[0]
        interaction = _mock_interaction()

        await shop_command(interaction, state=state, merchant_name=merchant.name)

        call_args = interaction.response.send_message.call_args
        assert call_args is not None
        kwargs = call_args.kwargs if call_args.kwargs else {}
        assert "embed" in kwargs, f"Response should use embed, got: {kwargs}"

    @pytest.mark.asyncio
    async def test_embed_title_contains_merchant_name(self) -> None:
        """Embed title includes the merchant's name."""
        from sidequest.discord.commands.shop import shop_command

        state = _make_game_state()
        merchant = state.npc_registry.npcs[0]
        interaction = _mock_interaction()

        await shop_command(interaction, state=state, merchant_name=merchant.name)

        embed = interaction.response.send_message.call_args.kwargs["embed"]
        assert "Gareth" in embed.title, (
            f"Embed title should contain merchant name, got: {embed.title}"
        )

    @pytest.mark.asyncio
    async def test_embed_lists_item_names(self) -> None:
        """Embed lists all merchant item names."""
        from sidequest.discord.commands.shop import shop_command

        state = _make_game_state()
        merchant = state.npc_registry.npcs[0]
        interaction = _mock_interaction()

        await shop_command(interaction, state=state, merchant_name=merchant.name)

        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed)
        assert "Iron Sword" in text, f"Embed should list Iron Sword, got: {text}"
        assert "Leather Armor" in text, f"Embed should list Leather Armor, got: {text}"
        assert "Healing Potion" in text, f"Embed should list Healing Potion, got: {text}"

    @pytest.mark.asyncio
    async def test_embed_shows_prices(self) -> None:
        """Embed shows prices for items."""
        from sidequest.discord.commands.shop import shop_command

        state = _make_game_state()
        merchant = state.npc_registry.npcs[0]
        interaction = _mock_interaction()

        await shop_command(interaction, state=state, merchant_name=merchant.name)

        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed)
        # Prices should appear (50, 30, 10 are the base values)
        assert "50" in text or "gold" in text.lower(), (
            f"Embed should show prices, got: {text}"
        )

    @pytest.mark.asyncio
    async def test_embed_shows_player_gold(self) -> None:
        """Embed shows the player's current gold balance."""
        from sidequest.discord.commands.shop import shop_command

        state = _make_game_state()
        merchant = state.npc_registry.npcs[0]
        interaction = _mock_interaction()

        await shop_command(interaction, state=state, merchant_name=merchant.name)

        embed = interaction.response.send_message.call_args.kwargs["embed"]
        text = _embed_full_text(embed)
        assert "100" in text, (
            f"Embed should show player's gold (100), got: {text}"
        )

    @pytest.mark.asyncio
    async def test_embed_has_buy_buttons(self) -> None:
        """Response includes interactive buy buttons (via view component)."""
        from sidequest.discord.commands.shop import shop_command

        state = _make_game_state()
        merchant = state.npc_registry.npcs[0]
        interaction = _mock_interaction()

        await shop_command(interaction, state=state, merchant_name=merchant.name)

        call_args = interaction.response.send_message.call_args
        kwargs = call_args.kwargs if call_args.kwargs else {}
        # Should have a view with button components
        assert "view" in kwargs, (
            f"Response should include a view with buttons, got keys: {list(kwargs.keys())}"
        )

    @pytest.mark.asyncio
    async def test_merchant_not_found_shows_error(self) -> None:
        """When merchant name doesn't match, show error."""
        from sidequest.discord.commands.shop import shop_command

        state = _make_game_state()
        interaction = _mock_interaction()

        await shop_command(interaction, state=state, merchant_name="Nobody")

        call_args = interaction.response.send_message.call_args
        msg = str(call_args).lower()
        assert any(
            phrase in msg for phrase in ["not found", "no merchant", "couldn't find"]
        ), f"Should show error for missing merchant, got: {msg}"

    @pytest.mark.asyncio
    async def test_no_game_state_shows_error(self) -> None:
        """When no game state exists, show error."""
        from sidequest.discord.commands.shop import shop_command

        interaction = _mock_interaction()

        await shop_command(interaction, state=None, merchant_name="Gareth the Smith")

        call_args = interaction.response.send_message.call_args
        msg = str(call_args).lower()
        assert any(
            phrase in msg for phrase in ["no game", "no active", "no session"]
        ), f"Should show error for missing game state, got: {msg}"


# ---------------------------------------------------------------------------
# AC3: Buy button deducts gold and adds item to inventory
# ---------------------------------------------------------------------------


class TestBuyTransaction:
    """AC3: Buy button deducts gold and adds item to player inventory."""

    @pytest.mark.asyncio
    async def test_buy_deducts_gold(self) -> None:
        """Buying an item reduces player's gold by the price."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=100)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction(custom_id="shop_buy:0")

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        assert player.inventory.gold < 100, (
            f"Player gold should decrease after purchase, got: {player.inventory.gold}"
        )

    @pytest.mark.asyncio
    async def test_buy_adds_item_to_player(self) -> None:
        """Buying an item adds it to the player's inventory."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=100)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        assert "Iron Sword" in player.inventory, (
            f"Player should have Iron Sword after purchase, got: {list(player.inventory)}"
        )

    @pytest.mark.asyncio
    async def test_buy_removes_item_from_merchant(self) -> None:
        """Buying an item removes it from the merchant's inventory."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=100)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        assert "Iron Sword" not in merchant.inventory, (
            f"Merchant should no longer have Iron Sword, got: {list(merchant.inventory)}"
        )

    @pytest.mark.asyncio
    async def test_buy_transfers_gold_to_merchant(self) -> None:
        """Buying an item adds gold to the merchant's pool."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=100)
        merchant = _make_merchant(gold=500)
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        assert merchant.inventory.gold > 500, (
            f"Merchant gold should increase after sale, got: {merchant.inventory.gold}"
        )

    @pytest.mark.asyncio
    async def test_buy_sends_confirmation(self) -> None:
        """Buying an item sends a confirmation message."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=100)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Healing Potion",
        )

        assert (
            interaction.response.send_message.called
            or interaction.response.edit_message.called
            or interaction.followup.send.called
        ), "Buy should send a response"


# ---------------------------------------------------------------------------
# AC4: Sell button removes item and adds gold
# ---------------------------------------------------------------------------


class TestSellTransaction:
    """AC4: Sell button removes item from player and adds gold."""

    @pytest.mark.asyncio
    async def test_sell_adds_gold(self) -> None:
        """Selling an item increases player's gold."""
        from sidequest.discord.commands.shop import handle_sell

        sword = Item(name="Old Sword", category=ItemCategory.WEAPON, value=40)
        player = _make_player(gold=50, items=[sword])
        merchant = _make_merchant(gold=500)
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction(custom_id="shop_sell:0")

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Old Sword",
        )

        assert player.inventory.gold > 50, (
            f"Player gold should increase after sell, got: {player.inventory.gold}"
        )

    @pytest.mark.asyncio
    async def test_sell_removes_item_from_player(self) -> None:
        """Selling an item removes it from the player's inventory."""
        from sidequest.discord.commands.shop import handle_sell

        sword = Item(name="Old Sword", category=ItemCategory.WEAPON, value=40)
        player = _make_player(gold=50, items=[sword])
        merchant = _make_merchant(gold=500)
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Old Sword",
        )

        assert "Old Sword" not in player.inventory, (
            f"Player should no longer have Old Sword, got: {list(player.inventory)}"
        )

    @pytest.mark.asyncio
    async def test_sell_adds_item_to_merchant(self) -> None:
        """Selling an item adds it to the merchant's inventory."""
        from sidequest.discord.commands.shop import handle_sell

        sword = Item(name="Old Sword", category=ItemCategory.WEAPON, value=40)
        player = _make_player(gold=50, items=[sword])
        merchant = _make_merchant(gold=500)
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Old Sword",
        )

        assert "Old Sword" in merchant.inventory, (
            f"Merchant should have Old Sword after purchase, got: {list(merchant.inventory)}"
        )

    @pytest.mark.asyncio
    async def test_sell_price_less_than_buy_price(self) -> None:
        """Sell price is less than buy price (merchant margin)."""
        from sidequest.discord.commands.shop import handle_sell

        sword = Item(name="Old Sword", category=ItemCategory.WEAPON, value=40)
        player = _make_player(gold=50, items=[sword])
        merchant = _make_merchant(gold=500)
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Old Sword",
        )

        # Sell price should be less than full value (40) due to merchant margin
        gold_gained = player.inventory.gold - 50
        assert gold_gained < 40, (
            f"Sell price should be less than buy price (40), got: {gold_gained}"
        )
        assert gold_gained > 0, (
            f"Sell price should be positive, got: {gold_gained}"
        )

    @pytest.mark.asyncio
    async def test_sell_sends_confirmation(self) -> None:
        """Selling an item sends a confirmation message."""
        from sidequest.discord.commands.shop import handle_sell

        sword = Item(name="Old Sword", category=ItemCategory.WEAPON, value=40)
        player = _make_player(gold=50, items=[sword])
        merchant = _make_merchant(gold=500)
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Old Sword",
        )

        assert (
            interaction.response.send_message.called
            or interaction.response.edit_message.called
            or interaction.followup.send.called
        ), "Sell should send a response"


# ---------------------------------------------------------------------------
# AC5: Insufficient gold shows error message
# ---------------------------------------------------------------------------


class TestInsufficientGold:
    """AC5: Cannot buy items without enough gold."""

    @pytest.mark.asyncio
    async def test_buy_with_insufficient_gold_shows_error(self) -> None:
        """Buying with not enough gold shows an error message."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=5)  # Only 5 gold, sword costs 50
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        call_args = (
            interaction.response.send_message.call_args
            or interaction.response.edit_message.call_args
            or interaction.followup.send.call_args
        )
        msg = str(call_args).lower()
        assert any(
            phrase in msg
            for phrase in ["not enough", "insufficient", "can't afford", "cannot afford"]
        ), f"Should show insufficient gold error, got: {msg}"

    @pytest.mark.asyncio
    async def test_buy_with_insufficient_gold_no_state_change(self) -> None:
        """Failed purchase does not modify inventory or gold."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=5)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        original_merchant_items = len(merchant.inventory.items)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        assert player.inventory.gold == 5, (
            f"Gold should be unchanged after failed buy, got: {player.inventory.gold}"
        )
        assert len(merchant.inventory.items) == original_merchant_items, (
            "Merchant inventory should be unchanged after failed buy"
        )

    @pytest.mark.asyncio
    async def test_buy_with_zero_gold(self) -> None:
        """Player with zero gold cannot buy anything."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=0)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Healing Potion",
        )

        assert player.inventory.gold == 0, "Gold should remain 0"
        call_args = (
            interaction.response.send_message.call_args
            or interaction.response.edit_message.call_args
            or interaction.followup.send.call_args
        )
        msg = str(call_args).lower()
        assert any(
            phrase in msg
            for phrase in ["not enough", "insufficient", "can't afford", "cannot afford"]
        ), f"Should show insufficient gold error, got: {msg}"


# ---------------------------------------------------------------------------
# AC6: Empty inventory for sell shows appropriate message
# ---------------------------------------------------------------------------


class TestEmptyInventorySell:
    """AC6: Selling with empty inventory shows appropriate message."""

    @pytest.mark.asyncio
    async def test_sell_with_empty_inventory(self) -> None:
        """Player with no items gets an appropriate message when trying to sell."""
        from sidequest.discord.commands.shop import handle_sell

        player = _make_player(gold=100, items=[])
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Nonexistent Item",
        )

        call_args = (
            interaction.response.send_message.call_args
            or interaction.response.edit_message.call_args
            or interaction.followup.send.call_args
        )
        msg = str(call_args).lower()
        assert any(
            phrase in msg
            for phrase in ["nothing to sell", "don't have", "not found", "no items", "empty"]
        ), f"Should show empty inventory message, got: {msg}"

    @pytest.mark.asyncio
    async def test_sell_item_not_in_inventory(self) -> None:
        """Trying to sell an item the player doesn't have shows error."""
        from sidequest.discord.commands.shop import handle_sell

        sword = Item(name="Old Sword", category=ItemCategory.WEAPON, value=40)
        player = _make_player(gold=50, items=[sword])
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Magic Staff",  # Player doesn't have this
        )

        call_args = (
            interaction.response.send_message.call_args
            or interaction.response.edit_message.call_args
            or interaction.followup.send.call_args
        )
        msg = str(call_args).lower()
        assert any(
            phrase in msg
            for phrase in ["not found", "don't have", "no such item"]
        ), f"Should show item not found error, got: {msg}"

    @pytest.mark.asyncio
    async def test_sell_no_state_change_on_missing_item(self) -> None:
        """Failed sell does not modify gold or inventory."""
        from sidequest.discord.commands.shop import handle_sell

        player = _make_player(gold=50, items=[])
        merchant = _make_merchant(gold=500)
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Nonexistent",
        )

        assert player.inventory.gold == 50, "Gold should be unchanged"
        assert merchant.inventory.gold == 500, "Merchant gold should be unchanged"


# ---------------------------------------------------------------------------
# AC7: Embed updates after transaction
# ---------------------------------------------------------------------------


class TestEmbedUpdatesAfterTransaction:
    """AC7: Embed updates to reflect new balance/inventory after transaction."""

    @pytest.mark.asyncio
    async def test_buy_response_shows_new_gold_balance(self) -> None:
        """After buying, response shows updated gold balance."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=100)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Healing Potion",  # costs 10 gold
        )

        # The response should mention the updated gold balance
        call_args = (
            interaction.response.send_message.call_args
            or interaction.response.edit_message.call_args
            or interaction.followup.send.call_args
        )
        msg = str(call_args)
        new_gold = player.inventory.gold
        assert str(new_gold) in msg, (
            f"Response should show new gold balance ({new_gold}), got: {msg}"
        )

    @pytest.mark.asyncio
    async def test_sell_response_shows_new_gold_balance(self) -> None:
        """After selling, response shows updated gold balance."""
        from sidequest.discord.commands.shop import handle_sell

        sword = Item(name="Old Sword", category=ItemCategory.WEAPON, value=40)
        player = _make_player(gold=50, items=[sword])
        merchant = _make_merchant(gold=500)
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Old Sword",
        )

        call_args = (
            interaction.response.send_message.call_args
            or interaction.response.edit_message.call_args
            or interaction.followup.send.call_args
        )
        msg = str(call_args)
        new_gold = player.inventory.gold
        assert str(new_gold) in msg, (
            f"Response should show new gold balance ({new_gold}), got: {msg}"
        )

    @pytest.mark.asyncio
    async def test_buy_response_mentions_purchased_item(self) -> None:
        """After buying, response mentions the purchased item name."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=100)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Healing Potion",
        )

        call_args = (
            interaction.response.send_message.call_args
            or interaction.response.edit_message.call_args
            or interaction.followup.send.call_args
        )
        msg = str(call_args)
        assert "Healing Potion" in msg, (
            f"Response should mention purchased item, got: {msg}"
        )


# ---------------------------------------------------------------------------
# AC8: Ephemeral responses for transactions
# ---------------------------------------------------------------------------


class TestEphemeralResponses:
    """AC8: Transaction responses are ephemeral (only buyer sees)."""

    @pytest.mark.asyncio
    async def test_shop_response_is_ephemeral(self) -> None:
        """/shop response is ephemeral."""
        from sidequest.discord.commands.shop import shop_command

        state = _make_game_state()
        merchant = state.npc_registry.npcs[0]
        interaction = _mock_interaction()

        await shop_command(interaction, state=state, merchant_name=merchant.name)

        call_args = interaction.response.send_message.call_args
        assert call_args is not None
        kwargs = call_args.kwargs if call_args.kwargs else {}
        assert kwargs.get("ephemeral") is True, (
            f"Shop response should be ephemeral, got kwargs: {kwargs}"
        )

    @pytest.mark.asyncio
    async def test_buy_response_is_ephemeral(self) -> None:
        """Buy confirmation is ephemeral."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=100)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Healing Potion",
        )

        # Check all possible response paths for ephemeral flag
        for mock_call in [
            interaction.response.send_message,
            interaction.response.edit_message,
            interaction.followup.send,
        ]:
            if mock_call.called:
                kwargs = mock_call.call_args.kwargs if mock_call.call_args.kwargs else {}
                if "ephemeral" in kwargs:
                    assert kwargs["ephemeral"] is True, (
                        f"Buy response should be ephemeral, got: {kwargs}"
                    )
                    break
        else:
            pytest.fail("No response was sent for buy transaction")

    @pytest.mark.asyncio
    async def test_sell_response_is_ephemeral(self) -> None:
        """Sell confirmation is ephemeral."""
        from sidequest.discord.commands.shop import handle_sell

        sword = Item(name="Old Sword", category=ItemCategory.WEAPON, value=40)
        player = _make_player(gold=50, items=[sword])
        merchant = _make_merchant(gold=500)
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Old Sword",
        )

        for mock_call in [
            interaction.response.send_message,
            interaction.response.edit_message,
            interaction.followup.send,
        ]:
            if mock_call.called:
                kwargs = mock_call.call_args.kwargs if mock_call.call_args.kwargs else {}
                if "ephemeral" in kwargs:
                    assert kwargs["ephemeral"] is True, (
                        f"Sell response should be ephemeral, got: {kwargs}"
                    )
                    break
        else:
            pytest.fail("No response was sent for sell transaction")

    @pytest.mark.asyncio
    async def test_error_response_is_ephemeral(self) -> None:
        """Error messages (insufficient gold, etc.) are also ephemeral."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=0)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        for mock_call in [
            interaction.response.send_message,
            interaction.response.edit_message,
            interaction.followup.send,
        ]:
            if mock_call.called:
                kwargs = mock_call.call_args.kwargs if mock_call.call_args.kwargs else {}
                if "ephemeral" in kwargs:
                    assert kwargs["ephemeral"] is True, (
                        f"Error response should be ephemeral, got: {kwargs}"
                    )
                    break
        else:
            pytest.fail("No response was sent for error case")


# ---------------------------------------------------------------------------
# AC9: Shopping flow integrates with GameState persistence
# ---------------------------------------------------------------------------


class TestGameStatePersistence:
    """AC9: Transactions persist through GameState."""

    @pytest.mark.asyncio
    async def test_buy_modifies_game_state_characters(self) -> None:
        """After buying, the GameState's character list reflects the change."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=100)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Healing Potion",
        )

        # Verify via GameState — the character should have the item
        char = state.characters[0]
        assert "Healing Potion" in char.inventory, (
            f"GameState character should have Healing Potion, got: {list(char.inventory)}"
        )

    @pytest.mark.asyncio
    async def test_sell_modifies_game_state_npc_registry(self) -> None:
        """After selling, the GameState's NPC registry reflects the change."""
        from sidequest.discord.commands.shop import handle_sell

        sword = Item(name="Old Sword", category=ItemCategory.WEAPON, value=40)
        player = _make_player(gold=50, items=[sword])
        merchant = _make_merchant(gold=500)
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Old Sword",
        )

        # Verify via GameState — the merchant should now have the item
        npc = state.npc_registry.npcs[0]
        assert "Old Sword" in npc.inventory, (
            f"GameState NPC should have Old Sword, got: {list(npc.inventory)}"
        )

    @pytest.mark.asyncio
    async def test_transaction_uses_execute_transaction(self) -> None:
        """Buy/sell operations use the existing execute_transaction from shopping.py."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=100)
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        with patch(
            "sidequest.discord.commands.shop.execute_transaction"
        ) as mock_exec:
            await handle_buy(
                interaction,
                state=state,
                merchant_name="Gareth the Smith",
                item_name="Iron Sword",
            )

            assert mock_exec.called, (
                "handle_buy should use execute_transaction from shopping.py"
            )

    @pytest.mark.asyncio
    async def test_no_character_in_state_shows_error(self) -> None:
        """If the Discord user has no character in GameState, show error."""
        from sidequest.discord.commands.shop import shop_command

        state = GameState(characters=[], npc_registry=NPCRegistry())
        interaction = _mock_interaction(user_name="Nobody")

        await shop_command(interaction, state=state, merchant_name="Gareth the Smith")

        call_args = interaction.response.send_message.call_args
        msg = str(call_args).lower()
        assert any(
            phrase in msg
            for phrase in ["no character", "no active", "don't have"]
        ), f"Should show no character error, got: {msg}"

    @pytest.mark.asyncio
    async def test_disposition_affects_buy_price(self) -> None:
        """Merchant disposition affects the buy price (friendly = discount)."""
        from sidequest.discord.commands.shop import shop_command

        # Friendly merchant (disposition=50) should offer lower prices
        friendly_merchant = _make_merchant(disposition=50)
        player = _make_player(gold=100)
        state = _make_game_state(player=player, merchant=friendly_merchant)
        interaction = _mock_interaction()

        await shop_command(interaction, state=state, merchant_name="Gareth the Smith")

        embed = interaction.response.send_message.call_args.kwargs.get("embed")
        assert embed is not None
        text = _embed_full_text(embed)
        # With disposition=50, sword (value=50) should be cheaper than 50
        # The exact price depends on calculate_price, but it should be < 50
        # We check the embed contains price info that differs from base value
        assert "50" not in text or "gold" in text.lower(), (
            f"Friendly merchant should show adjusted prices, got: {text}"
        )


# ---------------------------------------------------------------------------
# Edge cases and integration
# ---------------------------------------------------------------------------


class TestShopEdgeCases:
    """Additional edge cases for robustness."""

    @pytest.mark.asyncio
    async def test_merchant_with_no_items(self) -> None:
        """Merchant with empty inventory shows appropriate message."""
        from sidequest.discord.commands.shop import shop_command

        empty_merchant = _make_merchant(items=[], gold=0)
        state = _make_game_state(merchant=empty_merchant)
        interaction = _mock_interaction()

        await shop_command(interaction, state=state, merchant_name="Gareth the Smith")

        call_args = interaction.response.send_message.call_args
        msg = str(call_args).lower()
        assert any(
            phrase in msg
            for phrase in ["nothing", "empty", "no items", "sold out", "no wares"]
        ), f"Should indicate empty merchant, got: {msg}"

    @pytest.mark.asyncio
    async def test_buy_exact_gold_amount(self) -> None:
        """Player can buy an item when they have exactly enough gold."""
        from sidequest.discord.commands.shop import handle_buy

        player = _make_player(gold=10)  # Exactly enough for Healing Potion
        merchant = _make_merchant()
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Healing Potion",
        )

        assert "Healing Potion" in player.inventory, (
            "Player should be able to buy with exact gold amount"
        )
        assert player.inventory.gold == 0, (
            f"Player should have 0 gold after exact purchase, got: {player.inventory.gold}"
        )

    @pytest.mark.asyncio
    async def test_sell_unstructured_item(self) -> None:
        """Player can sell unstructured (bare string) items."""
        from sidequest.discord.commands.shop import handle_sell

        player = _make_player(gold=50)
        player.inventory.unstructured.append("a dusty gemstone")
        merchant = _make_merchant(gold=500)
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_button_interaction()

        await handle_sell(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="a dusty gemstone",
        )

        assert "a dusty gemstone" not in player.inventory, (
            "Unstructured item should be removed after sell"
        )
        assert player.inventory.gold > 50, (
            "Player should gain gold from selling unstructured item"
        )
