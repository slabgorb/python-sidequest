"""Tests for carry limit wiring into Discord — shop buy validation + inventory weight display.

Story 19-26: Wire inventory carry limits into Discord
RED phase — all tests MUST fail until implementation exists.

The carry limit validation system (InventoryRules.validate_add() in inventory_rules.py)
is fully built and tested but never wired into Discord item acquisition flows. This story
connects it to the shop buy flow and adds weight display to /inventory.

Acceptance criteria:
  AC1: Shop buy blocked when exceeding carry limit — clear error with weight info
  AC2: /inventory shows carry weight field (current/max)
  AC3: /inventory shows warning when >80% full
  AC4: Genre packs with no carry limit handled gracefully (no errors)
  AC5: Error message includes: current weight, limit, item weight, remaining capacity
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.inventory_rules import CarryLimitExceededError, InventoryRules
from sidequest.game.item import Inventory, Item, ItemCategory
from sidequest.game.npc import NPC, NPCRegistry
from sidequest.game.state import GameState
from sidequest.genre.models import InventoryPhilosophy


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


def _make_merchant(
    name: str = "Gareth the Smith",
    role: str = "merchant",
    disposition: int = 0,
    items: list[Item] | None = None,
    gold: int = 500,
) -> NPC:
    """Create a merchant NPC with inventory."""
    inv_items = [
        Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0),
        Item(name="Leather Armor", category=ItemCategory.ARMOR, value=30, weight=8.0),
        Item(name="Healing Potion", category=ItemCategory.CONSUMABLE, value=10, weight=0.5),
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


def _make_philosophy(carry_limit: int | None = 30) -> InventoryPhilosophy:
    """Create an InventoryPhilosophy with a specific carry limit."""
    return InventoryPhilosophy(carry_limit=carry_limit)


def _extract_response_text(interaction: MagicMock) -> str:
    """Extract the text content from whichever response method was called."""
    for mock_call in [
        interaction.response.send_message,
        interaction.response.edit_message,
        interaction.followup.send,
    ]:
        if mock_call.called:
            call_args = mock_call.call_args
            # Check positional args and keyword args for text content
            parts = []
            if call_args.args:
                parts.append(str(call_args.args[0]))
            if call_args.kwargs:
                for key in ("content", "embed"):
                    if key in call_args.kwargs:
                        parts.append(str(call_args.kwargs[key]))
            return " ".join(parts)
    return ""


def _extract_embed(interaction: MagicMock):
    """Extract the embed object from the response."""
    for mock_call in [
        interaction.response.send_message,
        interaction.response.edit_message,
        interaction.followup.send,
    ]:
        if mock_call.called:
            call_args = mock_call.call_args
            kwargs = call_args.kwargs if call_args.kwargs else {}
            if "embed" in kwargs:
                return kwargs["embed"]
    return None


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


def _embed_field_names(embed: object) -> list[str]:
    """Extract field names from a Discord embed."""
    if hasattr(embed, "fields"):
        return [field.name for field in embed.fields]
    return []


def _embed_field_by_name(embed: object, name: str) -> object | None:
    """Find an embed field by name (case-insensitive partial match)."""
    if hasattr(embed, "fields"):
        for field in embed.fields:
            if name.lower() in field.name.lower():
                return field
    return None


# ---------------------------------------------------------------------------
# AC1: Shop buy blocked when exceeding carry limit
# ---------------------------------------------------------------------------


class TestShopBuyCarryLimitBlocked:
    """AC1: handle_buy rejects purchases that would exceed carry limit."""

    @pytest.mark.asyncio
    async def test_buy_blocked_when_over_carry_limit(self) -> None:
        """Buying an item that would exceed carry limit shows error, not success."""
        from sidequest.discord.commands.shop import handle_buy

        # Player already carrying 28 kg of a 30 kg limit
        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        # Merchant sells a 5kg sword — would put player at 33 > 30
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        # Item should NOT be in player inventory
        assert "Iron Sword" not in player.inventory, (
            "Player should not receive item when carry limit exceeded"
        )

    @pytest.mark.asyncio
    async def test_buy_blocked_gold_not_deducted(self) -> None:
        """When carry limit blocks a purchase, gold is not deducted."""
        from sidequest.discord.commands.shop import handle_buy

        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        assert player.inventory.gold == 200, (
            f"Gold should not be deducted on carry limit block, got: {player.inventory.gold}"
        )

    @pytest.mark.asyncio
    async def test_buy_blocked_sends_error_message(self) -> None:
        """When carry limit blocks purchase, a clear error message is sent."""
        from sidequest.discord.commands.shop import handle_buy

        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        response = _extract_response_text(interaction)
        assert response, "Should send a response when carry limit blocks purchase"
        response_lower = response.lower()
        # Should mention weight/carry/limit — not be a Python traceback
        assert any(
            phrase in response_lower
            for phrase in ["carry", "weight", "heavy", "limit", "encumbered", "capacity"]
        ), f"Error should reference carry limit, got: {response}"

    @pytest.mark.asyncio
    async def test_buy_blocked_is_not_traceback(self) -> None:
        """Error message should be user-friendly, not a Python traceback."""
        from sidequest.discord.commands.shop import handle_buy

        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        response = _extract_response_text(interaction)
        assert "Traceback" not in response, (
            f"Error should be user-friendly, not a traceback: {response}"
        )
        assert "CarryLimitExceededError" not in response, (
            f"Error should not expose exception class name: {response}"
        )

    @pytest.mark.asyncio
    async def test_buy_at_exact_limit_succeeds(self) -> None:
        """Buying an item that brings weight exactly to the limit should succeed."""
        from sidequest.discord.commands.shop import handle_buy

        # Player at 25 kg, buying 5 kg item → exactly 30 kg limit
        existing_item = Item(name="Existing Pack", category=ItemCategory.MISC, weight=25.0)
        player = _make_player(gold=200, items=[existing_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        assert "Iron Sword" in player.inventory, (
            "Player should receive item when purchase hits exact carry limit"
        )

    @pytest.mark.asyncio
    async def test_buy_under_limit_still_works(self) -> None:
        """Normal buy within carry limit should still succeed (no regression)."""
        from sidequest.discord.commands.shop import handle_buy

        # Player at 5 kg, well under 30 kg limit
        light_item = Item(name="Light Trinket", category=ItemCategory.MISC, weight=5.0)
        player = _make_player(gold=200, items=[light_item])
        merchant = _make_merchant(
            items=[Item(name="Healing Potion", category=ItemCategory.CONSUMABLE, value=10, weight=0.5)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Healing Potion",
        )

        assert "Healing Potion" in player.inventory, (
            "Normal buy should succeed when under carry limit"
        )


# ---------------------------------------------------------------------------
# AC5: Error message includes weight details
# ---------------------------------------------------------------------------


class TestCarryLimitErrorDetails:
    """AC5: Error message includes current weight, limit, item weight, remaining capacity."""

    @pytest.mark.asyncio
    async def test_error_shows_current_weight(self) -> None:
        """Error message shows the player's current carry weight."""
        from sidequest.discord.commands.shop import handle_buy

        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        response = _extract_response_text(interaction)
        assert "28" in response, (
            f"Error should show current weight (28), got: {response}"
        )

    @pytest.mark.asyncio
    async def test_error_shows_carry_limit(self) -> None:
        """Error message shows the carry limit."""
        from sidequest.discord.commands.shop import handle_buy

        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        response = _extract_response_text(interaction)
        assert "30" in response, (
            f"Error should show carry limit (30), got: {response}"
        )

    @pytest.mark.asyncio
    async def test_error_shows_item_weight(self) -> None:
        """Error message shows the weight of the item being purchased."""
        from sidequest.discord.commands.shop import handle_buy

        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        response = _extract_response_text(interaction)
        assert "5" in response, (
            f"Error should show item weight (5), got: {response}"
        )

    @pytest.mark.asyncio
    async def test_error_shows_remaining_capacity(self) -> None:
        """Error message shows how much more weight the player can carry."""
        from sidequest.discord.commands.shop import handle_buy

        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        response = _extract_response_text(interaction)
        # Remaining capacity: 30 - 28 = 2
        assert "2" in response, (
            f"Error should show remaining capacity (2), got: {response}"
        )

    @pytest.mark.asyncio
    async def test_error_suggests_selling_items(self) -> None:
        """Error message suggests selling items to free up capacity."""
        from sidequest.discord.commands.shop import handle_buy

        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        response = _extract_response_text(interaction).lower()
        assert any(
            phrase in response
            for phrase in ["sell", "drop", "lighten", "free up", "reduce"]
        ), f"Error should suggest selling/dropping items, got: {response}"

    @pytest.mark.asyncio
    async def test_error_is_ephemeral(self) -> None:
        """Carry limit error response is ephemeral (only visible to buyer)."""
        from sidequest.discord.commands.shop import handle_buy

        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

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
                        f"Carry limit error should be ephemeral, got: {kwargs}"
                    )
                    break
        else:
            pytest.fail("No response was sent for carry limit error")


