# Design: Generic Multi-Game Server

## Insight

The server doesn't need to be launched with a specific genre pack. Since we compose prompts per-turn from game state + genre pack + lore (all data files), and Claude sessions are stateless (`claude -p`, not resumed conversations), a single server can host multiple games simultaneously.

## Why This Works Now

- **Prompts are per-turn** — no long-running Claude conversation to maintain per game
- **Genre packs are data** — YAML files loaded at init, not compiled into the server
- **Save files are self-describing** — `state.json` has `genre_slug`, so the server knows which pack to load
- **RAG is per-save** — `lore.db` lives in the save directory
- **Scenario packs are per-session** — assignment, clues, pacing all stored in game state

## Current Limitation

`Orchestrator.__init__` takes a single `genre_pack` and builds everything around it (sessions, composer, scene interpreter, audio pipeline). The server holds one orchestrator. This is an init-time assumption, not an architectural constraint.

## Proposed Architecture

1. **Server holds a game registry** — `dict[str, Orchestrator]` keyed by save path or session ID
2. **Client picks a game on connect** — load picker UI shows saved characters by genre + world
3. **Server lazy-inits orchestrator per game** — first player to connect to a save boots it up
4. **Genre pack resolved from save file** — `state.json.genre_slug` tells the server which pack to load
5. **Idle games can be stopped** — orchestrator.stop() frees resources when no players connected

## What Changes

- `GameServer.__init__` drops `--genre` requirement, becomes generic
- `_init_orchestrator()` becomes `_get_or_create_orchestrator(save_path)`
- Client connect flow sends save path instead of just player name
- New `/games` endpoint lists available save files with character names + genres
- Genre pack loaded on demand, not at server startup

## What Doesn't Change

- Orchestrator internals (prompt composition, agent sessions, background pipelines)
- Save/load format
- Client narrative view, audio, rendering
- Scenario pack system

## Impact

- Players can switch between games without restarting the server
- Load picker becomes trivial — server already knows all saves
- Multiplayer across different genres on same server (different save files)
- Hot-loading new genre packs without restart
