"""Tests for character selection via DM conversation at session start.

Story 9-5: Character selection at session start via DM conversation
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: After /start loads a save, bot DMs each tracked player to select a character
  AC2: DM presents the roster of available (unassigned) characters from the save
  AC3: Player can select an existing character from the roster
  AC4: Player can choose to create a new character instead
  AC5: Selected character is assigned to the player (player_name linked to Discord user)
"""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_bot(**kwargs):
    """Create a SidequestBot instance for testing."""
    from sidequest.discord.bot import SidequestBot

    return SidequestBot(**kwargs)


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


def _mock_discord_user(name="Alice", user_id=1001, bot=False):
    """Create a mock Discord user that supports DMs."""
    user = MagicMock()
    user.name = name
    user.id = user_id
    user.bot = bot
    user.display_name = name
    # DM channel mock
    dm_channel = AsyncMock()
    dm_channel.send = AsyncMock()
    user.create_dm = AsyncMock(return_value=dm_channel)
    user.send = AsyncMock()
    return user


def _make_state_with_characters(characters=None):
    """Create a GameState with a roster of characters."""
    if characters is None:
        characters = [
            Character(name="Thorin", char_class="Fighter", race="Dwarf"),
            Character(name="Elara", char_class="Wizard", race="Elf"),
            Character(name="Bram", char_class="Rogue", race="Human"),
        ]
    return GameState(
        location="The tavern",
        time_of_day="evening",
        characters=characters,
    )


def _create_save_with_characters(tmp_path: Path, save_name: str = "latest"):
    """Create a save file with a roster of characters."""
    saves_dir = tmp_path / "saves"
    saves_dir.mkdir(exist_ok=True)
    state = _make_state_with_characters()
    save_path = saves_dir / f"{save_name}.json"
    state.save(save_path)
    return saves_dir


# ---------------------------------------------------------------------------
# AC1: Bot DMs each tracked player after /start
# ---------------------------------------------------------------------------


class TestCharacterSelectionDMSent:
    """AC1: After /start loads a save, bot DMs each tracked player."""

    @pytest.mark.asyncio
    async def test_start_session_dms_tracked_players(self, tmp_path):
        """After /start, each tracked player receives a DM."""
        from sidequest.discord.character_select import start_character_selection

        state = _make_state_with_characters()
        bot = _make_bot()
        bot.players = {1001, 1002}

        # Mock guild.fetch_member to return mock users
        alice = _mock_discord_user("Alice", 1001)
        bob = _mock_discord_user("Bob", 1002)
        guild = AsyncMock()
        guild.fetch_member = AsyncMock(
            side_effect=lambda uid: {1001: alice, 1002: bob}[uid]
        )

        await start_character_selection(bot, guild, state)

        # Both players should have been DM'd
        assert alice.send.called or alice.create_dm.called, "Alice should receive a DM"
        assert bob.send.called or bob.create_dm.called, "Bob should receive a DM"

    @pytest.mark.asyncio
    async def test_start_session_skips_zero_players(self, tmp_path):
        """If no players are tracked, no DMs are sent."""
        from sidequest.discord.character_select import start_character_selection

        state = _make_state_with_characters()
        bot = _make_bot()
        bot.players = set()

        guild = AsyncMock()
        await start_character_selection(bot, guild, state)

        guild.fetch_member.assert_not_called()

    @pytest.mark.asyncio
    async def test_dm_sent_per_player_not_broadcast(self):
        """Each player gets an individual DM, not a channel broadcast."""
        from sidequest.discord.character_select import start_character_selection

        state = _make_state_with_characters()
        bot = _make_bot()
        bot.players = {1001, 1002}

        alice = _mock_discord_user("Alice", 1001)
        bob = _mock_discord_user("Bob", 1002)
        guild = AsyncMock()
        guild.fetch_member = AsyncMock(
            side_effect=lambda uid: {1001: alice, 1002: bob}[uid]
        )

        await start_character_selection(bot, guild, state)

        # Each user's send should be called individually
        alice_dm_count = alice.send.call_count
        bob_dm_count = bob.send.call_count
        assert alice_dm_count >= 1, "Alice should get at least one DM"
        assert bob_dm_count >= 1, "Bob should get at least one DM"


# ---------------------------------------------------------------------------
# AC2: DM presents available characters from the roster
# ---------------------------------------------------------------------------


