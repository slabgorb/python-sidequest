"""Character Sheet Overlay — full character details on demand.

Story 4-9: A Textual Screen that displays detailed character information,
navigable with arrow keys and dismissible with Escape.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Static

from sidequest.game.character import Character


class CharacterSheetScreen(Screen):
    """Full-screen overlay showing a character's complete sheet."""

    BINDINGS = [
        Binding("escape", "dismiss_sheet", "Close"),
        Binding("right", "next_character", "Next"),
        Binding("left", "prev_character", "Previous"),
    ]

    DEFAULT_CSS = """
    CharacterSheetScreen {
        align: center middle;
    }

    #character-sheet {
        width: 80%;
        height: 90%;
        border: solid $primary;
        background: $surface;
        color: $text;
        padding: 1 2;
        overflow-y: auto;
    }
    """

    def __init__(
        self,
        characters: list[Character],
        index: int = 0,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._characters = characters
        self._index = index

    def compose(self) -> ComposeResult:
        yield Static(self._render_sheet(), id="character-sheet")

    def get_display_text(self) -> str:
        """Return the current character sheet text for testing."""
        return self._render_sheet()

    def _render_sheet(self) -> str:
        """Render the current character as formatted text."""
        if not self._characters:
            return "No party members"

        char = self._characters[self._index]
        nav = f"  ({self._index + 1}/{len(self._characters)})"

        sections: list[str] = []

        # Header
        sections.append(f"[bold]{char.name}[/bold]{nav}")
        sections.append(f"{char.race} {char.char_class}  Level {char.level}")
        sections.append("")

        # Stats
        sections.append("[bold]Stats[/bold]")
        sections.append(f"  HP: {char.hp}/{char.max_hp}")
        sections.append(f"  AC: {char.ac}")
        sections.append("")

        # Description
        if char.description:
            sections.append("[bold]Description[/bold]")
            sections.append(f"  {char.description}")
            sections.append("")

        # Backstory
        if char.backstory:
            sections.append("[bold]Backstory[/bold]")
            sections.append(f"  {char.backstory}")
            sections.append("")

        # Personality
        if char.personality:
            sections.append("[bold]Personality[/bold]")
            sections.append(f"  {char.personality}")
            sections.append("")

        # Gold
        if char.inventory.gold:
            sections.append(f"[bold]Gold:[/bold] {char.inventory.gold}")
            sections.append("")

        # Affinities
        if char.progression.affinities:
            tier_names = {0: "Unawakened", 1: "Novice", 2: "Adept", 3: "Master"}
            sections.append("[bold]Affinities[/bold]")
            for aff in char.progression.affinities:
                tier_label = tier_names.get(aff.tier, f"Tier {aff.tier}")
                sections.append(f"  {aff.name}: {tier_label}")
            sections.append("")

        # Inventory
        sections.append("[bold]Inventory[/bold]")
        if char.inventory:
            for item in char.inventory:
                sections.append(f"  - {item}")
        else:
            sections.append("  (empty)")
        sections.append("")

        # Milestones
        if char.progression.milestones:
            sections.append("[bold]Milestones[/bold]")
            for ms in char.progression.milestones[-5:]:  # show last 5
                sections.append(f"  - {ms}")
            if len(char.progression.milestones) > 5:
                sections.append(f"  [dim]...and {len(char.progression.milestones) - 5} more[/dim]")
            sections.append("")

        # Narrative state
        ns = char.narrative_state
        if ns.situation or ns.emotional_state or ns.goals:
            sections.append("[bold]Narrative State[/bold]")
            if ns.situation:
                sections.append(f"  Situation: {ns.situation}")
            if ns.emotional_state:
                sections.append(f"  Emotional: {ns.emotional_state}")
            if ns.goals:
                for goal in ns.goals:
                    sections.append(f"  Goal: {goal}")
            sections.append("")

        # Relationships
        if char.relationships:
            sections.append("[bold]Relationships[/bold]")
            for rel in char.relationships:
                sections.append(f"  {rel.target}: {rel.description}")
            sections.append("")

        # Navigation hint
        if len(self._characters) > 1:
            sections.append("[dim]← → navigate  Esc close[/dim]")
        else:
            sections.append("[dim]Esc close[/dim]")

        return "\n".join(sections)

    def _refresh_sheet(self) -> None:
        """Update the display widget with current character data."""
        sheet = self.query_one("#character-sheet", Static)
        sheet.update(self._render_sheet())

    def action_dismiss_sheet(self) -> None:
        """Close the character sheet overlay."""
        self.app.pop_screen()

    def action_next_character(self) -> None:
        """Navigate to the next party member (wraps around)."""
        if len(self._characters) <= 1:
            return
        self._index = (self._index + 1) % len(self._characters)
        self._refresh_sheet()

    def action_prev_character(self) -> None:
        """Navigate to the previous party member (wraps around)."""
        if len(self._characters) <= 1:
            return
        self._index = (self._index - 1) % len(self._characters)
        self._refresh_sheet()


class CharacterSheet:
    """Standalone character sheet renderer for a single character.

    Provides a non-Textual render path used in tests and non-UI contexts.
    """

    def __init__(self, character: Character) -> None:
        self._character = character

    def render(self) -> str:
        """Render the character's sheet as a plain text string."""
        char = self._character
        sections: list[str] = [
            f"[bold]{char.name}[/bold]",
            f"{char.race} {char.char_class}  Level {char.level}",
            "",
            f"HP: {char.hp}/{char.max_hp}  AC: {char.ac}",
            "",
            "[bold]Inventory[/bold]",
        ]
        if char.inventory:
            for item in char.inventory:
                sections.append(f"  - {item}")
        else:
            sections.append("  (empty)")
        return "\n".join(sections)
