# Architecture

## Overview

SideQuest runs a council of Claude AI agents that collectively act as a Dungeon Master. One human operator types actions; the system routes them to specialist agents and returns narration.

```
                 ┌──────────────┐
  Player ──────> │ Orchestrator │ <── GenrePack (optional)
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

## Components

### Orchestrator (`orchestrator.py`)

The hub. Receives player input, routes it to the right agent, and manages game state updates.

- Accepts an optional `GenrePack` to augment agent prompts with genre-specific tone and rules
- Each agent runs as a `ClaudeSession` (interactive `claude` CLI process)
- After each action, the world_state agent produces a JSON patch to update `GameState`

### Agents (`agents/`)

Four specialist agents, each with a focused system prompt:

| Agent | Handles | Prompt Extension |
|-------|---------|-----------------|
| **Narrator** | Exploration, description, story progression | Genre tone and atmosphere |
| **Combat** | Attacks, spells, tactical decisions | Combat rules and magic level |
| **NPC** | Dialogue, persuasion, social interaction | NPC personality and faction context |
| **World State** | State tracking, JSON patches | World consistency rules |

Each agent exports a `compose_prompt(base, extension)` function. When a genre pack is loaded, the orchestrator calls these to append `[GENRE CONTEXT]` blocks to the base system prompts.

### Genre System (`genre/`)

Genre packs are directories of YAML files that configure the game's tone, rules, and content.

- **`GenrePack`** — Pydantic model aggregating all pack data
- **`GenrePackLoader`** — Discovers packs in `genre_packs/`, validates YAML, returns `GenrePack` instances
- Pack name validation prevents path traversal (`^[a-zA-Z0-9][a-zA-Z0-9_-]*$`)

See `docs/genre-packs.md` for the full genre pack format.

### Game State (`game/`)

| Module | Purpose |
|--------|---------|
| `character.py` | Unified character model (narrative identity + mechanical stats) |
| `character_builder.py` | State machine for character creation through genre scenes |
| `state.py` | `GameState` — shared truth for all agents (save/load/patch) |
| `session.py` | Session persistence |
| `narrative_character.py` | Narrative state and relationship models |
| `rules.py` | Game rules |

### Character Creation Flow

The `CharacterBuilder` drives character creation as a state machine:

```
IDLE ──start()──> IN_PROGRESS ──scenes──> CONFIRMATION ──build()──> COMPLETE
```

1. Initialize with a `GenrePack` (loads scenes from `char_creation.yaml`)
2. Walk through each scene: player picks a choice or enters freeform text
3. Choices are validated against genre rules (allowed classes, races)
4. Mechanical effects accumulate (race hints, class hints, personality traits)
5. At confirmation, `set_name()` and `generate_stats()`, then `build()` produces a `Character`
6. Builder state serializes via `to_dict()`/`from_dict()` for mid-creation saves

### CLI (`main.py`)

Entry point. Parses `--genre` flag (default: `low_fantasy`), runs character setup, boots the orchestrator, and enters the main game loop.

```bash
sidequest                    # Run with default low_fantasy genre
sidequest --genre cosmic     # Use a different genre pack
```
