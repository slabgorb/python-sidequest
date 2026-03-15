# E4: Terminal UI — Story-Level Technical Context

Reference: [E4-context.md](E4-context.md) for epic overview, layout wireframe, and design decisions.

---

## E4-1: Textual App Skeleton with CSS Layout (3 pts)

### Acceptance Criteria

- Running `sidequest` launches a Textual app that fills the terminal
- The screen is divided into 6 named regions: header, narrative, party_status, image, quest_log, input
- Each region shows a placeholder label identifying itself (e.g., "Narrative Panel")
- The layout matches the wireframe ratios from E4-context.md (narrative 65%/60%, party 35%/60%, image 65%/30%, quest_log 35%/30%, input 100%/10%)
- Pressing Ctrl+Q exits the app cleanly
- `textual>=0.80` is added to `pyproject.toml` dependencies

### Technical Design

Create `sidequest/ui/app.py` with a `SidequestApp(App)` class. Use Textual's CSS-in-Python via a `CSS` class variable or a companion `sidequest/ui/app.tcss` file (prefer the external TCSS file for maintainability).

```
sidequest/ui/
  __init__.py
  app.py          # SidequestApp(App) — top-level composition
  app.tcss        # Layout CSS
  widgets/
    __init__.py
```

**App class:**

```python
from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, Static, RichLog, Input
from textual.containers import Horizontal, Vertical

class SidequestApp(App):
    CSS_PATH = "app.tcss"
    BINDINGS = [("ctrl+q", "quit", "Quit")]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        with Horizontal(id="main-row"):
            with Vertical(id="left-col"):
                yield Static("Narrative Panel", id="narrative")
                yield Static("Image Panel", id="image")
            with Vertical(id="right-col"):
                yield Static("Party Status", id="party-status")
                yield Static("Quest Log", id="quest-log")
        yield Input(placeholder="What do you do?", id="player-input")
        yield Footer()
```

**TCSS layout:**

```css
#main-row {
    height: 1fr;
}
#left-col {
    width: 65%;
}
#right-col {
    width: 35%;
}
#narrative {
    height: 60%;
    border: heavy $primary;
}
#image {
    height: 40%;
    border: heavy $primary;
}
#party-status {
    height: 60%;
    border: heavy $primary;
}
#quest-log {
    height: 40%;
    border: heavy $primary;
}
#player-input {
    dock: bottom;
    height: 3;
}
```

**Entry point change:** Update `sidequest/main.py` so `main()` calls `SidequestApp().run()`. Keep the old REPL code available behind a `--classic` flag or remove it.

### Test Strategy

Use Textual's pilot testing framework:

```python
async def test_app_has_all_regions():
    async with SidequestApp().run_test() as pilot:
        app = pilot.app
        assert app.query_one("#narrative")
        assert app.query_one("#party-status")
        assert app.query_one("#image")
        assert app.query_one("#quest-log")
        assert app.query_one("#player-input")
```

- Assert all 6 region IDs are present in the DOM
- Assert Ctrl+Q triggers app exit
- Assert the app composes without exceptions on a default 80x24 terminal size

### Dependencies

None. This is the foundation story.

### Implementation Notes

- Textual `Header` widget can display the app title; override `title` and `sub_title` reactive properties to show location/time later (E4-5).
- Use `Horizontal` and `Vertical` containers, not `Grid`, for the two-column layout. Grid is overkill and harder to make responsive later.
- The `#image` region height uses `40%` of the left column (not 30% of full screen) because it sits inside `#left-col`. Adjust in TCSS based on visual testing.
- Add `textual[dev]` as a dev dependency for `textual run --dev` hot-reload during development.
- The `Footer` widget auto-renders bindings. It will show "Ctrl+Q Quit" for free.

---

## E4-2: Narrative Panel — RichLog with Auto-Scroll and Markup (3 pts)

### Acceptance Criteria

- The narrative region is a `RichLog` widget that accepts Rich markup text
- New narrative text auto-scrolls to the bottom
- Player can scroll up with PgUp/mouse wheel to read history, and auto-scroll resumes when they return to the bottom
- Rich markup renders correctly: bold, italic, colors, dice notation formatting
- A "thinking" indicator (spinner or animated dots) appears while waiting for agent response
- The panel has a visible border with title "Tale"

### Technical Design

Create `sidequest/ui/widgets/narrative_panel.py`:

```python
from textual.widgets import RichLog

class NarrativePanel(RichLog):
    """Scrollable narrative output with Rich markup support."""

    def __init__(self) -> None:
        super().__init__(highlight=True, markup=True, wrap=True, id="narrative")

    def add_narrative(self, text: str, agent: str = "narrator") -> None:
        """Add a narrative entry with optional agent tag."""
        prefix = f"[bold dim]\\[{agent.capitalize()}][/bold dim] "
        self.write(prefix + text)

    def show_thinking(self) -> None:
        self.write("[dim italic]The DM ponders...[/dim italic]")
```

Replace the `Static` placeholder from E4-1 with `NarrativePanel()` in `compose()`.

`RichLog` is the correct widget here — not `TextLog` (deprecated) and not `RichLog` with `highlight=False`. It handles:
- Rich console markup natively
- Auto-scroll via `auto_scroll=True` (default)
- PgUp/PgDn scrolling via built-in keybindings
- Wrapping long lines

### Test Strategy

```python
async def test_narrative_panel_renders_markup():
    async with SidequestApp().run_test() as pilot:
        panel = pilot.app.query_one(NarrativePanel)
        panel.add_narrative("[bold red]A dragon appears![/bold red]")
        assert "A dragon appears!" in panel.render()

async def test_narrative_auto_scrolls():
    async with SidequestApp().run_test() as pilot:
        panel = pilot.app.query_one(NarrativePanel)
        for i in range(100):
            panel.add_narrative(f"Line {i}")
        # Verify scroll position is at the bottom
        assert panel.scroll_y == panel.max_scroll_y
```

