# E4: Terminal UI — Epic Context

## 1. Epic Overview

E4 replaces the current single-prompt REPL (`main.py`) with a terminal interface that makes Sidequest feel like a game rather than a chatbot. The current loop is `> What do you do?` followed by a wall of text. That is a fine prototype, but a storytelling RPG with dice, combat, party management, and generated artwork needs dedicated screen regions for each concern.

The goal is a terminal UI that evokes the feel of a tabletop session: narrative text scrolling like a DM's narration, a glanceable party sidebar showing HP bars and status effects, inline art appearing as scenes unfold, and an input area that feels purposeful rather than generic.

Why terminal and not a web app or native GUI: the entire Sidequest architecture is CLI-native. The orchestrator spawns `claude` CLI processes. The art pipeline will output to iTerm2 imgcat. The voice pipeline plays audio from the shell. A terminal UI keeps the whole stack in one process tree, debuggable with tmux, deployable with zero browser dependencies. For a game that runs on a single M3 Max, this is the right layer.

### What "Done" Looks Like

- Player launches `sidequest` and sees a structured terminal layout (not raw scrolling text)
- Narrative output appears in a dedicated scrollable region with Rich markup
- Party status (names, HP, class, level) is visible at all times and updates live
- Player input has its own region with contextual prompts
- Image display area exists and renders iTerm2 imgcat output when E3 provides images
- Genre packs can theme the UI (colors, border styles, flavor text)
- The UI is testable without a live terminal (headless rendering for CI)

## 2. Dependencies

### Hard Dependencies (Must Exist Before E4 Work Starts)

| Dependency | Epic | Status | Why |
|---|---|---|---|
| Orchestrator API | 1-7 | In progress | UI needs `orchestrator.handle_player_input()` and `state` — these exist today |
| Game state model | 1-8 | Done | UI reads `GameState` to render party status, location, time |
| Character model | 1-1/1-10 | Done | UI renders character sheets from `Character` |

### Soft Dependencies (Can Develop in Parallel, Integrate Later)

| Dependency | Epic | Status | Why |
|---|---|---|---|
| Intent router | 1-6 | Backlog | UI can show which agent is responding — nice to have, not blocking |
| Genre pack format | E2 | Backlog | UI theming hooks need genre pack structure, but can use a default theme first |
| Inline images | 3-7 | Backlog | Image panel can exist as empty/placeholder until E3 delivers imgcat |
| Audio status | E5/E6 | Backlog | Status indicators for voice/music — future integration points |

### Timing Recommendation

E4 can begin immediately. The orchestrator and game state APIs are stable. Start with 4-1 through 4-4 (core layout and panels) while 1-7 finishes. Defer image panel integration (4-6) until 3-7 lands. Defer genre theming (4-7) until E2 defines the pack format.

## 3. Design Decision: Textual vs Tmux vs Hybrid

### Option A: Textual (Full TUI Framework)

Textual is a Python TUI framework built on Rich. It provides CSS-like layout, reactive widgets, DOM-style composition, and built-in testing via `pilot` (headless screen simulation).

**Strengths:**
- Widget-level control: scrollable containers, data tables, input fields, progress bars
- Layout via CSS: split the screen into regions without manual coordinate math
- Reactive data binding: update `GameState` and the UI reflects it automatically
- Built-in testing: `app.run_test()` renders headless, assertions on screen content
- Single process: no IPC, no tmux dependency, no pane coordination
- Rich markup just works (same library family)

**Weaknesses:**
- iTerm2 imgcat is a terminal escape sequence — Textual intercepts terminal output, so raw imgcat sequences may not pass through to the host terminal. This needs investigation or a workaround (writing image to a region via Textual's own image support, or using Textual's `RichLog` with embedded images).
- Single process means agents cannot have their own visible debug panes (but 1-7 tmux debug mode handles that separately).
- Learning curve for Textual CSS and widget lifecycle.

### Option B: Tmux Multi-Pane Layout

Use tmux to split the terminal into panes, each running a separate Python process or script. One pane for narrative output, one for party status, one for input, one for images.

**Strengths:**
- Already have Pennyfarthing tmux infrastructure (`tmux-panes.json`, `pf tmux run`)
- Each pane is a real terminal — imgcat works natively
- Multi-process: crash isolation, independent scrolling
- Familiar to the dev (tmux is already the daily driver)