# ---------------------------------------------------------------------------
# AC2: /inventory shows carry weight field
# ---------------------------------------------------------------------------


class TestInventoryWeightDisplay:
    """AC2: /inventory embed shows carry weight (current/max)."""

    @pytest.mark.asyncio
    async def test_inventory_shows_carry_weight_field(self) -> None:
        """/inventory embed has a field showing carry weight."""
        from sidequest.discord.commands.inventory import inventory_command

        items = [
            Item(name="Iron Sword", category=ItemCategory.WEAPON, weight=5.0, value=50),
            Item(name="Leather Armor", category=ItemCategory.ARMOR, weight=8.0, value=30),
        ]
        player = _make_player(gold=100, items=items)
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        embed = _extract_embed(interaction)
        assert embed is not None, "Should produce an embed"

        field_names = _embed_field_names(embed)
        field_names_lower = [n.lower() for n in field_names]
        assert any(
            "weight" in name or "carry" in name
            for name in field_names_lower
        ), f"Embed should have a weight/carry field, got fields: {field_names}"

    @pytest.mark.asyncio
    async def test_carry_weight_shows_current_and_max(self) -> None:
        """Carry weight field shows format like 'X / Y kg'."""
        from sidequest.discord.commands.inventory import inventory_command

        items = [
            Item(name="Iron Sword", category=ItemCategory.WEAPON, weight=5.0, value=50),
            Item(name="Shield", category=ItemCategory.ARMOR, weight=10.0, value=40),
        ]
        player = _make_player(gold=100, items=items)
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        embed = _extract_embed(interaction)
        assert embed is not None

        weight_field = _embed_field_by_name(embed, "weight") or _embed_field_by_name(embed, "carry")
        assert weight_field is not None, "Should have a weight/carry field"

        field_value = weight_field.value
        # Should contain current weight (15) and limit (30)
        assert "15" in field_value, (
            f"Weight field should show current weight (15), got: {field_value}"
        )
        assert "30" in field_value, (
            f"Weight field should show carry limit (30), got: {field_value}"
        )

    @pytest.mark.asyncio
    async def test_carry_weight_before_currency(self) -> None:
        """Carry weight field appears before the currency field."""
        from sidequest.discord.commands.inventory import inventory_command

        items = [Item(name="Torch", category=ItemCategory.TOOL, weight=1.0)]
        player = _make_player(gold=50, items=items)
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        embed = _extract_embed(interaction)
        assert embed is not None

        field_names = _embed_field_names(embed)
        field_names_lower = [n.lower() for n in field_names]

        weight_idx = None
        currency_idx = None
        for i, name in enumerate(field_names_lower):
            if "weight" in name or "carry" in name:
                weight_idx = i
            if "currency" in name or "gold" in name:
                currency_idx = i

        assert weight_idx is not None, (
            f"Should have a weight field, got: {field_names}"
        )
        assert currency_idx is not None, (
            f"Should have a currency field, got: {field_names}"
        )
        assert weight_idx < currency_idx, (
            f"Weight field (idx={weight_idx}) should appear before currency (idx={currency_idx})"
        )

    @pytest.mark.asyncio
    async def test_empty_inventory_shows_zero_weight(self) -> None:
        """Empty inventory shows 0 / limit for carry weight."""
        from sidequest.discord.commands.inventory import inventory_command

        player = _make_player(gold=0, items=[])
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        embed = _extract_embed(interaction)
        assert embed is not None

        embed_text = _embed_full_text(embed)
        # Should show 0 weight even when empty
        assert "0" in embed_text, (
            f"Empty inventory should show 0 weight, got: {embed_text}"
        )