- Assert Rich markup is parsed (not displayed as raw brackets)
- Assert auto-scroll behavior after many lines
- Assert `add_narrative()` with different agent names renders correctly

### Dependencies

- E4-1 (app skeleton must exist)

### Implementation Notes

- `RichLog.write()` accepts strings with Rich markup or `Rich.Text` / `Rich.Panel` objects. Use strings for simplicity.
- For the thinking indicator, consider a `LoadingIndicator` widget that overlays the bottom of the narrative panel, or simply append a styled text line that gets removed when the response arrives. The simpler approach (append + remove) avoids z-index complexity.
- PgUp/PgDn bindings work out of the box on `RichLog` because it extends `ScrollView`. No custom keybinding needed.
- Set `border-title: "Tale"` in TCSS for the narrative panel, or use `self.border_title = "Tale"` in `__init__`.

---

## E4-3: Party Status Panel — Live HP Bars from GameState (3 pts)

### Acceptance Criteria

- The party status panel shows each character's name, class, level, current/max HP, and AC
- HP is rendered as a colored progress bar (dark red fill, dim background)
- The panel updates when `GameState` changes (e.g., after combat HP changes)
- Characters at 0 HP are visually distinct (dimmed or with a "FALLEN" marker)
- The panel has a visible border with title "Party"

### Technical Design

Create `sidequest/ui/widgets/party_panel.py`:

```python
from textual.widget import Widget
from textual.reactive import reactive
from textual.app import ComposeResult
from textual.widgets import Static, ProgressBar
from textual.containers import Vertical

from sidequest.game.character import Character

class CharacterCard(Static):
    """Compact display for one character."""

    def __init__(self, character: Character) -> None:
        self.character = character
        super().__init__()

    def render(self) -> str:
        c = self.character
        hp_pct = c.hp / c.max_hp if c.max_hp > 0 else 0
        bar_filled = int(hp_pct * 10)
        bar_empty = 10 - bar_filled
        bar = f"[red]{'█' * bar_filled}[/red][dim]{'░' * bar_empty}[/dim]"

        status = "[dim strikethrough]FALLEN[/dim strikethrough] " if c.hp == 0 else ""
        return (
            f"[bold]{c.name}[/bold] ({c.char_class} {c.level})\n"
            f"  {status}HP {bar} {c.hp}/{c.max_hp}\n"
            f"  AC {c.ac}"
        )

class PartyPanel(Vertical):
    """Party status sidebar showing all characters."""

    def update_party(self, characters: list[Character]) -> None:
        self.remove_children()
        for char in characters:
            self.mount(CharacterCard(char))
```

Replace the `Static` placeholder in `compose()`. The `PartyPanel` gets its `id="party-status"` from the app's compose method.

**Why not `DataTable`:** A `DataTable` forces a columnar layout that is awkward for variable-length HP bars and multi-line character cards. A vertical stack of `Static` widgets with Rich markup is simpler and more visually flexible.

### Test Strategy

```python
async def test_party_panel_shows_characters():
    state = GameState(characters=[
        Character(name="Kael", char_class="Fighter", level=3, hp=24, max_hp=30),
        Character(name="Sera", char_class="Rogue", level=2, hp=0, max_hp=16),
    ])
    async with SidequestApp().run_test() as pilot:
        panel = pilot.app.query_one(PartyPanel)
        panel.update_party(state.characters)
        await pilot.pause()
        text = panel.render()
        # Assertions on rendered content
```

- Assert each character name appears
- Assert HP values are correct
- Assert fallen character (0 HP) has visual distinction
- Assert panel updates after `update_party()` is called with modified characters

### Dependencies

- E4-1 (app skeleton)

### Implementation Notes

- The `Character` model fields needed: `name`, `char_class`, `level`, `hp`, `max_hp`, `ac`. All exist in the current model.
- `CharacterCard.render()` returns a Rich-formatted string. `Static` widgets with markup rendering handle this natively.
- For live updates, the app calls `party_panel.update_party(state.characters)` after each orchestrator response. No reactive binding to `GameState` for MVP -- explicit update calls are simpler and more debuggable.
- Consider showing inventory as a collapsed section (just item count) with expansion in E4-9.

---

## E4-4: Input Widget — Freeform Text with History and Slash Commands (3 pts)

### Acceptance Criteria

- The input area accepts freeform text and submits on Enter
- Up/Down arrow keys cycle through input history (last 50 entries)
- Typing `/` shows a suggestion list of available slash commands
- Slash commands (`/save`, `/load`, `/quit`, `/party`, `/help`, `/roll XdY`, `/history`, `/inventory`) are recognized and handled distinctly from game input
- The input prompt text changes based on game context (e.g., "Speaking to Brennan >")
- Tab completion cycles through slash commands when input starts with `/`
- Input is disabled and shows visual feedback while waiting for agent response

### Technical Design

Create `sidequest/ui/widgets/game_input.py`:

```python
from textual.widgets import Input
from textual.message import Message

SLASH_COMMANDS = [
    "/save", "/load", "/quit", "/party", "/inventory",
    "/map", "/roll", "/history", "/help", "/debug",
]

class GameInput(Input):
    """Player input with history and slash command support."""

    class SlashCommand(Message):
        """Posted when a slash command is entered."""
        def __init__(self, command: str, args: str) -> None:
            self.command = command
            self.args = args
            super().__init__()

    class PlayerAction(Message):
        """Posted when a game action is entered."""
        def __init__(self, text: str) -> None:
            self.text = text
            super().__init__()

    def __init__(self) -> None:
        super().__init__(
            placeholder="What do you do?",
            id="player-input",
        )
        self.history: list[str] = []
        self.history_index: int = -1

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text:
            return

        self.history.append(text)
        if len(self.history) > 50:
            self.history.pop(0)
        self.history_index = -1
        self.clear()

        if text.startswith("/"):
            parts = text.split(maxsplit=1)
            self.post_message(self.SlashCommand(parts[0], parts[1] if len(parts) > 1 else ""))
        else:
            self.post_message(self.PlayerAction(text))

    def on_key(self, event) -> None:
        if event.key == "up" and self.history:
            if self.history_index == -1:
                self.history_index = len(self.history) - 1
            elif self.history_index > 0:
                self.history_index -= 1
            self.value = self.history[self.history_index]
            event.prevent_default()
        elif event.key == "down" and self.history_index >= 0:
            self.history_index += 1
            if self.history_index >= len(self.history):
                self.history_index = -1
                self.value = ""
            else:
                self.value = self.history[self.history_index]
            event.prevent_default()
```

