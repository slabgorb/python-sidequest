"""Character selection via DM conversation at session start."""

from __future__ import annotations

from sidequest.game.character import Character
from sidequest.game.state import GameState


class CharacterSelector:
    """Handles per-player character selection from the roster."""

    def __init__(self, state: GameState, user) -> None:
        self.state = state
        self.user = user
        self.wants_new: bool = False

    def available_characters(self) -> list[Character]:
        """Return characters that are not yet assigned to a player."""
        return [c for c in self.state.characters if not c.player_name]

    async def handle_response(self, text: str) -> Character | str | None:
        """Process a player's selection response.

        Returns:
            - A Character if a valid existing character was selected
            - "CREATE_NEW" if the player wants to create a new character
            - None if the input was invalid
        """
        stripped = text.strip().lower()

        if stripped in ("new", "create"):
            self.wants_new = True
            return "CREATE_NEW"

        available = self.available_characters()

        # Try numeric selection
        try:
            idx = int(stripped) - 1
            if 0 <= idx < len(available):
                return available[idx]
        except ValueError:
            pass

        # Try name match (case-insensitive)
        for char in available:
            if char.name.lower() == stripped:
                return char

        # Invalid selection
        await self.user.send("Invalid selection. Please try again.")
        return None

    async def confirm_selection(self, character: Character) -> None:
        """Assign the character to the player and send confirmation."""
        character.player_name = self.user.display_name
        await self.user.send(f"You are now playing as **{character.name}**!")


async def start_character_selection(bot, guild, state: GameState) -> None:
    """DM each tracked player to select a character."""
    if not bot.players:
        return

    for player_id in bot.players:
        user = await guild.fetch_member(player_id)
        selector = CharacterSelector(state, user)
        available = selector.available_characters()

        lines = ["**Select your character:**\n"]
        for i, char in enumerate(available, 1):
            lines.append(f"{i}. **{char.name}** — {char.char_class} ({char.race})")
        lines.append(
            "\nType a number, a character name, or **new** to create a new character."
        )

        await user.send("\n".join(lines))
