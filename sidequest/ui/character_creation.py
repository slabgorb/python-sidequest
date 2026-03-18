"""Character Creation Screen — Textual UI for the CharacterBuilder state machine.

Walks the player through genre-defined scenes: name entry, narrative choices,
and a confirmation summary before beginning the adventure.
"""

from __future__ import annotations

from enum import Enum

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Input, Static

from sidequest.game.character_builder import CharacterBuilder
from sidequest.genre.models import GenrePack


class _Phase(str, Enum):
    NAME = "name"
    SCENE = "scene"
    CONFIRMATION = "confirmation"


class CharacterCreationScreen(Screen):
    """Full-screen character creation driven by genre pack scenes."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
    ]

    DEFAULT_CSS = """
    CharacterCreationScreen {
        align: center middle;
    }

    #creation-container {
        width: 85%;
        height: 90%;
        border: solid $primary;
        background: $surface;
        color: $text;
        padding: 1 2;
        overflow-y: auto;
    }

    #scene-title {
        text-style: bold;
        margin: 0 0 1 0;
    }

    #scene-narration {
        margin: 0 0 1 0;
    }

    #scene-progress {
        text-align: right;
        color: $text-muted;
        margin: 0 0 1 0;
    }

    #choices-container {
        height: auto;
    }

    .choice-btn {
        width: 100%;
        margin: 0 0 1 0;
    }

    #name-input, #freeform-input {
        margin: 1 0 0 0;
    }

    #char-summary {
        margin: 1 0;
    }

    #accept-btn {
        margin: 1 0 0 0;
    }

    #prev-btn {
        margin: 1 0 0 0;
    }
    """

    def __init__(self, genre_pack: GenrePack, **kwargs) -> None:
        super().__init__(**kwargs)
        self._genre_pack = genre_pack
        self._builder = CharacterBuilder(genre_pack)
        self._phase = _Phase.NAME
        self._scene_counter = 0  # ensures unique button IDs across renders

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="creation-container"):
            yield Static(
                "[bold]What is your character's name?[/bold]", id="scene-title"
            )
            yield Static("", id="scene-progress")
            yield Static("", id="scene-narration")
            yield Input(placeholder="Enter your name...", id="name-input")
            yield Vertical(id="choices-container")
            yield Input(
                placeholder="Or describe your own answer...", id="freeform-input"
            )
            yield Button("Previous", id="prev-btn", variant="default")
            yield Static("", id="char-summary")
            yield Button("Begin Adventure", id="accept-btn", variant="success")

    def on_mount(self) -> None:
        # Start in NAME phase — only show the name input
        self.query_one("#scene-progress").display = False
        self.query_one("#choices-container").display = False
        self.query_one("#freeform-input").display = False
        self.query_one("#prev-btn").display = False
        self.query_one("#char-summary").display = False
        self.query_one("#accept-btn").display = False
        self.query_one("#name-input", Input).focus()

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "name-input":
            await self._handle_name_submit(event.value)
        elif event.input.id == "freeform-input":
            await self._handle_freeform_submit(event.value)

    async def _handle_name_submit(self, name: str) -> None:
        if not name or not name.strip():
            return
        self._builder.set_name(name)
        self._builder.start()
        self._phase = _Phase.SCENE
        self.query_one("#name-input").display = False
        await self._render_scene()

    async def _handle_freeform_submit(self, text: str) -> None:
        if not text or not text.strip():
            return
        stripped = text.strip()
        scene = self._builder.current_scene

        # If the user typed a number, treat it as a choice selection
        if stripped.isdigit() and scene and scene.choices:
            index = int(stripped) - 1
            if 0 <= index < len(scene.choices):
                self._builder.apply_choice(index)
                self.query_one("#freeform-input", Input).value = ""
                await self._advance()
                return

        self._builder.apply_freeform(stripped)
        self.query_one("#freeform-input", Input).value = ""
        await self._advance()

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id == "accept-btn":
            self._accept_character()
        elif button_id == "prev-btn":
            scene = self._builder.revert_last_scene()
            if scene is not None:
                self._phase = _Phase.SCENE
                await self._render_scene()
        elif "-choice-" in button_id:
            # IDs are like "s1-choice-0", "s2-choice-1", etc.
            index = int(button_id.rsplit("-", 1)[1])
            self._builder.apply_choice(index)
            await self._advance()

    async def _advance(self) -> None:
        """Check builder state and render the next scene or confirmation."""
        scene = self._builder.current_scene
        if scene is None or (not scene.choices and not scene.allows_freeform):
            # Reached confirmation
            self._phase = _Phase.CONFIRMATION
            await self._render_confirmation()
        else:
            await self._render_scene()

    async def _render_scene(self) -> None:
        """Display the current scene's narration and choices."""
        scene = self._builder.current_scene
        if scene is None:
            self._phase = _Phase.CONFIRMATION
            await self._render_confirmation()
            return

        self.query_one("#scene-title", Static).update(f"[bold]{scene.title}[/bold]")

        total_scenes = len(self._builder.scenes)
        scene_num = self._builder.current_scene_index + 1
        self.query_one("#scene-progress", Static).update(
            f"Scene {scene_num} of {total_scenes}"
        )
        self.query_one("#scene-progress").display = True
        self.query_one("#scene-narration", Static).update(scene.narration.strip())

        # Rebuild choice buttons — use scene counter for unique IDs
        container = self.query_one("#choices-container")
        await container.remove_children()
        container.display = bool(scene.choices)

        self._scene_counter += 1
        prefix = f"s{self._scene_counter}"

        for i, choice in enumerate(scene.choices):
            btn = Button(
                f"{i + 1}. {choice.label} — {choice.description}",
                id=f"{prefix}-choice-{i}",
                classes="choice-btn",
            )
            container.mount(btn)

        # Freeform input
        freeform = self.query_one("#freeform-input", Input)
        freeform.display = scene.allows_freeform
        freeform.value = ""
        if scene.allows_freeform:
            freeform.focus()

        # Show "Previous" button if not on first scene
        self.query_one("#prev-btn").display = self._builder.current_scene_index > 0

        # Hide confirmation widgets
        self.query_one("#char-summary").display = False
        self.query_one("#accept-btn").display = False

    async def _render_confirmation(self) -> None:
        """Show the confirmation scene and character summary."""
        scene = self._builder.current_scene

        # Substitute template variables in confirmation narration
        if scene is not None:
            narration = scene.narration.replace("{name}", self._builder.name)
            narration = narration.replace("{race}", self._builder.race or "Human")
            narration = narration.replace(
                "{class}", self._builder.char_class or "Fighter"
            )
            self.query_one("#scene-title", Static).update(f"[bold]{scene.title}[/bold]")
            self.query_one("#scene-narration", Static).update(narration.strip())
        else:
            self.query_one("#scene-title", Static).update("[bold]Your Character[/bold]")

        # Generate stats and build
        self._builder.generate_stats()
        character = self._builder.build()
        self._character = character

        # Render summary
        lines = [
            f"[bold]{character.name}[/bold]",
            f"{character.race} {character.char_class}  Level {character.level}",
            f"HP: {character.hp}/{character.max_hp}",
            "",
        ]
        if character.backstory:
            lines.append(f"[bold]Backstory:[/bold] {character.backstory}")
        if character.personality:
            lines.append(f"[bold]Personality:[/bold] {character.personality}")

        if self._builder.stats:
            lines.append("")
            stats_str = "  ".join(f"{k}: {v}" for k, v in self._builder.stats.items())
            lines.append(f"[bold]Stats:[/bold] {stats_str}")

        self.query_one("#char-summary", Static).update("\n".join(lines))

        # Show confirmation widgets, hide scene widgets
        self.query_one("#scene-progress").display = False
        self.query_one("#choices-container").display = False
        self.query_one("#freeform-input").display = False
        self.query_one("#prev-btn").display = False
        self.query_one("#char-summary").display = True
        self.query_one("#accept-btn").display = True

    def _accept_character(self) -> None:
        """Dismiss the screen and return the completed character."""
        self.dismiss(self._character)

    def action_cancel(self) -> None:
        """Cancel character creation."""
        self.dismiss(None)