The app handles `GameInput.SlashCommand` and `GameInput.PlayerAction` messages in separate `on_game_input_slash_command` and `on_game_input_player_action` handlers.

### Test Strategy

```python
async def test_input_submits_player_action():
    async with SidequestApp().run_test() as pilot:
        await pilot.press("tab")  # Focus input
        await pilot.press(*"search the room")
        await pilot.press("enter")
        # Assert PlayerAction message was posted

async def test_slash_command_recognized():
    async with SidequestApp().run_test() as pilot:
        input_widget = pilot.app.query_one(GameInput)
        input_widget.value = "/save"
        await pilot.press("enter")
        # Assert SlashCommand message was posted with command="/save"

async def test_input_history_navigation():
    async with SidequestApp().run_test() as pilot:
        input_widget = pilot.app.query_one(GameInput)
        input_widget.value = "first action"
        await pilot.press("enter")
        input_widget.value = "second action"
        await pilot.press("enter")
        await pilot.press("up")
        assert input_widget.value == "second action"
        await pilot.press("up")
        assert input_widget.value == "first action"
```

- Assert freeform text triggers `PlayerAction`
- Assert `/` prefix triggers `SlashCommand` with correct command/args parsing
- Assert Up/Down navigates history
- Assert Enter clears the input field
- Assert empty input is ignored

### Dependencies

- E4-1 (app skeleton)

### Implementation Notes

- Textual's `Input` widget already handles single-line text entry, focus, and cursor movement. Extend it rather than building from scratch.
- History navigation overrides `on_key` for Up/Down arrows. Call `event.prevent_default()` to prevent the default cursor movement behavior.
- Tab completion for slash commands: use `on_key` to intercept Tab when `self.value.startswith("/")`, cycle through matching `SLASH_COMMANDS`. This is a nice-to-have within this story; basic `/` recognition is the must-have.
- Custom messages (`SlashCommand`, `PlayerAction`) let the app handle routing without the input widget knowing about the orchestrator.
- To disable input during thinking: `self.disabled = True` with visual style change in TCSS (`GameInput:disabled { opacity: 0.5; }`).

---

## E4-5: Orchestrator Integration — Wire UI to Game Loop (5 pts)

### Acceptance Criteria

- Player typing a game action in the input submits it to `Orchestrator.handle_player_input()` and the response appears in the narrative panel
- The UI remains responsive while the orchestrator processes (no freeze)
- After each response, the party status panel updates from the new `GameState`
- The header shows current `location` and `time_of_day` from state
- A thinking indicator appears in the narrative panel while waiting for the agent
- `/quit` exits the app, `/save` saves state, `/help` shows available commands
- Character setup happens before the main UI launches (either in a separate screen or via the existing Rich prompts before `app.run()`)

### Technical Design

This story wires everything together. The key pattern is Textual workers for async orchestrator calls.

**In `SidequestApp`:**

```python
class SidequestApp(App):
    BINDINGS = [
        ("ctrl+q", "quit", "Quit"),
        ("ctrl+s", "save", "Save"),
    ]

    def __init__(self, state: GameState, orchestrator: Orchestrator) -> None:
        super().__init__()
        self.state = state
        self.orchestrator = orchestrator

    @property
    def narrative(self) -> NarrativePanel:
        return self.query_one(NarrativePanel)

    @property
    def party(self) -> PartyPanel:
        return self.query_one(PartyPanel)

    def on_mount(self) -> None:
        self.title = "SideQuest"
        self.sub_title = f"{self.state.location} — {self.state.time_of_day}"
        self.party.update_party(self.state.characters)
        self.narrative.add_narrative("Welcome, adventurers. Your tale begins...")

    def on_game_input_player_action(self, message: GameInput.PlayerAction) -> None:
        self.narrative.add_narrative(f"[italic]> {message.text}[/italic]", agent="you")
        input_widget = self.query_one(GameInput)
        input_widget.disabled = True
        self.narrative.show_thinking()
        self.run_worker(self._process_action, message.text)

    def _process_action(self, text: str) -> str:
        """Runs in a worker thread — blocking orchestrator call."""
        return self.orchestrator.handle_player_input(text)

    def on_worker_state_changed(self, event) -> None:
        if event.worker.is_finished and event.worker.result is not None:
            response = event.worker.result
            self.narrative.add_narrative(response)
            self.sub_title = f"{self.state.location} — {self.state.time_of_day}"
            self.party.update_party(self.state.characters)
            self.query_one(GameInput).disabled = False

    def on_game_input_slash_command(self, message: GameInput.SlashCommand) -> None:
        match message.command:
            case "/quit":
                self.action_quit()
            case "/save":
                self.action_save()
            case "/help":
                self._show_help()
            case "/party":
                # Toggle detailed party view (E4-9)
                pass
            case _:
                self.narrative.add_narrative(
                    f"[dim]Unknown command: {message.command}[/dim]"
                )

    def action_save(self) -> None:
        save_dir = Path.home() / ".sidequest" / "saves"
        save_dir.mkdir(parents=True, exist_ok=True)
        self.state.save(save_dir / "quicksave.json")
        self.narrative.add_narrative("[green]Game saved.[/green]")
```

**Entry point (`main.py`):**

