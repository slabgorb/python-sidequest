"""Tests for /equip, /use, /drop Discord slash commands.

Story 19-27: Wire /equip /use /drop item commands for Discord
RED phase — all tests MUST fail until implementation exists.

These commands wire existing item mechanics (Inventory.remove_item, find_by_name, etc.)
into Discord slash commands with ephemeral feedback.

Acceptance criteria:
  AC1: /equip equips a weapon or armor item — feedback confirms equip
  AC2: /use uses/consumes an item — item removed, feedback confirms use
  AC3: /drop drops an item from inventory — item removed, weight updated
  AC4: Error cases: item not found, wrong category, no session, no character
  AC5: All responses are ephemeral
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item, ItemCategory
from sidequest.game.npc import NPCRegistry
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


def _make_player(
    name: str = "Aldric",
    player_name: str = "Alice",
    gold: int = 100,
    items: list[Item] | None = None,
) -> Character:
    """Create a player character with optional inventory items."""
    inv_items = items if items is not None else [
        Item(name="Iron Sword", category=ItemCategory.WEAPON, value=50, weight=5.0),
        Item(name="Leather Armor", category=ItemCategory.ARMOR, value=30, weight=8.0),
        Item(name="Healing Potion", category=ItemCategory.CONSUMABLE, value=10, weight=0.5),
        Item(name="Lockpick Set", category=ItemCategory.TOOL, value=15, weight=0.2),
        Item(name="Old Compass", category=ItemCategory.MISC, value=5, weight=0.1),
    ]
    return Character(
        name=name,
        player_name=player_name,
        inventory=Inventory(items=inv_items, gold=gold),
    )


def _make_state(player: Character | None = None) -> GameState:
    """Create a GameState with a player character."""
    if player is None:
        player = _make_player()
    return GameState(
        session_id="test-session",
        characters=[player],
        npc_registry=NPCRegistry(),
    )


# ============================================================================
# AC1: /equip — equip a weapon or armor item
# ============================================================================


class TestEquipCommand:
    """Tests for the /equip slash command handler."""

    @pytest.mark.asyncio
    async def test_equip_weapon_success(self):
        """Equipping a weapon returns confirmation message."""
        from sidequest.discord.commands.items import equip_command

        interaction = _mock_interaction()
        state = _make_state()

        await equip_command(interaction, state=state, item_name="Iron Sword")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "Iron Sword" in text
        assert "equip" in text.lower()

    @pytest.mark.asyncio
    async def test_equip_armor_success(self):
        """Equipping armor returns confirmation message."""
        from sidequest.discord.commands.items import equip_command

        interaction = _mock_interaction()
        state = _make_state()

        await equip_command(interaction, state=state, item_name="Leather Armor")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "Leather Armor" in text

    @pytest.mark.asyncio
    async def test_equip_non_equippable_item_rejected(self):
        """Equipping a consumable/tool/misc item returns error."""
        from sidequest.discord.commands.items import equip_command

        interaction = _mock_interaction()
        state = _make_state()

        await equip_command(interaction, state=state, item_name="Healing Potion")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        # Should indicate the item can't be equipped
        assert "equip" in text.lower() or "cannot" in text.lower() or "can't" in text.lower()

    @pytest.mark.asyncio
    async def test_equip_item_not_found(self):
        """Equipping an item not in inventory returns error."""
        from sidequest.discord.commands.items import equip_command

        interaction = _mock_interaction()
        state = _make_state()

        await equip_command(interaction, state=state, item_name="Nonexistent Blade")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "not found" in text.lower() or "don't have" in text.lower()

    @pytest.mark.asyncio
    async def test_equip_no_session(self):
        """Equip with no active session returns session error."""
        from sidequest.discord.commands.items import equip_command

        interaction = _mock_interaction()

        await equip_command(interaction, state=None, item_name="Iron Sword")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "session" in text.lower() or "start" in text.lower()

    @pytest.mark.asyncio
    async def test_equip_no_character(self):
        """Equip with no matching character returns character error."""
        from sidequest.discord.commands.items import equip_command

        interaction = _mock_interaction(user_name="UnknownPlayer")
        state = _make_state()

        await equip_command(interaction, state=state, item_name="Iron Sword")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "character" in text.lower()

    @pytest.mark.asyncio
    async def test_equip_is_ephemeral(self):
        """Equip response must be ephemeral (private to player)."""
        from sidequest.discord.commands.items import equip_command

        interaction = _mock_interaction()
        state = _make_state()

        await equip_command(interaction, state=state, item_name="Iron Sword")

        call_kwargs = interaction.response.send_message.call_args
        assert call_kwargs is not None
        # Check keyword args for ephemeral=True
        _, kwargs = call_kwargs
        assert kwargs.get("ephemeral") is True, (
            "Equip response must be ephemeral to avoid leaking to other players"
        )


# ============================================================================
# AC2: /use — use/consume an item
# ============================================================================


class TestUseCommand:
    """Tests for the /use slash command handler."""

    @pytest.mark.asyncio
    async def test_use_consumable_success(self):
        """Using a consumable removes it from inventory and confirms."""
        from sidequest.discord.commands.items import use_command

        interaction = _mock_interaction()
        state = _make_state()
        player = state.characters[0]
        assert player.inventory.find_by_name("Healing Potion") is not None

        await use_command(interaction, state=state, item_name="Healing Potion")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "Healing Potion" in text
        # Item should be consumed (removed from inventory)
        assert player.inventory.find_by_name("Healing Potion") is None

    @pytest.mark.asyncio
    async def test_use_tool_success(self):
        """Using a tool (non-consumable use) provides feedback."""
        from sidequest.discord.commands.items import use_command

        interaction = _mock_interaction()
        state = _make_state()

        await use_command(interaction, state=state, item_name="Lockpick Set")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "Lockpick Set" in text

    @pytest.mark.asyncio
    async def test_use_weapon_rejected(self):
        """Using a weapon (equippable, not usable) returns error."""
        from sidequest.discord.commands.items import use_command

        interaction = _mock_interaction()
        state = _make_state()

        await use_command(interaction, state=state, item_name="Iron Sword")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "use" in text.lower() or "cannot" in text.lower() or "equip" in text.lower()

    @pytest.mark.asyncio
    async def test_use_armor_rejected(self):
        """Using armor (equippable, not usable) returns error."""
        from sidequest.discord.commands.items import use_command

        interaction = _mock_interaction()
        state = _make_state()

        await use_command(interaction, state=state, item_name="Leather Armor")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "use" in text.lower() or "cannot" in text.lower() or "equip" in text.lower()

    @pytest.mark.asyncio
    async def test_use_item_not_found(self):
        """Using an item not in inventory returns error."""
        from sidequest.discord.commands.items import use_command

        interaction = _mock_interaction()
        state = _make_state()

        await use_command(interaction, state=state, item_name="Ghost Elixir")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "not found" in text.lower() or "don't have" in text.lower()

    @pytest.mark.asyncio
    async def test_use_no_session(self):
        """Use with no active session returns session error."""
        from sidequest.discord.commands.items import use_command

        interaction = _mock_interaction()

        await use_command(interaction, state=None, item_name="Healing Potion")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "session" in text.lower() or "start" in text.lower()

    @pytest.mark.asyncio
    async def test_use_no_character(self):
        """Use with no matching character returns character error."""
        from sidequest.discord.commands.items import use_command

        interaction = _mock_interaction(user_name="UnknownPlayer")
        state = _make_state()

        await use_command(interaction, state=state, item_name="Healing Potion")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "character" in text.lower()

    @pytest.mark.asyncio
    async def test_use_is_ephemeral(self):
        """Use response must be ephemeral."""
        from sidequest.discord.commands.items import use_command

        interaction = _mock_interaction()
        state = _make_state()

        await use_command(interaction, state=state, item_name="Healing Potion")

        call_kwargs = interaction.response.send_message.call_args
        assert call_kwargs is not None
        _, kwargs = call_kwargs
        assert kwargs.get("ephemeral") is True, (
            "Use response must be ephemeral to avoid leaking to other players"
        )

    @pytest.mark.asyncio
    async def test_use_consumable_reduces_weight(self):
        """Consuming an item should reduce total inventory weight."""
        from sidequest.discord.commands.items import use_command

        potion = Item(name="Heavy Potion", category=ItemCategory.CONSUMABLE, value=10, weight=2.0)
        player = _make_player(items=[potion])
        state = _make_state(player)

        weight_before = player.inventory.total_weight()
        assert weight_before == 2.0

        interaction = _mock_interaction()
        await use_command(interaction, state=state, item_name="Heavy Potion")

        assert player.inventory.total_weight() == 0.0


# ============================================================================
# AC3: /drop — drop an item from inventory
# ============================================================================


class TestDropCommand:
    """Tests for the /drop slash command handler."""

    @pytest.mark.asyncio
    async def test_drop_item_success(self):
        """Dropping an item removes it from inventory and confirms."""
        from sidequest.discord.commands.items import drop_command

        interaction = _mock_interaction()
        state = _make_state()
        player = state.characters[0]
        assert player.inventory.find_by_name("Old Compass") is not None

        await drop_command(interaction, state=state, item_name="Old Compass")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "Old Compass" in text
        # Item should be removed
        assert player.inventory.find_by_name("Old Compass") is None

    @pytest.mark.asyncio
    async def test_drop_weapon(self):
        """Dropping a weapon removes it from inventory."""
        from sidequest.discord.commands.items import drop_command

        interaction = _mock_interaction()
        state = _make_state()
        player = state.characters[0]

        await drop_command(interaction, state=state, item_name="Iron Sword")

        assert player.inventory.find_by_name("Iron Sword") is None
        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "Iron Sword" in text

    @pytest.mark.asyncio
    async def test_drop_reduces_weight(self):
        """Dropping an item reduces total inventory weight."""
        from sidequest.discord.commands.items import drop_command

        heavy_item = Item(name="Boulder", category=ItemCategory.MISC, value=0, weight=10.0)
        player = _make_player(items=[heavy_item])
        state = _make_state(player)

        assert player.inventory.total_weight() == 10.0

        interaction = _mock_interaction()
        await drop_command(interaction, state=state, item_name="Boulder")

        assert player.inventory.total_weight() == 0.0

    @pytest.mark.asyncio
    async def test_drop_unstructured_item(self):
        """Dropping an unstructured (bare string) item removes it."""
        from sidequest.discord.commands.items import drop_command

        player = _make_player(items=[])
        player.inventory.unstructured = ["rusty nail", "old bone"]
        state = _make_state(player)

        interaction = _mock_interaction()
        await drop_command(interaction, state=state, item_name="rusty nail")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "rusty nail" in text
        assert "rusty nail" not in player.inventory.unstructured

    @pytest.mark.asyncio
    async def test_drop_item_not_found(self):
        """Dropping an item not in inventory returns error."""
        from sidequest.discord.commands.items import drop_command

        interaction = _mock_interaction()
        state = _make_state()

        await drop_command(interaction, state=state, item_name="Phantom Ring")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "not found" in text.lower() or "don't have" in text.lower()

    @pytest.mark.asyncio
    async def test_drop_no_session(self):
        """Drop with no active session returns session error."""
        from sidequest.discord.commands.items import drop_command

        interaction = _mock_interaction()

        await drop_command(interaction, state=None, item_name="Iron Sword")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "session" in text.lower() or "start" in text.lower()

    @pytest.mark.asyncio
    async def test_drop_no_character(self):
        """Drop with no matching character returns character error."""
        from sidequest.discord.commands.items import drop_command

        interaction = _mock_interaction(user_name="UnknownPlayer")
        state = _make_state()

        await drop_command(interaction, state=state, item_name="Iron Sword")

        msg = interaction.response.send_message.call_args
        assert msg is not None
        text = str(msg)
        assert "character" in text.lower()

    @pytest.mark.asyncio
    async def test_drop_is_ephemeral(self):
        """Drop response must be ephemeral."""
        from sidequest.discord.commands.items import drop_command

        interaction = _mock_interaction()
        state = _make_state()

        await drop_command(interaction, state=state, item_name="Old Compass")

        call_kwargs = interaction.response.send_message.call_args
        assert call_kwargs is not None
        _, kwargs = call_kwargs
        assert kwargs.get("ephemeral") is True, (
            "Drop response must be ephemeral to avoid leaking to other players"
        )


# ============================================================================
# AC4: Error messages — clear, user-friendly, no tracebacks
# ============================================================================


class TestErrorMessageQuality:
    """Verify error messages are user-friendly (not Python tracebacks)."""

    @pytest.mark.asyncio
    async def test_equip_not_found_is_not_traceback(self):
        """Equip error for missing item must not contain Python traceback."""
        from sidequest.discord.commands.items import equip_command

        interaction = _mock_interaction()
        state = _make_state()

        await equip_command(interaction, state=state, item_name="Ghost Blade")

        msg = interaction.response.send_message.call_args
        text = str(msg)
        assert "Traceback" not in text
        assert "Error" not in text or "error" in text.lower()

    @pytest.mark.asyncio
    async def test_use_not_found_is_not_traceback(self):
        """Use error for missing item must not contain Python traceback."""
        from sidequest.discord.commands.items import use_command

        interaction = _mock_interaction()
        state = _make_state()

        await use_command(interaction, state=state, item_name="Ghost Elixir")

        msg = interaction.response.send_message.call_args
        text = str(msg)
        assert "Traceback" not in text

    @pytest.mark.asyncio
    async def test_drop_not_found_is_not_traceback(self):
        """Drop error for missing item must not contain Python traceback."""
        from sidequest.discord.commands.items import drop_command

        interaction = _mock_interaction()
        state = _make_state()

        await drop_command(interaction, state=state, item_name="Ghost Ring")

        msg = interaction.response.send_message.call_args
        text = str(msg)
        assert "Traceback" not in text


# ============================================================================
# AC5: All error responses are also ephemeral
# ============================================================================


class TestErrorEphemeral:
    """All error responses must also be ephemeral."""

    @pytest.mark.asyncio
    async def test_equip_error_is_ephemeral(self):
        """Equip error response for non-equippable item is ephemeral."""
        from sidequest.discord.commands.items import equip_command

        interaction = _mock_interaction()
        state = _make_state()

        await equip_command(interaction, state=state, item_name="Healing Potion")

        call_kwargs = interaction.response.send_message.call_args
        assert call_kwargs is not None
        _, kwargs = call_kwargs
        assert kwargs.get("ephemeral") is True

    @pytest.mark.asyncio
    async def test_use_error_is_ephemeral(self):
        """Use error response for non-usable item is ephemeral."""
        from sidequest.discord.commands.items import use_command

        interaction = _mock_interaction()
        state = _make_state()

        await use_command(interaction, state=state, item_name="Iron Sword")

        call_kwargs = interaction.response.send_message.call_args
        assert call_kwargs is not None
        _, kwargs = call_kwargs
        assert kwargs.get("ephemeral") is True

    @pytest.mark.asyncio
    async def test_drop_error_is_ephemeral(self):
        """Drop error response for missing item is ephemeral."""
        from sidequest.discord.commands.items import drop_command

        interaction = _mock_interaction()
        state = _make_state()

        await drop_command(interaction, state=state, item_name="Phantom Ring")

        call_kwargs = interaction.response.send_message.call_args
        assert call_kwargs is not None
        _, kwargs = call_kwargs
        assert kwargs.get("ephemeral") is True

    @pytest.mark.asyncio
    async def test_no_session_error_is_ephemeral(self):
        """No-session error is ephemeral across all commands."""
        from sidequest.discord.commands.items import (
            drop_command,
            equip_command,
            use_command,
        )

        for cmd in [equip_command, use_command, drop_command]:
            interaction = _mock_interaction()
            await cmd(interaction, state=None, item_name="anything")

            call_kwargs = interaction.response.send_message.call_args
            assert call_kwargs is not None, f"{cmd.__name__} did not send a message"
            _, kwargs = call_kwargs
            assert kwargs.get("ephemeral") is True, (
                f"{cmd.__name__} no-session error must be ephemeral"
            )


# ============================================================================
# Rule Coverage: Python lang-review checks
# ============================================================================


class TestRuleCompliance:
    """Tests enforcing lang-review rules on the new item command handlers."""

    @pytest.mark.asyncio
    async def test_no_silent_exceptions_in_equip(self):
        """Rule #1: equip_command must not swallow exceptions silently."""
        from sidequest.discord.commands.items import equip_command

        # If equip_command has a bare except or swallows errors,
        # this test catches it by verifying the response is meaningful
        interaction = _mock_interaction()
        state = _make_state()

        await equip_command(interaction, state=state, item_name="Iron Sword")

        # Must have called send_message (not silently failed)
        assert interaction.response.send_message.called
        msg = str(interaction.response.send_message.call_args)
        # Response should contain the item name (not empty/generic)
        assert "Iron Sword" in msg

    @pytest.mark.asyncio
    async def test_no_silent_exceptions_in_use(self):
        """Rule #1: use_command must not swallow exceptions silently."""
        from sidequest.discord.commands.items import use_command

        interaction = _mock_interaction()
        state = _make_state()

        await use_command(interaction, state=state, item_name="Healing Potion")

        assert interaction.response.send_message.called
        msg = str(interaction.response.send_message.call_args)
        assert "Healing Potion" in msg

    @pytest.mark.asyncio
    async def test_no_silent_exceptions_in_drop(self):
        """Rule #1: drop_command must not swallow exceptions silently."""
        from sidequest.discord.commands.items import drop_command

        interaction = _mock_interaction()
        state = _make_state()

        await drop_command(interaction, state=state, item_name="Old Compass")

        assert interaction.response.send_message.called
        msg = str(interaction.response.send_message.call_args)
        assert "Old Compass" in msg

    @pytest.mark.asyncio
    async def test_handlers_are_async(self):
        """Rule #9: All command handlers must be async functions."""
        from sidequest.discord.commands.items import (
            drop_command,
            equip_command,
            use_command,
        )
        import asyncio

        assert asyncio.iscoroutinefunction(equip_command), "equip_command must be async"
        assert asyncio.iscoroutinefunction(use_command), "use_command must be async"
        assert asyncio.iscoroutinefunction(drop_command), "drop_command must be async"
