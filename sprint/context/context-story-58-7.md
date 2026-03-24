---
parent: context-epic-58.md
workflow: tdd
---
# Story 58-7: Session manager — load/save/switch games without server restart, genre pack swap at session boundary

## Business Context

The current `SessionManager` (`sidequest/game/session.py`) only handles load + recap. Save is scattered across Orchestrator (`_auto_save`, slash command `/save`). There's no way to switch between saved games or swap genre packs without restarting the server. This story creates a full session lifecycle manager that coordinates with the extracted services (58-2 through 58-6) to enable session switching.

This is the prerequisite for the game lobby (58-8) where players pick a save/genre on connect.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/game/session.py` | **MODIFY** — Extend SessionManager with `save()`, `new_session()`, `switch_session()`, `list_saves()`, `current_session_id` |
| `sidequest/orchestrator.py` | **MODIFY** — Use SessionManager for all save/load operations, call `bind_genre()` on session switch |
| Tests | Extend `tests/test_session_*.py` or create new test file |

### Existing SessionManager (sidequest/game/session.py)

Currently has:
- `__init__(session_dir)` — takes a single save directory
- `load()` → `SessionResult(state, narrative_entries, recap)`
- `_generate_recap()` — "Previously On..." text

Needs to gain:
- `save(state)` — persist state + narrative log to session_dir
- `new_session(genre_slug, world_slug)` → `SessionResult` — create fresh GameState, set up save dir
- `switch_session(session_id)` → `SessionResult` — load a different save
- `list_saves()` → `list[SaveInfo]` — enumerate available saves with metadata
- `current_session_id` property

### Session Switch Flow

```
1. User requests session switch (via lobby or command)
2. SessionManager.save(current_state)  — persist current session
3. SessionManager.switch_session(target_id) — load target state
4. Orchestrator.bind_genre(new_genre_pack) — re-bind if genre changed
5. ScenarioInitializer.init_scenario() — re-init if scenario session
6. Return SessionResult with new state + recap
```

### Save Directory Layout

```
saves/
├── low_fantasy/
│   └── default/
│       ├── state.json
│       ├── narrative_log.jsonl
│       └── cumulative/
│           └── depth_unlocks.yaml
├── mutant_wasteland/
│   └── my_campaign/
│       ├── state.json
│       └── narrative_log.jsonl
└── saves.json  # index of all saves with metadata
```

### Critical Constraints

- `bind_genre()` (58-2) must be called when switching to a different genre pack
- Existing `_auto_save()` in StateUpdateProcessor (58-4) must use SessionManager.save()
- Save must be atomic — don't corrupt state on crash (write to temp, rename)
- `list_saves()` must work even when saves.json doesn't exist (scan directory)

## Scope Boundaries

**In scope:**
- Extend SessionManager with save/switch/list/new operations
- Wire into Orchestrator for session lifecycle
- Atomic save (write + rename)
- Save index (saves.json) for fast enumeration
- Genre pack swap on session switch via bind_genre()

**Out of scope:**
- Game lobby UI (58-8)
- Multiplayer session management (existing MultiplayerSession stays separate)
- Cloud save / remote storage

## AC Context

1. `SessionManager.save(state)` persists state.json and narrative_log.jsonl atomically
2. `SessionManager.new_session(genre_slug)` creates fresh GameState and save directory
3. `SessionManager.switch_session(session_id)` loads a different save and returns SessionResult
4. `SessionManager.list_saves()` returns available saves with genre, character names, last played
5. Orchestrator calls `bind_genre()` when genre changes during session switch
6. All existing tests pass, new tests verify full session lifecycle
