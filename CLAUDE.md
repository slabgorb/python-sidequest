# CLAUDE.md - Sidequest

This file provides guidance to Claude Code when working on this project.

## Project Overview

An AI Narrator powered by coordinated Claude agents, so everyone gets to play. Players interact with a shared game world narrated and managed by specialized AI agents.

**Type:** CLI application
**Language:** Python 3.11+
**Build:** Hatchling

## Repository Structure

```
sidequest/
├── sidequest/               # Main package
│   ├── main.py              # CLI entry point (--genre flag)
│   ├── orchestrator.py      # Agent coordination + genre prompt composition
│   ├── agents/              # AI agents (narrator, combat, npc, world_state)
│   ├── game/                # Game logic
│   │   ├── character.py     # Unified character model (narrative + mechanical)
│   │   ├── character_builder.py  # Character creation state machine
│   │   ├── state.py         # GameState (save/load/patch)
│   │   ├── session.py       # Session persistence
│   │   └── persistence.py   # Save/load helpers
│   ├── genre/               # Genre pack system
│   │   ├── models.py        # Pydantic models (GenrePack, Lore, Rules, etc.)
│   │   └── loader.py        # GenrePackLoader (discovery + validation)
│   └── comms/               # Communication (channel)
├── genre_packs/             # Genre pack data (YAML)
│   └── low_fantasy/         # Default genre pack
├── docs/                    # Documentation
├── .claude/                 # Claude Code configuration
├── .pennyfarthing/          # Pennyfarthing framework
├── .session/                # Active work sessions
├── repos.yaml               # Repository configuration
├── justfile                 # Task runner
└── pyproject.toml           # Python project config
```

## Build Commands

```bash
python -m pytest              # Run tests
python -m build                # Build the project
ruff check .                   # Run linter
sidequest                      # Run the application
```

## Development Workflow

### Getting Started

- Run `/pf-help` for context-aware help on any command or agent
- Run `/pf-sprint status` to see current sprint progress
- Run `/pf-sprint work` to pick up your next story

### Daily Workflow

1. `/sm` — Start or resume a story (Scrum Master handles setup)
2. Agent handoffs guide you through the workflow automatically
3. `/reviewer` — Code review when implementation is complete
4. `/sm` — Finish the story (archive, merge, Jira update)

### Key Commands

| Command | Purpose |
|---------|---------|
| `/pf-help` | Context-aware help |
| `/pf-sprint backlog` | See available work |
| `/pf-sprint work STORY` | Start a specific story |
| `/pf-theme show` | See your current persona theme |
| `/pf-workflow` | Check active workflow status |

## Git Workflow

- **Feature branches:** `feat/{story}-{description}`
- **Bug fixes:** `fix/{issue}-{description}`
- **PRs target:** `main`

## Testing

```bash
python -m pytest                       # Run all tests
python -m pytest -k "pattern"          # Run specific tests
python -m pytest --tb=short            # Shorter tracebacks
```

## CRITICAL: No Anthropic SDK — Claude CLI Only

This project runs on a **Claude Max subscription**, not API credits. All LLM calls MUST use the `claude` CLI subprocess pattern (`claude -p`), never the `anthropic` Python SDK.

- **DO:** `asyncio.create_subprocess_exec("claude", "-p", prompt, ...)`
- **DO NOT:** `from anthropic import Anthropic` / `client.messages.create(...)`
- **DO NOT:** Reference `ANTHROPIC_API_KEY` anywhere
- See `sidequest/agents/music_director.py` `_call_claude()` for the canonical pattern
- Test: `tests/test_music_director_subprocess.py` enforces this rule

## CRITICAL: Spoiler Protection — The Author is Also a Player

The creator of this project is also a player. He builds the engine that generates the worlds, but he wants to experience those worlds as a player — surprised by what the factory produces. **Protect his player experience.**

- **Fully spoilable:** `mutant_wasteland/flickering_reach` only. Show anything, discuss freely, dump content.
- **Mechanical only:** `elemental_harmony/shattered_accord` — save surgery, stat fixes, engine compatibility checks are OK. Do NOT show narrative content (quest logs, NPC backstories, trope escalation beats, active stakes).
- **Fully unspoiled:** Every other world in every genre pack. Never show trope details, NPC secrets, quest content, escalation beats, or narrative log entries. When doing bulk operations across worlds (refactors, migrations), work silently and report only structural results ("6 tropes loaded, 3 extended") — never content.

When in doubt, don't show it. A spoiled surprise cannot be unspoiled.

## Architecture

See `docs/architecture.md` for the full system design. See `project-context.md` for durable design decisions and invariants. Key points:

- **Agents** in `sidequest/agents/` are game AI agents (narrator, combat, NPC, world state) — not Pennyfarthing workflow agents
- **Orchestrator** coordinates game agents with genre-aware prompt composition
- **Genre packs** are swappable YAML directories that configure tone, rules, NPCs, and character creation. See `docs/genre-packs.md`
- **CharacterBuilder** is a state machine that drives character creation through genre-defined scenes
- Uses `claude` CLI for LLM communication, Rich for terminal UI, Pydantic for data models