class TestCharacterSelectionRosterPresentation:
    """AC2: DM presents the roster of available (unassigned) characters."""

    @pytest.mark.asyncio
    async def test_dm_lists_available_characters(self):
        """DM message includes the names of available characters."""
        from sidequest.discord.character_select import start_character_selection

        state = _make_state_with_characters()
        bot = _make_bot()
        bot.players = {1001}

        alice = _mock_discord_user("Alice", 1001)
        guild = AsyncMock()
        guild.fetch_member = AsyncMock(return_value=alice)

        await start_character_selection(bot, guild, state)

        # Check that the DM contains character names
        dm_content = " ".join(str(c) for c in alice.send.call_args_list).lower()
        assert "thorin" in dm_content, "DM should list Thorin"
        assert "elara" in dm_content, "DM should list Elara"
        assert "bram" in dm_content, "DM should list Bram"

    @pytest.mark.asyncio
    async def test_dm_excludes_already_assigned_characters(self):
        """Characters already assigned to a player are not shown to others."""
        from sidequest.discord.character_select import start_character_selection

        characters = [
            Character(name="Thorin", char_class="Fighter", player_name="Bob"),
            Character(name="Elara", char_class="Wizard"),
            Character(name="Bram", char_class="Rogue"),
        ]
        state = _make_state_with_characters(characters)
        bot = _make_bot()
        bot.players = {1001}

        alice = _mock_discord_user("Alice", 1001)
        guild = AsyncMock()
        guild.fetch_member = AsyncMock(return_value=alice)

        await start_character_selection(bot, guild, state)

        dm_content = " ".join(str(c) for c in alice.send.call_args_list).lower()
        assert "thorin" not in dm_content, (
            "Assigned character Thorin should not be offered"
        )
        assert "elara" in dm_content, "Unassigned Elara should be available"

    @pytest.mark.asyncio
    async def test_dm_shows_character_details(self):
        """DM includes class and race info, not just names."""
        from sidequest.discord.character_select import start_character_selection

        state = _make_state_with_characters()
        bot = _make_bot()
        bot.players = {1001}

        alice = _mock_discord_user("Alice", 1001)
        guild = AsyncMock()
        guild.fetch_member = AsyncMock(return_value=alice)

        await start_character_selection(bot, guild, state)

        dm_content = " ".join(str(c) for c in alice.send.call_args_list).lower()
        assert "fighter" in dm_content or "dwarf" in dm_content, (
            "DM should include class or race details"
        )

    @pytest.mark.asyncio
    async def test_empty_roster_still_offers_create(self):
        """If no characters exist in the save, player is offered to create one."""
        from sidequest.discord.character_select import start_character_selection

        state = GameState(location="The tavern")  # No characters
        bot = _make_bot()
        bot.players = {1001}

        alice = _mock_discord_user("Alice", 1001)
        guild = AsyncMock()
        guild.fetch_member = AsyncMock(return_value=alice)

        await start_character_selection(bot, guild, state)

        dm_content = " ".join(str(c) for c in alice.send.call_args_list).lower()
        assert any(word in dm_content for word in ["create", "new"]), (
            "Empty roster should still offer character creation"
        )


# ---------------------------------------------------------------------------
# AC3: Player can select an existing character
# ---------------------------------------------------------------------------


class TestCharacterSelectionChoice:
    """AC3: Player can select an existing character from the roster."""

    @pytest.mark.asyncio
    async def test_select_character_by_number(self):
        """Player replies with a number to select a character."""
        from sidequest.discord.character_select import CharacterSelector

        state = _make_state_with_characters()
        user = _mock_discord_user("Alice", 1001)
        selector = CharacterSelector(state, user)

        result = await selector.handle_response("1")

        assert result is not None, "Selecting '1' should return a character"
        assert result.name == "Thorin", (
            "Selection '1' should map to the first character"
        )

    @pytest.mark.asyncio
    async def test_select_character_by_name(self):
        """Player can type a character name to select it."""
        from sidequest.discord.character_select import CharacterSelector

        state = _make_state_with_characters()
        user = _mock_discord_user("Alice", 1001)
        selector = CharacterSelector(state, user)

        result = await selector.handle_response("Elara")

        assert result is not None, "Selecting by name should return a character"
        assert result.name == "Elara"

    @pytest.mark.asyncio
    async def test_invalid_selection_prompts_retry(self):
        """Invalid input returns None and sends error feedback."""
        from sidequest.discord.character_select import CharacterSelector

        state = _make_state_with_characters()
        user = _mock_discord_user("Alice", 1001)
        selector = CharacterSelector(state, user)

        result = await selector.handle_response("99")

        assert result is None, "Invalid selection should return None"
        assert user.send.called, "Should send error feedback to user"

    @pytest.mark.asyncio
    async def test_selection_is_case_insensitive(self):
        """Character name matching is case-insensitive."""
        from sidequest.discord.character_select import CharacterSelector

        state = _make_state_with_characters()
        user = _mock_discord_user("Alice", 1001)
        selector = CharacterSelector(state, user)

        result = await selector.handle_response("elara")

        assert result is not None
        assert result.name == "Elara"


# ---------------------------------------------------------------------------
# AC4: Player can choose to create a new character
# ---------------------------------------------------------------------------