# ---------------------------------------------------------------------------
# AC3: /inventory shows warning when >80% full
# ---------------------------------------------------------------------------


class TestInventoryWeightWarning:
    """AC3: /inventory shows warning when weight > 80% of carry limit."""

    @pytest.mark.asyncio
    async def test_warning_at_85_percent(self) -> None:
        """Inventory at 85% capacity shows a warning field."""
        from sidequest.discord.commands.inventory import inventory_command

        # 25.5 / 30 = 85%
        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=25.5)
        player = _make_player(gold=10, items=[heavy_item])
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        embed = _extract_embed(interaction)
        assert embed is not None

        embed_text = _embed_full_text(embed)
        # Should contain a warning indicator
        assert any(
            indicator in embed_text
            for indicator in ["⚠️", "warning", "Warning", "heavy", "Heavy"]
        ), f"Embed should show weight warning at 85%, got: {embed_text}"

    @pytest.mark.asyncio
    async def test_warning_shows_percentage(self) -> None:
        """Warning field shows the percentage of carry capacity used."""
        from sidequest.discord.commands.inventory import inventory_command

        # 25.5 / 30 = 85%
        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=25.5)
        player = _make_player(gold=10, items=[heavy_item])
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        embed = _extract_embed(interaction)
        assert embed is not None

        embed_text = _embed_full_text(embed)
        assert "85" in embed_text, (
            f"Warning should show percentage (85%), got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_no_warning_at_50_percent(self) -> None:
        """Inventory at 50% capacity should NOT show a warning."""
        from sidequest.discord.commands.inventory import inventory_command

        # 15 / 30 = 50%
        medium_item = Item(name="Medium Pack", category=ItemCategory.MISC, weight=15.0)
        player = _make_player(gold=10, items=[medium_item])
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        embed = _extract_embed(interaction)
        assert embed is not None

        embed_text = _embed_full_text(embed)
        assert "⚠️" not in embed_text, (
            f"Should NOT show warning at 50% capacity, got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_no_warning_at_exactly_80_percent(self) -> None:
        """Inventory at exactly 80% should NOT show a warning (threshold is >80%)."""
        from sidequest.discord.commands.inventory import inventory_command

        # 24 / 30 = exactly 80%
        item = Item(name="Medium Pack", category=ItemCategory.MISC, weight=24.0)
        player = _make_player(gold=10, items=[item])
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        embed = _extract_embed(interaction)
        assert embed is not None

        embed_text = _embed_full_text(embed)
        assert "⚠️" not in embed_text, (
            f"Should NOT show warning at exactly 80%, got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_warning_at_81_percent(self) -> None:
        """Inventory at 81% capacity shows a warning."""
        from sidequest.discord.commands.inventory import inventory_command

        # 24.3 / 30 = 81%
        item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=24.3)
        player = _make_player(gold=10, items=[item])
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        embed = _extract_embed(interaction)
        assert embed is not None

        embed_text = _embed_full_text(embed)
        assert "⚠️" in embed_text, (
            f"Should show warning at 81%, got: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_warning_at_100_percent(self) -> None:
        """Inventory at 100% capacity shows a warning."""
        from sidequest.discord.commands.inventory import inventory_command

        # 30 / 30 = 100%
        item = Item(name="Maxed Pack", category=ItemCategory.MISC, weight=30.0)
        player = _make_player(gold=10, items=[item])
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        embed = _extract_embed(interaction)
        assert embed is not None

        embed_text = _embed_full_text(embed)
        assert "⚠️" in embed_text, (
            f"Should show warning at 100% capacity, got: {embed_text}"
        )


# ---------------------------------------------------------------------------
# AC4: Genre packs with no carry limit handled gracefully
# ---------------------------------------------------------------------------


class TestNoCarryLimitGraceful:
    """AC4: Genre packs with carry_limit=None don't cause errors."""

    @pytest.mark.asyncio
    async def test_buy_with_no_carry_limit(self) -> None:
        """With no carry limit set, buying heavy items succeeds normally."""
        from sidequest.discord.commands.shop import handle_buy

        # Player with heavy inventory, but no carry limit in genre pack
        heavy_item = Item(name="Massive Boulder", category=ItemCategory.MISC, weight=500.0)
        player = _make_player(gold=200, items=[heavy_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        # With no carry limit, the purchase should go through
        assert "Iron Sword" in player.inventory, (
            "Should buy successfully when genre pack has no carry limit"
        )

    @pytest.mark.asyncio
    async def test_inventory_display_no_carry_limit(self) -> None:
        """With no carry limit, /inventory doesn't show limit or crash."""
        from sidequest.discord.commands.inventory import inventory_command

        items = [Item(name="Iron Sword", category=ItemCategory.WEAPON, weight=5.0, value=50)]
        player = _make_player(gold=100, items=items)
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        # Should not raise an error
        assert interaction.response.send_message.called, (
            "Should still send a response with no carry limit"
        )

    @pytest.mark.asyncio
    async def test_no_carry_limit_no_warning(self) -> None:
        """With no carry limit, no weight warning is shown regardless of weight."""
        from sidequest.discord.commands.inventory import inventory_command

        heavy_item = Item(name="Massive Boulder", category=ItemCategory.MISC, weight=999.0)
        player = _make_player(gold=10, items=[heavy_item])
        state = _make_game_state(player=player)
        interaction = _mock_interaction()

        await inventory_command(interaction, state=state)

        embed = _extract_embed(interaction)
        assert embed is not None

        embed_text = _embed_full_text(embed)
        assert "⚠️" not in embed_text, (
            f"Should NOT show weight warning with no carry limit, got: {embed_text}"
        )

    def test_inventory_rules_validate_skips_none_limit(self) -> None:
        """InventoryRules.validate_add() does nothing when carry_limit is None."""
        philosophy = _make_philosophy(carry_limit=None)
        rules = InventoryRules(philosophy)
        inventory = Inventory(
            items=[Item(name="Boulder", category=ItemCategory.MISC, weight=9999.0)]
        )
        new_item = Item(name="Another Boulder", category=ItemCategory.MISC, weight=9999.0)

        # Should not raise — confirm the existing behavior is correct
        rules.validate_add(inventory, new_item)


# ---------------------------------------------------------------------------
# Integration: InventoryRules wired through handle_buy
# ---------------------------------------------------------------------------


class TestInventoryRulesWiring:
    """Integration: handle_buy actually calls InventoryRules.validate_add()."""

    @pytest.mark.asyncio
    async def test_handle_buy_uses_validate_add(self) -> None:
        """handle_buy calls InventoryRules.validate_add() before executing transaction."""
        from unittest.mock import patch

        from sidequest.discord.commands.shop import handle_buy

        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        merchant = _make_merchant(
            items=[Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)]
        )
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        with patch.object(
            InventoryRules,
            "validate_add",
            side_effect=CarryLimitExceededError(
                "Adding 'Iron Sword' (weight 5.0) would exceed carry limit of 30 "
                "(current weight: 28.0)"
            ),
        ) as mock_validate:
            await handle_buy(
                interaction,
                state=state,
                merchant_name="Gareth the Smith",
                item_name="Iron Sword",
            )

            assert mock_validate.called, (
                "handle_buy should call InventoryRules.validate_add()"
            )

    @pytest.mark.asyncio
    async def test_merchant_item_not_removed_on_carry_limit_error(self) -> None:
        """When carry limit blocks buy, the merchant keeps the item."""
        from sidequest.discord.commands.shop import handle_buy

        heavy_item = Item(name="Heavy Pack", category=ItemCategory.MISC, weight=28.0)
        player = _make_player(gold=200, items=[heavy_item])
        sword = Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0)
        merchant = _make_merchant(items=[sword])
        state = _make_game_state(player=player, merchant=merchant)
        interaction = _mock_interaction()

        await handle_buy(
            interaction,
            state=state,
            merchant_name="Gareth the Smith",
            item_name="Iron Sword",
        )

        assert "Iron Sword" in merchant.inventory, (
            "Merchant should keep item when carry limit blocks the purchase"
        )
