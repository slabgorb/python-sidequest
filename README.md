# SideQuest

An AI Dungeon Master powered by coordinated Claude agents, so everyone gets to play.

SideQuest runs a council of specialized AI agents — narrator, combat, NPC, and world state — that collectively act as a Dungeon Master. You type actions; the system routes them to the right agent and returns narration. Swap in a genre pack to change the entire tone, rules, and setting.

## Quick Start

```bash
# Install
pip install -e .

# Play
sidequest

# Play with a different genre
sidequest --genre low_fantasy
```

Requires Python 3.11+ and a working [Claude CLI](https://docs.anthropic.com/en/docs/claude-code) installation.

## How It Works

```
              ┌──────────────┐
Player ────>  │ Orchestrator │ <── GenrePack
              └──┬───┬───┬──┘
                 │   │   │
        ┌────────┘   │   └────────┐
        v            v            v
   ┌─────────┐ ┌──────────┐ ┌─────────┐
   │Narrator │ │ Combat   │ │  NPC    │
   │ Agent   │ │ Agent    │ │  Agent  │
   └─────────┘ └──────────┘ └─────────┘
        │            │            │
        └────────────┴────────────┘
                     │
               ┌─────────────┐
               │ World State │
               └─────────────┘
```

The **Orchestrator** receives player input and routes it to the appropriate agent. Each agent runs as an interactive Claude session with a focused system prompt. After each action, the world state agent produces a JSON patch to keep the shared `GameState` consistent.

| Agent | Handles |
|-------|---------|
| **Narrator** | Exploration, description, story progression |
| **Combat** | Attacks, spells, tactical decisions |
| **NPC** | Dialogue, persuasion, social interaction |
| **World State** | State tracking, consistency enforcement |

## Genre Packs

Genre packs are YAML directories that configure tone, rules, NPCs, and character creation. The default pack is `low_fantasy` — a gritty, low-magic world where steel matters more than spells.

```
genre_packs/low_fantasy/
├── pack.yaml           # Name, version, description
├── archetypes.yaml     # Character archetypes
├── char_creation.yaml  # Scene-driven character creation
├── lore.yaml           # World lore and history
├── prompts.yaml        # Agent prompt extensions
├── rules.yaml          # Game mechanics
├── theme.yaml          # Color schemes and UI styling
├── visual_style.yaml   # Image generation style blocks
└── voice_presets.yaml  # TTS voice configuration
```

To create a new genre, add a directory under `genre_packs/` following the same structure. See `docs/genre-packs.md` for the full format.

## Terminal UI

SideQuest includes a Textual-based TUI with dedicated panels:

- **Narrative panel** — scrolling story output with Rich markup
- **Party status** — live HP bars and character stats
- **Quest log** — reactive quest tracking
- **Combat mode** — action bar and initiative tracker
- **Image panel** — inline scene art via iTerm2 imgcat
- **Character sheet** — detailed overlay on `/party` command

The layout adapts to terminal size, collapsing panels gracefully on smaller screens.

## Project Structure

```
sidequest/
├── agents/          # AI agents (narrator, combat, npc, world_state)
├── comms/           # Inter-agent communication channel
├── game/            # Game logic, character model, state, persistence
├── genre/           # Genre pack loader and Pydantic models
├── media/           # Image generation (SDXL, Flux workers, cache)
├── renderer/        # Render pipeline and display
├── ui/              # Textual app, widgets, and CSS
├── main.py          # CLI entry point
└── orchestrator.py  # Agent coordination and genre prompt composition
```

## Development

```bash
python -m pytest                 # Run tests
python -m pytest -k "pattern"    # Run specific tests
ruff check .                     # Lint
python -m build                  # Build package
```

## License

MIT