**Weaknesses:**
- Inter-pane communication requires IPC (named pipes, sockets, or file watching) — significant complexity for what is fundamentally one application's UI
- No widget-level control: a "party status pane" is just a script that reprints the whole status on every update
- Pane sizing is coarse (percentage-based splits, no CSS-like flex)
- Not testable in CI without a tmux session
- Pane layout breaks on terminal resize (or requires manual re-layout scripting)
- Feels like duct tape for a UI problem

### Option C: Hybrid (Textual App + Tmux Debug Panes)

Run the player-facing UI as a Textual app in one tmux pane. Use other tmux panes only for developer-facing debug output (agent conversations, state diffs, performance metrics). The player never sees or manages tmux — they see a polished TUI.

**Strengths:**
- Player UI is a proper application with layout, widgets, reactivity, testing
- Debug/eval mode gets tmux panes for watching agent traffic (1-7 already does this)
- Clean separation: game UI is Textual, dev tooling is tmux
- iTerm2 image display can be handled via Textual's image widget or a dedicated image protocol integration
- Testable: Textual pilot for CI, tmux debug panes only used in dev

**Weaknesses:**
- Two systems to maintain (but they serve different audiences)
- Image display in Textual still needs the same investigation as Option A

### Recommendation: Option C — Textual App with Tmux Debug Layer

**Go with Textual for the player UI. Use tmux only for developer debug panes.**

The reasoning:

1. **This is a single application, not a dashboard.** The narrative, party status, input, and images are all driven by one game loop processing one player action at a time. Splitting them across tmux panes and coordinating via IPC is engineering complexity for zero player benefit.

2. **Testability matters.** Textual's `pilot` lets us write assertions like "after the player attacks, the combat log shows a dice roll and the HP bar decreases." Tmux panes give us nothing for testing.

3. **Rich markup is free.** Textual is built on Rich. The narrator agent's output can use `[bold red]` markup directly. No translation layer.

4. **Images are solvable.** Textual 0.x added `RichLog` which can embed content. Worst case, the image panel shells out an imgcat sequence in a sub-terminal widget. The M3 Max has the horsepower for this. Worth a spike (4-6).

5. **Tmux debug panes already exist.** 1-7 creates tmux sessions for agent visibility. That infrastructure stays. Player UI is a separate concern.

6. **The Pennyfarthing tmux infra is for dev workflow, not game UI.** `tmux-panes.json` manages Claude Code and TUI panes for the developer. The game's UI should not be coupled to the developer's tmux layout.

Add `textual` to `pyproject.toml` dependencies. Pin to `>=0.80` (stable widget API).

## 4. Panel Layout

```
+------------------------------------------------------------------+
|                        SIDEQUEST                                  |
|                    [location] - [time_of_day]                     |
+----------------------------------------------+-------------------+
|                                              |   PARTY STATUS    |
|              NARRATIVE PANEL                 |                   |
|                                              |  Kael (Fighter 3) |
|  [scrollable Rich text output]               |  HP ████████░░ 24 |
|  The narrator's words appear here,           |  AC 16             |
|  with Rich markup for emphasis,              |                   |
|  dialogue in character colors,               |  Sera (Rogue 2)   |
|  and dice results inline.                    |  HP ██████░░░░ 16 |
|                                              |  AC 13             |
|  [auto-scrolls, player can scroll back]      |                   |
|                                              |  Inventory:        |
|                                              |  - Shortsword      |
|                                              |  - Lockpicks       |
+----------------------------------------------+-------------------+
|                                              |                   |
|              IMAGE PANEL                     |   QUEST LOG       |
|  [iTerm2 imgcat or placeholder]              |                   |
|  Scene art renders here when                 |  > Find the       |
|  available from E3 pipeline                  |    missing smith   |
|                                              |  > Explore the    |
|                                              |    old ruins       |
+----------------------------------------------+-------------------+
|  > What do you do?  _                                            |
|  [input with history, tab completion for commands]               |
+------------------------------------------------------------------+
```

### Panel Responsibilities