class TestCreateNewCharacterOption:
    """AC4: Player can choose to create a new character instead of selecting."""

    @pytest.mark.asyncio
    async def test_create_option_presented_in_dm(self):
        """The DM includes an option to create a new character."""
        from sidequest.discord.character_select import start_character_selection

        state = _make_state_with_characters()
        bot = _make_bot()
        bot.players = {1001}

        alice = _mock_discord_user("Alice", 1001)
        guild = AsyncMock()
        guild.fetch_member = AsyncMock(return_value=alice)

        await start_character_selection(bot, guild, state)

        dm_content = " ".join(str(c) for c in alice.send.call_args_list).lower()
        assert any(word in dm_content for word in ["create", "new"]), (
            "DM should offer option to create a new character"
        )

    @pytest.mark.asyncio
    async def test_selecting_create_returns_sentinel(self):
        """Choosing 'create' or 'new' returns a sentinel indicating creation."""
        from sidequest.discord.character_select import CharacterSelector

        state = _make_state_with_characters()
        user = _mock_discord_user("Alice", 1001)
        selector = CharacterSelector(state, user)

        result = await selector.handle_response("new")

        # Should return a special sentinel (e.g., string "CREATE_NEW" or None with a flag)
        assert result == "CREATE_NEW" or (
            hasattr(selector, "wants_new") and selector.wants_new
        ), "Choosing 'new' should signal character creation"


# ---------------------------------------------------------------------------
# AC5: Selected character is assigned to the player
# ---------------------------------------------------------------------------


class TestCharacterAssignment:
    """AC5: Selected character is assigned to the player."""

    @pytest.mark.asyncio
    async def test_selected_character_gets_player_name(self):
        """After selection, the character's player_name is set to the Discord user."""
        from sidequest.discord.character_select import CharacterSelector

        state = _make_state_with_characters()
        user = _mock_discord_user("Alice", 1001)
        selector = CharacterSelector(state, user)

        result = await selector.handle_response("1")
        await selector.confirm_selection(result)

        # The character in the state should now have player_name set
        thorin = next(c for c in state.characters if c.name == "Thorin")
        assert thorin.player_name == "Alice" or thorin.player_name == "1001", (
            "Character should be assigned to the selecting player"
        )

    @pytest.mark.asyncio
    async def test_assigned_character_not_available_to_others(self):
        """Once a character is assigned, it doesn't appear for other players."""
        from sidequest.discord.character_select import CharacterSelector

        state = _make_state_with_characters()
        alice = _mock_discord_user("Alice", 1001)
        bob = _mock_discord_user("Bob", 1002)

        # Alice picks Thorin
        sel_alice = CharacterSelector(state, alice)
        thorin = await sel_alice.handle_response("1")
        await sel_alice.confirm_selection(thorin)

        # Bob should not see Thorin
        sel_bob = CharacterSelector(state, bob)
        available = sel_bob.available_characters()

        names = [c.name for c in available]
        assert "Thorin" not in names, (
            "Assigned character should not be available to others"
        )
        assert "Elara" in names, "Unassigned characters should still be available"

    @pytest.mark.asyncio
    async def test_assignment_persists_in_game_state(self):
        """Character assignment is reflected in the GameState object."""
        from sidequest.discord.character_select import CharacterSelector

        state = _make_state_with_characters()
        user = _mock_discord_user("Alice", 1001)
        selector = CharacterSelector(state, user)

        result = await selector.handle_response("Elara")
        await selector.confirm_selection(result)

        # Verify via the state's character list directly
        elara = next(c for c in state.characters if c.name == "Elara")
        assert elara.player_name != "", "Character should have player_name set in state"

    @pytest.mark.asyncio
    async def test_confirmation_dm_sent_after_selection(self):
        """Player receives a confirmation DM after selecting a character."""
        from sidequest.discord.character_select import CharacterSelector

        state = _make_state_with_characters()
        user = _mock_discord_user("Alice", 1001)
        selector = CharacterSelector(state, user)

        result = await selector.handle_response("1")
        await selector.confirm_selection(result)

        # User should get a confirmation message
        dm_content = " ".join(str(c) for c in user.send.call_args_list).lower()
        assert any(word in dm_content for word in ["thorin", "selected", "playing"]), (
            "Player should receive confirmation of their character selection"
        )


# ---------------------------------------------------------------------------
# Integration: character_select module exists and is importable
# ---------------------------------------------------------------------------


class TestCharacterSelectModule:
    """The character_select module is importable and has expected exports."""

    def test_module_importable(self):
        """sidequest.discord.character_select is importable."""
        from sidequest.discord import character_select

        assert character_select is not None

    def test_start_character_selection_callable(self):
        """start_character_selection is a callable async function."""
        from sidequest.discord.character_select import start_character_selection

        assert callable(start_character_selection)

    def test_character_selector_class_exists(self):
        """CharacterSelector class exists for per-player selection logic."""
        from sidequest.discord.character_select import CharacterSelector

        assert CharacterSelector is not None
