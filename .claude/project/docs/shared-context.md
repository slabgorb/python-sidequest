# Shared Context - Sidequest

## Project

- **Name:** Sidequest
- **Description:** AI Dungeon Master powered by coordinated Claude agents
- **Sprint Status:** `sprint/current-sprint.yaml`
- **Active Work:** `.session/{story-id}-session.md`
- **Agent Framework:** Pennyfarthing (pf CLI)

### Tech Stack

| Component | Language | Framework | Notes |
|-----------|----------|-----------|-------|
| Core | Python 3.11+ | Pydantic | Data models and validation |
| CLI/UI | Python | Rich | Terminal interface |
| Agents | Python | pexpect | Process-based agent communication |
| Build | Python | Hatchling | Package building |

### Repo Structure

```
sidequest/
├── sidequest/               # Main package
│   ├── main.py              # CLI entry point (sidequest command)
│   ├── orchestrator.py      # Coordinates AI game agents
│   ├── agents/              # AI game agents
│   │   ├── narrator.py      # Story narration
│   │   ├── combat.py        # Combat resolution
│   │   ├── npc.py           # NPC behavior
│   │   └── world_state.py   # World tracking
│   ├── game/                # Game mechanics
│   │   ├── character.py     # Character models
│   │   ├── state.py         # Game state management
│   │   └── rules.py         # Game rules engine
│   └── comms/               # Inter-agent communication
│       └── channel.py       # Message channels
├── .claude/                 # Claude Code config
├── .pennyfarthing/          # Pennyfarthing framework
└── .session/                # Active work sessions
```

## Git Branch Strategy

- **All work:** Feature branches
- **Branch from:** `main`
- **PRs target:** `main`
- **Naming:** `feat/{story}-{description}` or `fix/{issue}-{description}`

## Testing Commands

```bash
python -m pytest                       # Run all tests
python -m pytest -k "pattern"          # Run specific tests
python -m pytest --tb=short            # Shorter tracebacks
```

## Building

```bash
python -m build                        # Build distribution
ruff check .                           # Lint
```