```python
def main() -> None:
    # Character setup still uses Rich prompts (pre-TUI)
    console = Console()
    # ... existing welcome() and character_setup() ...
    characters = character_setup()
    state = GameState(characters=characters)
    orchestrator = Orchestrator(state=state)
    orchestrator.start()
    try:
        SidequestApp(state=state, orchestrator=orchestrator).run()
    finally:
        orchestrator.stop()
```

### Test Strategy

```python
async def test_player_action_reaches_narrative():
    state = GameState(characters=[Character(name="Test", char_class="Fighter")])
    # Use a mock orchestrator that returns a canned response
    mock_orch = MockOrchestrator(state=state, response="The door opens.")
    async with SidequestApp(state=state, orchestrator=mock_orch).run_test() as pilot:
        input_w = pilot.app.query_one(GameInput)
        input_w.value = "open the door"
        await pilot.press("enter")
        await pilot.pause()  # Wait for worker
        assert "The door opens." in pilot.app.narrative.lines

async def test_party_updates_after_action():
    # Mock orchestrator that modifies state HP
    ...

async def test_quit_command_exits():
    async with SidequestApp(state=state, orchestrator=mock_orch).run_test() as pilot:
        input_w = pilot.app.query_one(GameInput)
        input_w.value = "/quit"
        await pilot.press("enter")
        assert not pilot.app.is_running
```

- Assert player input results in narrative output (with mock orchestrator)
- Assert state changes propagate to party panel
- Assert header subtitle updates with location/time
- Assert input is disabled during processing and re-enabled after
- Assert slash commands trigger correct actions
- Use `MockOrchestrator` that returns canned responses for deterministic tests

### Dependencies

- E4-2 (narrative panel)
- E4-3 (party panel)
- E4-4 (input widget)

### Implementation Notes

- **Workers are critical.** `Orchestrator.handle_player_input()` calls `pexpect` which blocks. Without `run_worker()`, the entire Textual event loop freezes. The worker runs in a thread and posts a message when complete.
- The `on_worker_state_changed` handler is Textual's way of receiving worker results on the main thread. Check `event.worker.is_finished` and access `event.worker.result`.
- **MockOrchestrator** for tests: create a simple class with the same interface that returns canned strings without spawning `claude` processes. Put it in `tests/conftest.py`.
- Character setup before `app.run()` avoids building a Textual screen for character creation. The Rich console prompts work fine for this and keep E4-5 scoped to integration, not character creation UI.
- `orchestrator.start()` must be called before `app.run()` because it spawns pexpect processes. `orchestrator.stop()` goes in a `finally` block.

---

## E4-6: Image Panel — iTerm2 imgcat Display in Textual Widget (5 pts)

### Acceptance Criteria

- An image panel region exists in the layout (bottom-left quadrant)
- When an image file path is provided, the image renders in the panel
- The panel shows a text placeholder ("No scene image") when no image is available
- Image display works in iTerm2 (primary target) using the inline images protocol
- Ctrl+I toggles the image panel visibility
- If the terminal does not support inline images, a fallback text description is shown

### Technical Design

Create `sidequest/ui/widgets/image_panel.py`:

This is the highest-risk widget. Textual intercepts terminal output, so raw iTerm2 escape sequences (OSC 1337) may not reach the host terminal. Investigation paths:

**Approach A — Textual's built-in image support:** Textual has experimental support for displaying images via `from textual.widgets import Image` (if available in the pinned version). Test this first.

**Approach B — Raw escape in a custom widget:** Write a widget that produces iTerm2 inline image escape sequences in its `render()` method. This may or may not work depending on how Textual's screen compositor handles raw escapes.

**Approach C — Sixel protocol:** Sixel is a more widely supported terminal graphics protocol. Textual may handle Sixel better than iTerm2's proprietary protocol.

**Approach D — Fallback to ASCII art:** Use `rich-pixels` or `chafa` to convert images to colored block characters. This works in any terminal and inside Textual.

```python
from textual.widget import Widget
from pathlib import Path

class ImagePanel(Widget):
    """Display scene images in the terminal."""

    DEFAULT_CSS = """
    ImagePanel {
        border: heavy $primary;
        border-title-align: center;
    }
    """

    def __init__(self) -> None:
        super().__init__(id="image")
        self.border_title = "Scene"
        self._image_path: Path | None = None
        self._description: str = "No scene image"

    def show_image(self, path: Path, description: str = "") -> None:
        self._image_path = path
        self._description = description or path.stem
        self.refresh()

    def clear_image(self) -> None:
        self._image_path = None
        self._description = "No scene image"
        self.refresh()

    def render(self) -> str:
        if self._image_path is None:
            return f"[dim]{self._description}[/dim]"
        # Try Textual image support, fall back to description
        return f"[dim]Scene: {self._description}[/dim]"
```

### Test Strategy

- Assert panel renders placeholder text when no image is set
- Assert `show_image()` updates the panel content
- Assert `clear_image()` resets to placeholder
- Assert Ctrl+I toggles panel visibility (CSS `display: none`)
- Image rendering tests are limited to checking that the widget does not crash; actual image display requires a real terminal

### Dependencies

- E4-1 (app skeleton)
- E3-7 (image pipeline — soft dependency; panel can exist as placeholder)

### Implementation Notes

- This story should start with a spike: can Textual render images inside a widget? Test with `textual.widgets.Image` if it exists in the pinned version, otherwise try the `rich-pixels` library which converts images to Unicode block characters.
- The `rich-pixels` approach is the safest bet for a Textual-hosted image panel. It converts PIL images to Rich `Text` objects using half-block characters. Quality is lower than imgcat but works universally.
- If none of the in-Textual approaches work acceptably, the fallback is a scene description text with a note that the full image was saved to a file the player can open.
- Bind Ctrl+I in the app: `("ctrl+i", "toggle_image", "Image")` with `action_toggle_image` toggling `display` CSS property.

---

## E4-7: Genre Theming — Color Schemes and Border Styles from Genre Packs (3 pts)

### Acceptance Criteria

