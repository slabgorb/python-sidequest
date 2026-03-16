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

## Debugging the TUI

When investigating UI issues (missing panels, broken layout, sprint display problems), **use `pf tmux` commands to inspect what the user actually sees** rather than only reading YAML files:

```bash
pf tmux tui                            # Find the TUI pane for this session
pf tmux read <pane>                    # Capture visible content of a pane
pf tmux list                           # Show all panes with role and status
pf tmux window                         # Show window and all its panes
```

Look at the actual rendered output before diagnosing — the problem may be in rendering, not data.

## Multi-Session Repos (sq-1, sq-2, etc.)

This project runs multiple parallel working directories (sq-1, sq-2, etc.) against the same remote. They are the same codebase — like two developers working independently. Keep them in sync:

- **Push and pull regularly** — divergence causes missing epic shards and stale sprint indexes
- **Epic shard files** (`sprint/epic-N.yaml`) get deleted by the finish ceremony when an epic completes. If one repo finishes an epic, the other loses the shard on next pull.
- **Sprint index** (`current-sprint.yaml` epics list) must include all active epics across all sessions
- **Different branches are normal** — sq-1 may be on `develop`, sq-2 on `main`. Check before assuming sync state.