| Panel | Content | Update Trigger | Widget |
|---|---|---|---|
| Header | Game title, location, time of day | Every game state change | `Static` or `Header` |
| Narrative | DM narration, dialogue, dice results | Every agent response | `RichLog` (scrollable) |
| Party Status | Character names, HP bars, AC, class/level | Every state patch | `DataTable` or custom `Widget` |
| Image | Scene art from E3 pipeline | When renderer produces image | Custom widget (imgcat or placeholder) |
| Quest Log | Active quests from `state.quest_log` | Every state patch | `ListView` or `RichLog` |
| Input | Player text input | Always active | `Input` with history |

### Layout Ratios (2560x1440 target)

- Narrative panel: 65% width, 60% height — this is the star of the show
- Party status: 35% width, 60% height — always visible, compact
- Image panel: 65% width, 30% height — aspect ratio friendly for SDXL output
- Quest log: 35% width, 30% height
- Input: 100% width, 10% height (2-3 lines)
- Header: 100% width, minimal

For smaller terminals (e.g., laptop without external display), the layout should collapse gracefully: image panel hides first, then quest log merges into party status. Textual CSS media queries can handle this.

## 5. Player Input Model

### Primary Input: Freeform Text

The core interaction is typing what your character does, just like talking to a DM:

```
> I search the room for hidden doors
> I try to persuade the merchant to lower his price
> I attack the goblin with my sword
```

This feeds directly into `orchestrator.handle_player_input()` which routes to the appropriate agent.

### System Commands (Slash Prefix)

Commands that control the game rather than narrate actions:

| Command | Action |
|---|---|
| `/save` | Save session |
| `/load` | Load session (shows picker) |
| `/quit` | Exit gracefully |
| `/party` | Toggle expanded party view |
| `/inventory [name]` | Show detailed inventory |
| `/map` | Request map generation (E3) |
| `/roll XdY` | Manual dice roll |
| `/history` | Show narrative log |
| `/help` | Show available commands |

### Contextual Prompts

During specific game phases, the input prompt changes and may offer structured choices:

- **Character creation** (E2): Step-by-step prompts with defaults
- **Combat**: Prompt shows available actions ("Attack / Cast / Dodge / Flee / Item")
- **Dialogue**: Prompt may show NPC name ("Speaking to Brennan the Smith >")
- **Shopping**: Show available items with prices

Implementation: the orchestrator sets a `context_mode` on game state, and the input widget reads it to adjust the prompt and optional action hints.

### Hotkeys

| Key | Action |
|---|---|
| `Ctrl+S` | Quick save |
| `Ctrl+Q` | Quit |
| `Up/Down` | Input history |
| `Tab` | Cycle through slash commands |
| `PgUp/PgDn` | Scroll narrative |
| `Ctrl+P` | Toggle party panel |
| `Ctrl+I` | Toggle image panel |

### What NOT to Build (Yet)

- Mouse interaction. This is a keyboard game.
- Multi-player input switching. Single input, party acts together for MVP.
- Voice-to-text input. That is a different epic entirely.

## 6. Story Breakdown Recommendation

### MVP Stories (Sprint 1 — Get It Playable)

| ID | Title | Points | Priority | Dependencies |
|---|---|---|---|---|
| 4-1 | Textual app skeleton with CSS layout | 3 | p0 | None |
| 4-2 | Narrative panel — RichLog with auto-scroll and markup | 3 | p0 | 4-1 |
| 4-3 | Party status panel — live HP bars from GameState | 3 | p0 | 4-1 |
| 4-4 | Input widget — freeform text with history and slash commands | 3 | p0 | 4-1 |
| 4-5 | Orchestrator integration — wire UI to game loop | 5 | p0 | 4-2, 4-3, 4-4 |

**MVP total: 17 points**

After 4-5, the game is playable with a structured UI. Narrative scrolls, party status updates, player types actions. No images, no theming, no quest log. But it feels like a game.

### Post-MVP Stories (Sprint 2 — Polish and Integration)