- The app loads a theme YAML file at startup based on the active genre
- Theme colors apply to all panels: borders, backgrounds, text colors, HP bar colors
- The default theme is "low_fantasy" with muted earth tones as defined in E4-context.md
- Switching theme YAML changes the entire UI appearance without code changes
- At least two themes exist: `low_fantasy` and a contrasting one (e.g., `high_fantasy` or `sci_fi`) to prove the system works
- Theme values are accessible as Textual CSS variables

### Technical Design

Create `sidequest/ui/themes/` directory:

```
sidequest/ui/themes/
  __init__.py
  loader.py          # YAML -> Textual CSS variable injection
  low_fantasy.yaml
  high_fantasy.yaml
```

**Theme loader:**

```python
import yaml
from pathlib import Path

class ThemeLoader:
    @staticmethod
    def load(theme_name: str) -> dict:
        theme_dir = Path(__file__).parent
        path = theme_dir / f"{theme_name}.yaml"
        with open(path) as f:
            return yaml.safe_load(f)

    @staticmethod
    def to_css_variables(theme: dict) -> str:
        """Convert theme dict to Textual CSS variable declarations."""
        colors = theme.get("colors", {})
        lines = []
        for key, value in colors.items():
            css_key = key.replace("_", "-")
            lines.append(f"${css_key}: {value};")
        return "\n".join(lines)
```

**Integration with app:**

Textual supports design-time CSS variables. Set them in `SidequestApp.CSS` or by calling `self.design` properties. The cleanest approach is to override the app's `get_css_variables()` method:

```python
class SidequestApp(App):
    def get_css_variables(self) -> dict[str, str]:
        variables = super().get_css_variables()
        theme = ThemeLoader.load(self.theme_name)
        for key, value in theme.get("colors", {}).items():
            variables[key.replace("_", "-")] = value
        return variables
```

Then in TCSS, reference variables: `background: $narrative-bg;`, `color: $narrative-fg;`, etc.

### Test Strategy

- Assert low_fantasy theme loads without errors
- Assert theme colors are applied as CSS variables (check `app.get_css_variables()`)
- Assert switching themes changes the variable values
- Visual regression: use `pilot.app.save_screenshot()` for two themes and compare (manual review, not automated pixel diff)

### Dependencies

- E4-1 (app skeleton)
- E2 (genre pack format — soft dependency; can define a minimal theme format independently)

### Implementation Notes

- Add `pyyaml>=6.0` to `pyproject.toml` dependencies.
- Textual CSS variables work like CSS custom properties. Define them at the app level, reference them in TCSS with `$variable-name`.
- The `low_fantasy.yaml` theme values are specified in E4-context.md section 8. Use those exact colors.
- Border styles in Textual: `none`, `ascii`, `blank`, `round`, `solid`, `double`, `heavy`, `tall`, `wide`, `hkey`, `vkey`, `panel`, `inner`, `outer`. Low fantasy should use `heavy`.
- Theme loading happens once at startup. Hot-swapping themes mid-session is not required for MVP but the architecture should support it (just call `self.refresh_css()`).

---

## E4-8: Quest Log Panel — Reactive List from GameState.quest_log (2 pts)

### Acceptance Criteria

- The quest log panel shows all entries from `GameState.quest_log`
- Each quest has a name (key) and description (value)
- The panel updates when quests are added or modified via state patches
- Active quests are visually distinct from completed quests (prefix or color)
- The panel has a visible border with title "Quests"
- Empty quest log shows "No active quests"

### Technical Design

Create `sidequest/ui/widgets/quest_panel.py`:

```python
from textual.widgets import Static
from textual.containers import VerticalScroll

class QuestPanel(VerticalScroll):
    """Quest log sidebar."""

    def __init__(self) -> None:
        super().__init__(id="quest-log")
        self.border_title = "Quests"

    def update_quests(self, quest_log: dict[str, str]) -> None:
        self.remove_children()
        if not quest_log:
            self.mount(Static("[dim]No active quests[/dim]"))
            return
        for name, description in quest_log.items():
            # Convention: description starting with "[DONE]" means completed
            if description.startswith("[DONE]"):
                self.mount(Static(f"[dim strikethrough]{name}[/dim strikethrough]"))
            else:
                self.mount(Static(f"[bold]> {name}[/bold]\n  [dim]{description}[/dim]"))
```

`GameState.quest_log` is `dict[str, str]` — quest name to description. The panel iterates this dict.

### Test Strategy

- Assert empty quest log shows "No active quests"
- Assert quests render with name and description
- Assert completed quests (description starts with `[DONE]`) have strikethrough styling
- Assert `update_quests()` with new data replaces old content

### Dependencies

- E4-1 (app skeleton)

### Implementation Notes

- `VerticalScroll` provides scrolling if quests exceed panel height. `RichLog` is overkill here since quests are discrete items, not continuous text.
- Quest completion convention: the world_state agent can mark quests done by updating the description to start with `[DONE]`. This is a simple convention that avoids adding a `completed: bool` field to the quest_log dict. If the data model evolves to use a proper `Quest` model, this widget adapts.
- Wire `update_quests()` into the post-response update flow alongside `update_party()` in E4-5's pattern.

---

## E4-9: Character Sheet Overlay — Detailed View on /party Command (3 pts)

### Acceptance Criteria

- `/party` command opens a modal overlay showing detailed character sheets
- Each character shows: name, class, race, level, full stats (HP, AC), inventory list, backstory, personality, narrative state, relationships
- The overlay can be dismissed with Escape or clicking outside
- Multiple characters are shown in a scrollable list
- Ctrl+P toggles the overlay

### Technical Design

Create `sidequest/ui/widgets/character_sheet.py`:

Use Textual's `Screen` as a modal overlay:

