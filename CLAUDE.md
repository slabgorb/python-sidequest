# CLAUDE.md - Sidequest

This file provides guidance to Claude Code when working on this project.

## Project Overview

An AI Dungeon Master powered by coordinated Claude agents, so everyone gets to play. Players interact with a shared game world narrated and managed by specialized AI agents.

**Type:** CLI application
**Language:** Python 3.11+
**Build:** Hatchling

## Repository Structure

```
sidequest/
├── sidequest/               # Main package
│   ├── main.py              # CLI entry point
│   ├── orchestrator.py      # Agent coordination
│   ├── agents/              # AI agents (narrator, combat, npc, world_state)
│   ├── game/                # Game logic (character, state, rules)
│   └── comms/               # Communication (channel)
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

## Important Notes

- Agents in `sidequest/agents/` are game AI agents (narrator, combat, NPC, world state) — not Pennyfarthing workflow agents
- The orchestrator coordinates game agents, not sprint workflow
- Uses pexpect for process communication, Rich for terminal UI, Pydantic for data models