| ID | Title | Points | Priority | Dependencies |
|---|---|---|---|---|
| 4-6 | Image panel — iTerm2 imgcat display in Textual widget | 5 | p1 | 3-7 |
| 4-7 | Genre theming — color schemes and border styles from genre packs | 3 | p1 | E2 (genre pack format) |
| 4-8 | Quest log panel — reactive list from GameState.quest_log | 2 | p1 | 4-1 |
| 4-9 | Character sheet overlay — detailed view on `/party` command | 3 | p2 | 4-3 |
| 4-10 | Combat mode — contextual action bar and initiative tracker | 5 | p1 | 4-5 |
| 4-11 | Responsive layout — graceful collapse on smaller terminals | 3 | p2 | 4-1 |
| 4-12 | Audio status indicator — now playing / voice active | 2 | p2 | E5, E6 |
| 4-13 | Session picker — load/save UI with session previews | 3 | p2 | 1-8 |
| 4-14 | Headless test harness — Textual pilot tests for CI | 3 | p1 | 4-5 |

**Post-MVP total: 29 points**

**Full epic total: 46 points**

### Suggested Sprint Ordering

**Sprint 1:** 4-1, 4-2, 4-3, 4-4, 4-5 (MVP — 17 pts)
**Sprint 2:** 4-8, 4-10, 4-14 (Combat polish + testing — 10 pts)
**Sprint 3:** 4-6, 4-7 (Image and theming integration — 8 pts, depends on E2/E3)
**Sprint 4:** 4-9, 4-11, 4-12, 4-13 (Polish — 11 pts)

## 7. Integration Points

### Orchestrator Interface

The UI wraps the existing `Orchestrator` class. The integration surface is small:

```python
# What the UI calls:
orchestrator = Orchestrator(state=state)
orchestrator.start()
response = orchestrator.handle_player_input(player_input)  # blocking
orchestrator.stop()

# What the UI reads:
orchestrator.state.characters     # Party status
orchestrator.state.location       # Header
orchestrator.state.time_of_day    # Header
orchestrator.state.quest_log      # Quest log panel
orchestrator.state.narrative_log  # Narrative history
```

### Async Consideration

`handle_player_input()` is synchronous and calls `subprocess.run()` which blocks. For the Textual app, this must run in a worker thread so the UI stays responsive. Textual provides `self.run_worker()` for exactly this pattern.

```python
# In the Textual app:
async def on_input_submitted(self, event):
    self.run_worker(self._process_input, event.value)

def _process_input(self, player_input: str) -> str:
    return self.orchestrator.handle_player_input(player_input)
```

While the agent is thinking, the narrative panel should show a "thinking" indicator (animated dots or a spinner). This is trivial with Textual's `Loading` widget or a simple timer.

### Game State Binding

Textual's reactive system can watch `GameState` for changes:

1. After each `handle_player_input()` call, the orchestrator mutates `state` via `apply_patch()`
2. The worker callback triggers `self.update_panels()`
3. Each panel re-renders from the current state

No pub/sub bus needed for MVP. The game loop is strictly request-response: player acts, agents respond, state updates, UI refreshes. Reactivity is overkill until we have background events (ambient NPC behavior, time passing).

### Agent Identification

When 1-6 (intent router) lands, the UI can show which agent is responding:

```
[Narrator] The door creaks open...
[Combat] Roll for initiative! (d20 + DEX)
[NPC: Brennan] "What do you want, stranger?"
```

This is a display-only concern. The orchestrator's `_route()` method returns the agent name. The UI prefixes the response with a styled agent tag.

### Image Pipeline (E3 Integration)

When 3-7 delivers imgcat support:

1. The orchestrator (or a post-response hook) checks if the renderer has a new image
2. If yes, the image path is passed to the UI's image panel
3. The image panel either:
   - Uses Textual's terminal image support (if available in the Textual version)
   - Writes raw iTerm2 escape sequences to a sub-process terminal widget
   - Falls back to a text description of the scene

This integration is deferred to 4-6 and depends on a spike to verify Textual + imgcat compatibility.

## 8. Genre Theming

Genre packs (E2) should be able to restyle the UI without code changes. The theming system needs to be simple — a data file, not a plugin architecture.

### Theme Properties