```python
from textual.screen import ModalScreen
from textual.widgets import Static
from textual.containers import VerticalScroll
from sidequest.game.character import Character

class CharacterSheet(Static):
    """Full character sheet display."""

    def __init__(self, character: Character) -> None:
        self.character = character
        super().__init__()

    def render(self) -> str:
        c = self.character
        inv = ", ".join(c.inventory) if c.inventory else "Nothing"
        goals = ", ".join(c.narrative_state.goals) if c.narrative_state.goals else "None"
        rels = "\n".join(f"  - {r.target}: {r.description}" for r in c.relationships) or "  None"

        return (
            f"[bold underline]{c.name}[/bold underline]\n"
            f"  {c.race} {c.char_class} (Level {c.level})\n\n"
            f"  [bold]HP:[/bold] {c.hp}/{c.max_hp}  [bold]AC:[/bold] {c.ac}\n\n"
            f"  [bold]Inventory:[/bold] {inv}\n\n"
            f"  [bold]Backstory:[/bold] {c.backstory or 'Unknown'}\n"
            f"  [bold]Personality:[/bold] {c.personality or 'Unknown'}\n"
            f"  [bold]Current State:[/bold] {c.narrative_state.situation or 'Normal'}\n"
            f"  [bold]Emotional State:[/bold] {c.narrative_state.emotional_state or 'Calm'}\n"
            f"  [bold]Goals:[/bold] {goals}\n\n"
            f"  [bold]Relationships:[/bold]\n{rels}"
        )

class CharacterSheetScreen(ModalScreen):
    """Modal overlay showing all party character sheets."""

    BINDINGS = [("escape", "dismiss", "Close")]

    def __init__(self, characters: list[Character]) -> None:
        self.characters = characters
        super().__init__()

    def compose(self):
        with VerticalScroll():
            for char in self.characters:
                yield CharacterSheet(char)
```

**App integration:**

```python
# In SidequestApp:
BINDINGS = [..., ("ctrl+p", "toggle_party_sheet", "Party Sheet")]

def action_toggle_party_sheet(self) -> None:
    self.push_screen(CharacterSheetScreen(self.state.characters))
```

Handle `/party` slash command by calling `action_toggle_party_sheet()`.

### Test Strategy

- Assert `/party` command opens the modal screen
- Assert all character details are rendered
- Assert Escape dismisses the modal
- Assert empty inventory shows "Nothing"
- Assert character with relationships renders them

### Dependencies

- E4-3 (party panel — establishes character rendering patterns)

### Implementation Notes

- `ModalScreen` dims the background and captures all input until dismissed. This is the standard Textual pattern for overlays.
- The `Character` model has all the fields needed: `backstory`, `personality`, `narrative_state` (with `situation`, `emotional_state`, `goals`), `relationships` (list of `Relationship` with `target` and `description`).
- Style the modal in TCSS: give it a semi-transparent background, max-width 80 columns, centered.
- `VerticalScroll` inside the modal handles overflow if the party is large.

---

## E4-10: Combat Mode — Contextual Action Bar and Initiative Tracker (5 pts)

### Acceptance Criteria

- When combat starts (orchestrator signals combat state), the UI enters "combat mode"
- An initiative tracker shows turn order with the current actor highlighted
- An action bar appears above the input showing available actions: Attack, Cast, Dodge, Flee, Item
- Selecting an action pre-fills the input with the action verb
- HP changes during combat animate briefly (flash red on damage, green on heal)
- Combat mode ends when the orchestrator signals combat resolution
- The input prompt changes to show whose turn it is

### Technical Design

Create `sidequest/ui/widgets/combat_bar.py`:

```python
from textual.widget import Widget
from textual.widgets import Static, Button
from textual.containers import Horizontal

class InitiativeTracker(Static):
    """Shows turn order during combat."""

    def update_initiative(self, order: list[str], current: int) -> None:
        parts = []
        for i, name in enumerate(order):
            if i == current:
                parts.append(f"[bold reverse] {name} [/bold reverse]")
            else:
                parts.append(f"[dim]{name}[/dim]")
        self.update(" > ".join(parts))

class CombatActionBar(Horizontal):
    """Contextual action buttons during combat."""

    ACTIONS = ["Attack", "Cast", "Dodge", "Flee", "Item"]

    def compose(self):
        for action in self.ACTIONS:
            yield Button(action, id=f"combat-{action.lower()}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        action = event.button.label
        # Post message to pre-fill input
        self.post_message(CombatActionSelected(str(action)))
```

**Combat mode activation:** The orchestrator needs to signal combat state. Add a `context_mode` field to `GameState`:

```python
# In GameState:
context_mode: str = "exploration"  # "exploration" | "combat" | "dialogue"
```

The world_state agent sets this via state patches. The UI watches for changes:

```python
# In SidequestApp, after state update:
if self.state.context_mode == "combat":
    self.enter_combat_mode()
elif previous_mode == "combat":
    self.exit_combat_mode()
```

Combat mode shows/hides the `InitiativeTracker` and `CombatActionBar` widgets via CSS `display` toggling.

### Test Strategy

- Assert combat mode shows the initiative tracker and action bar
- Assert clicking an action button pre-fills the input
- Assert initiative tracker highlights the current actor
- Assert exiting combat mode hides combat widgets
- Assert HP change animation triggers (check CSS class application)

### Dependencies

- E4-5 (orchestrator integration — need the game loop wired)

### Implementation Notes

- **GameState change required:** Add `context_mode: str = "exploration"` to `GameState` and handle `"context_mode"` in `apply_patch()`. This is a small model change that E4-10 drives.
- Initiative order can come from the combat agent's response or state patch. Add `initiative_order: list[str] = []` and `current_turn: int = 0` to `GameState`.
- HP animation: apply a CSS class (`.-damage` or `.-heal`) to the `CharacterCard` that triggers a brief color change. Textual supports CSS transitions. Remove the class after 500ms with `self.set_timer(0.5, lambda: self.remove_class("-damage"))`.
- The combat action bar is hidden by default (`display: none` in TCSS) and shown via `self.query_one(CombatActionBar).display = True`.
- `Button` widgets in the action bar are simple Textual buttons. They post a custom message that the app catches to pre-fill the input widget.

