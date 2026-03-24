---
parent: context-epic-57.md
workflow: trivial
---
# Story 57-21: Retire PySide6 client — remove sidequest/client/, update pyproject.toml deps

## Business Context

With the React web client fully operational, the PySide6 desktop client is retired. This story removes the `sidequest/client/` directory and its Python dependencies from `pyproject.toml`. This eliminates PySide6, qasync, pygame-ce, sounddevice, mlx-whisper, and aiortc from the project's dependency tree.

This is a cleanup story. It should only be done after the React client reaches feature parity and has been validated in a play session. It is intentionally P3 — the old client code causes no harm sitting unused, and premature removal blocks a fallback path.

## Technical Guardrails

### Key Files to Remove

| File/Directory | Why |
|------|---------|
| `sidequest/client/` (entire directory) | PySide6 desktop client replaced by React |

### Dependencies to Remove from pyproject.toml

| Dependency | Replacement |
|---|---|
| `PySide6` | React in browser |
| `qasync` | Not needed (was Qt async bridge) |
| `pygame-ce` | Web Audio API |
| `sounddevice` | MediaStream API |
| `mlx-whisper` | Transformers.js in browser |
| `aiortc` | Browser-native WebRTC |

### Verification Steps

1. Remove `sidequest/client/` directory
2. Remove client-specific dependencies from `pyproject.toml` `[project.dependencies]` and `[project.optional-dependencies]`
3. Remove any imports of `sidequest.client` from server or game code (there should be none — verify)
4. Run `python -m pytest` — all tests pass
5. Run `ruff check .` — no import errors
6. Run `sidequest` CLI — server starts without client dependencies

### What NOT to Touch

- `sidequest/server/` — server code is unchanged
- `sidequest/voice/` — voice engines may be used by server TTS (57-5)
- `client/` (React directory) — this is the new client
- Game logic, Orchestrator, agents

## Scope Boundaries

**In scope:**
- Remove `sidequest/client/` directory
- Remove PySide6-related dependencies from `pyproject.toml`
- Remove any dead imports referencing `sidequest.client`
- Update any `__init__.py` that exports client modules
- Verify all tests pass without the removed code

**Out of scope:**
- Removing server-side voice code (Kokoro engine is reused for server TTS)
- Removing the renderer daemon
- Any functional changes to the game

## Dependencies

- **57-1 through 57-11** (core React client) — must be complete and validated
- **57-12 through 57-14** (voice, character creation) — should be functional before removing fallback

## Integration Point

**Where does this get called?** This is a deletion story. No new integration points. Verify that no remaining code imports from `sidequest.client`. The server (`sidequest/server/app.py`) never imported from the client directly — they communicate only via WebSocket.

## AC Context

### AC-1: sidequest/client/ directory removed

**What:** The `sidequest/client/` directory no longer exists.

**Verify:** Assert `sidequest/client/` does not exist on disk.

### AC-2: PySide6 dependencies removed from pyproject.toml

**What:** PySide6, qasync, pygame-ce, sounddevice, mlx-whisper, and aiortc are no longer in `pyproject.toml`.

**Verify:** Read `pyproject.toml`. Assert none of the removed dependency names appear.

### AC-3: All tests pass

**What:** `python -m pytest` passes with no errors or import failures.

**Verify:** Run `python -m pytest`. Assert exit code 0.

### AC-4: Server starts without client deps

**What:** The game server starts successfully without PySide6 installed.

**Verify:** Run `sidequest --help` (or server start command). Assert no ImportError for removed dependencies.