```yaml
# Example: low_fantasy.theme.yaml
name: Low Fantasy
colors:
  primary: "#8B7355"       # Muddy brown — parchment
  secondary: "#4A4A4A"     # Iron gray
  accent: "#8B0000"        # Dark red — blood and fire
  narrative_bg: "#1A1A1A"  # Near-black
  narrative_fg: "#C8B88A"  # Warm parchment text
  hp_bar: "#8B0000"        # Dark red HP
  hp_bar_bg: "#2D2D2D"     # Dim bar background
  input_border: "#8B7355"
borders:
  style: "heavy"           # Textual border style
  narrative: "round"
  party: "tall"
header:
  title_style: "bold"      # No glowing neon for low fantasy
  subtitle: "A tale of mud and iron"
combat:
  crit_color: "#FF4444"
  miss_color: "#666666"
  roll_style: "dim"        # Understated, not flashy
```

### How Theming Works

1. The Textual app loads a theme YAML at startup based on the active genre pack
2. Theme values are injected into Textual CSS variables
3. Widgets reference variables (`$primary`, `$narrative-bg`, etc.)
4. Switching genre packs (between sessions) swaps the theme file

### Low Fantasy Aesthetic

For the default low fantasy genre preference:
- Muted earth tones, no bright colors
- Heavy or double-line borders (wrought iron feel)
- Narrative text in a warm off-white on near-black (parchment on dark wood)
- HP bars in dark red, not bright green
- Minimal animation — no blinking, no rainbow effects
- Font is whatever the terminal provides (monospace). No ASCII art headers unless they are restrained.

### High Fantasy, Sci-Fi, Horror (Future Packs)

- High fantasy: brighter golds and blues, ornate borders, more animation
- Sci-fi: cyan/green on black, thin borders, monospace everything
- Horror: red on black, minimal borders, text appears with slight delay

The theme system should support all of these without code changes — just different YAML files.

## 9. Risks and Open Questions

### Risks

| Risk | Severity | Mitigation |
|---|---|---|
| Textual + iTerm2 imgcat incompatibility | High | Spike in 4-6. Fallback: image panel runs in a separate tmux pane that only appears when images are available. |
| Blocking orchestrator freezes UI | Medium | Use Textual workers (thread pool). Already planned in integration section. |
| Textual CSS learning curve | Low | The layout is simple (3-4 regions). No complex animations or transitions needed. |
| Terminal size assumptions | Medium | Test on both 2560x1440 external and laptop screen. Responsive collapse in 4-11. |
| Textual version churn | Low | Pin to stable release. The widgets we need (RichLog, Input, DataTable, Static) are mature. |
| Agent response latency feels like UI freeze | High | Show "thinking" indicator immediately. Stream partial responses if orchestrator supports it (future enhancement). |

### Open Questions

1. **Streaming responses.** The current orchestrator waits for the full agent response before returning. Should E4 drive a change to streaming? Streaming narration (words appearing as the DM speaks) would be dramatically more immersive. However, this requires changes to the orchestrator's subprocess call (`subprocess.Popen` with stdout streaming instead of `subprocess.run`). Recommend: defer to a follow-up story after MVP, but design the narrative panel to accept streaming input from day one.

2. **Multi-player input.** The current model assumes one input for the whole party. If multiple humans are playing, do they take turns? Pass a keyboard? This is a game design question more than a UI question, but the input widget needs to know whose turn it is. Recommend: single input for MVP, add player switching later.

3. **Terminal emulator requirements.** Textual works in most modern terminals. iTerm2 imgcat is iTerm2-only (or compatible terminals like WezTerm, kitty via different protocols). Should we support multiple image protocols? Recommend: iTerm2 imgcat first (the dev uses iTerm2), add kitty graphics protocol as a follow-up.

4. **Notification sounds.** Should the UI beep or play a sound when the DM finishes responding? This overlaps with E5 (ambient sound) and E6 (voice). Recommend: no sounds from the UI itself. Leave audio to the audio epics.

5. **Session management UI.** How elaborate should the save/load interface be? A file picker? A list of sessions with timestamps and summaries? Recommend: simple list with session name, date, and location for MVP (4-13). Fancy previews later.

6. **Debug mode toggle.** Should the player UI have a way to show debug info (agent routing, state diffs, response times)? Recommend: yes, behind a `/debug` command or environment variable. Show a collapsible footer panel with the last agent name, response time, and state diff. Useful for development and demonstrations.