---

## E4-11: Responsive Layout — Graceful Collapse on Smaller Terminals (3 pts)

### Acceptance Criteria

- At terminal widths below 120 columns, the image panel hides
- At terminal widths below 100 columns, the quest log merges into the party panel (or hides)
- At terminal widths below 80 columns, the layout becomes single-column: narrative on top, party below, input at bottom
- The layout adjusts on terminal resize (no restart required)
- The app does not crash or render garbled output at any size down to 60x20

### Technical Design

Use Textual CSS media queries. These are not identical to browser CSS media queries but Textual supports them via `@media` blocks keyed on terminal dimensions.

**In `app.tcss`:**

```css
/* Default: full layout for 120+ columns */

/* Medium: hide image panel */
@media (width < 120) {
    #image {
        display: none;
    }
    #narrative {
        height: 100%;
    }
}

/* Small: single column */
@media (width < 80) {
    #main-row {
        layout: vertical;
    }
    #left-col {
        width: 100%;
    }
    #right-col {
        width: 100%;
        height: auto;
    }
    #quest-log {
        display: none;
    }
}
```

Alternatively, if Textual's CSS media queries are limited, handle resize in Python:

```python
def on_resize(self, event: Resize) -> None:
    if event.size.width < 120:
        self.query_one("#image").display = False
    else:
        self.query_one("#image").display = True
    # ... etc
```

### Test Strategy

```python
async def test_small_terminal_hides_image():
    async with SidequestApp(state, orch).run_test(size=(80, 24)) as pilot:
        assert pilot.app.query_one("#image").display is False

async def test_large_terminal_shows_all():
    async with SidequestApp(state, orch).run_test(size=(200, 50)) as pilot:
        assert pilot.app.query_one("#image").display is True
        assert pilot.app.query_one("#quest-log").display is True
```

- Test with `run_test(size=(w, h))` at multiple sizes: 60x20, 80x24, 120x40, 200x50
- Assert correct panels are visible/hidden at each breakpoint
- Assert no exceptions at minimum viable size

### Dependencies

- E4-1 (app skeleton — layout must exist to make responsive)

### Implementation Notes

- Textual's `run_test(size=(w, h))` sets the virtual terminal size, making responsive behavior fully testable in CI.
- Check the Textual docs for the exact media query syntax. If `@media` is not supported in TCSS, use the `on_resize` Python handler instead.
- The `on_resize` approach is more reliable and debuggable. Textual fires `Resize` events whenever the terminal dimensions change.
- Test on actual terminal: resize iTerm2 window and verify panels appear/disappear smoothly.

---

## E4-12: Audio Status Indicator — Now Playing / Voice Active (2 pts)

### Acceptance Criteria

- A small status widget in the header area shows audio state: "No Audio", "Playing: [track]", "Voice: Speaking"
- The indicator updates when audio state changes (called by future E5/E6 integration)
- The indicator is unobtrusive — small text in the header or footer area
- When no audio system is active, the indicator is hidden entirely

### Technical Design

Create `sidequest/ui/widgets/audio_indicator.py`:

```python
from textual.widgets import Static
from textual.reactive import reactive

class AudioIndicator(Static):
    """Small status display for audio playback."""

    audio_state: reactive[str] = reactive("", init=False)

    def watch_audio_state(self, value: str) -> None:
        if not value:
            self.display = False
        else:
            self.display = True
            self.update(f"[dim]♪ {value}[/dim]")
```

Place this in the `Footer` area or as a small widget docked to the top-right corner of the app.

### Test Strategy

- Assert indicator is hidden when audio_state is empty
- Assert indicator shows track name when set
- Assert indicator updates reactively when audio_state changes

### Dependencies

- E4-1 (app skeleton)
- E5, E6 (audio epics — soft dependency; indicator is a placeholder until audio exists)

### Implementation Notes

- This is a pure display widget. It does not play audio. E5/E6 will call `audio_indicator.audio_state = "Playing: Tavern Ambiance"` when they integrate.
- Use Textual's `reactive` property so the widget auto-updates when the value changes. The `watch_audio_state` method fires automatically.
- Keep this widget small. It should not take layout space away from the narrative or party panels.
- The Unicode music note is fine for the indicator. If theme compatibility is a concern, use "Audio:" as a text prefix instead.

---

## E4-13: Session Picker — Load/Save UI with Session Previews (3 pts)

### Acceptance Criteria

- `/load` command opens a modal screen listing saved sessions
- Each session shows: save name, date, location, party member names, and a short narrative excerpt
- Selecting a session loads it and returns to the game
- `/save [name]` saves with a custom name (default: timestamp-based)
- The session list is scrollable
- Empty save directory shows "No saved sessions"
- Escape dismisses the picker without loading

### Technical Design

Create `sidequest/ui/widgets/session_picker.py`:

```python
from textual.screen import ModalScreen
from textual.widgets import Static, ListView, ListItem
from textual.containers import VerticalScroll
from pathlib import Path
from datetime import datetime
from sidequest.game.state import GameState

class SessionEntry(ListItem):
    def __init__(self, path: Path) -> None:
        self.save_path = path
        state = GameState.load(path)
        modified = datetime.fromtimestamp(path.stat().st_mtime)
        party = ", ".join(c.name for c in state.characters) or "No party"
        label = (
            f"[bold]{path.stem}[/bold]\n"
            f"  [dim]{modified:%Y-%m-%d %H:%M}[/dim] — {state.location}\n"
            f"  Party: {party}"
        )
        super().__init__(Static(label))

class SessionPickerScreen(ModalScreen[Path | None]):
    """Modal for loading saved sessions."""

    BINDINGS = [("escape", "dismiss(None)", "Cancel")]

    def __init__(self, save_dir: Path) -> None:
        self.save_dir = save_dir
        super().__init__()

    def compose(self):
        saves = sorted(self.save_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not saves:
            yield Static("[dim]No saved sessions[/dim]")
        else:
            with ListView():
                for save in saves:
                    yield SessionEntry(save)

    def on_list_view_selected(self, event) -> None:
        entry = event.item
        self.dismiss(entry.save_path)
```

**App integration:**

```python
def on_game_input_slash_command(self, message):
    match message.command:
        case "/load":
            save_dir = Path.home() / ".sidequest" / "saves"
            self.push_screen(SessionPickerScreen(save_dir), callback=self._load_session)
        case "/save":
            name = message.args or datetime.now().strftime("%Y%m%d_%H%M%S")
            self._save_session(name)

def _load_session(self, path: Path | None) -> None:
    if path:
        self.state = GameState.load(path)
        self.orchestrator.state = self.state
        self.party.update_party(self.state.characters)
        self.sub_title = f"{self.state.location} — {self.state.time_of_day}"
        self.narrative.add_narrative("[green]Session loaded.[/green]")
```

### Test Strategy

- Assert picker shows saved sessions sorted by date (newest first)
- Assert empty save directory shows "No saved sessions"
- Assert selecting a session returns the path via `dismiss()`
- Assert Escape dismisses without loading
- Assert `/save` creates a JSON file in the saves directory
- Create temp save files in test fixtures for picker tests

### Dependencies

- E4-1 (app skeleton)
- E1-8 (game state persistence — already done; uses `GameState.save()` and `GameState.load()`)

### Implementation Notes

- `ModalScreen[Path | None]` is a typed modal that returns a value via `dismiss()`. The callback pattern (`push_screen(screen, callback=)`) is the standard Textual way to receive modal results.
- Save directory: `~/.sidequest/saves/`. Create it if it does not exist.
- `SessionEntry` loads each `GameState` to extract preview info. For a large number of saves, this could be slow. Mitigate by caching or storing a separate metadata file per save. For MVP with <20 saves, loading each JSON is fine.
- The `SessionManager` class from `sidequest/game/session.py` already handles load with recap. Consider using it here instead of raw `GameState.load()` to get the "Previously On" recap in the narrative panel after loading.

---

## E4-14: Headless Test Harness — Textual Pilot Tests for CI (3 pts)

### Acceptance Criteria

- A test suite runs all UI tests headlessly (no terminal required) in CI
- Tests use Textual's `pilot` framework with `app.run_test()`
- Test coverage includes: app startup, narrative output, party updates, input handling, slash commands, combat mode toggle, responsive layout
- Tests use `MockOrchestrator` (no live `claude` processes)
- Tests pass in GitHub Actions (or equivalent CI) without a TTY
- A `pytest` marker (`@pytest.mark.ui`) groups all UI tests for selective running
- Test run time is under 30 seconds

### Technical Design

Create `tests/ui/` directory:

```
tests/
  ui/
    __init__.py
    conftest.py          # Fixtures: MockOrchestrator, sample GameState, app factory
    test_app_skeleton.py # E4-1 tests
    test_narrative.py    # E4-2 tests
    test_party.py        # E4-3 tests
    test_input.py        # E4-4 tests
    test_integration.py  # E4-5 tests
    test_combat.py       # E4-10 tests
    test_responsive.py   # E4-11 tests
```

**conftest.py:**

```python
import pytest
from sidequest.game.state import GameState
from sidequest.game.character import Character
from sidequest.ui.app import SidequestApp

class MockOrchestrator:
    """Deterministic orchestrator for UI tests."""

    def __init__(self, state: GameState, response: str = "The DM responds."):
        self.state = state
        self.response = response

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def handle_player_input(self, text: str) -> str:
        return self.response

@pytest.fixture
def sample_state():
    return GameState(characters=[
        Character(name="Kael", char_class="Fighter", level=3),
        Character(name="Sera", char_class="Rogue", level=2),
    ])

@pytest.fixture
def mock_orchestrator(sample_state):
    return MockOrchestrator(state=sample_state)

@pytest.fixture
def app(sample_state, mock_orchestrator):
    return SidequestApp(state=sample_state, orchestrator=mock_orchestrator)
```

**pytest configuration in `pyproject.toml`:**

```toml
[tool.pytest.ini_options]
markers = ["ui: UI tests using Textual pilot"]
```

**CI note:** Textual's pilot tests work headlessly. No special CI configuration is needed — `run_test()` does not require a TTY.

### Test Strategy

This IS the test strategy story. Key tests to include:

1. **Smoke test:** App starts, all widgets are present, Ctrl+Q exits
2. **Narrative flow:** Submit input, verify response appears in narrative panel
3. **Party rendering:** Verify character data renders correctly, HP at 0 shows fallen
4. **Input handling:** History navigation, slash command parsing, empty input rejection
5. **State updates:** After mock orchestrator returns, party panel reflects changes
6. **Combat mode:** Toggle combat widgets, initiative tracker rendering
7. **Responsive:** Test at 60x20, 80x24, 120x40, 200x50 sizes

### Dependencies

- E4-5 (orchestrator integration — need the full app wired to test end-to-end)

### Implementation Notes

- Textual pilot's `await pilot.pause()` is essential after actions that trigger workers. Without it, assertions run before the worker completes.
- `run_test(size=(w, h))` controls virtual terminal size. Use this for responsive layout tests.
- `MockOrchestrator` is the key fixture. It must have the same interface as `Orchestrator`: `start()`, `stop()`, `handle_player_input(text) -> str`, and a `state` attribute. No pexpect, no subprocess, no network.
- For tests that need state mutations, make `MockOrchestrator.handle_player_input()` modify `self.state` before returning (e.g., reduce HP to test party panel updates).
- Consider using `pytest-asyncio` with `asyncio_mode = "auto"` since all pilot tests are async.
- Add `textual[dev]` and `pytest-asyncio` to dev dependencies.
- Target: all UI tests complete in under 30 seconds. Textual pilot tests are fast because they render to an in-memory screen, not a real terminal.
