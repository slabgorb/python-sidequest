---
workflow: tdd
---

# Story 41-3: Game state backup system — versioned snapshots with restore

## Business Context

Game state is now a high-value player artifact. The 2026-03-22 playtest produced 197 lore entries, detailed NPC relationships, quest lines, and 3 days of narrative history — all living in a single `state.json` file at `~/.sidequest/saves/{genre}/{world}/state.json`. A bad world_state patch, a corrupted save, or an accidental overwrite destroys hours of collaborative play.

The existing save system has `autosave.json` and `latest.json` but no versioning — each save overwrites the previous. There's also a `saves-playtest-{timestamp}` directory from a previous session, suggesting manual backup was attempted. We need automated, versioned snapshots that players (or the system) can restore from.

## Technical Guardrails

- **Read:** `sidequest/game/session.py` and `sidequest/game/persistence.py` — understand the current save/load mechanism.
- **Read:** `sidequest/orchestrator.py` — `_auto_save()` and `_sync_state()` are the auto-save entry points called after every turn.
- **Modify:** The save system to maintain a rolling window of versioned snapshots alongside the current `state.json`.
- **Do NOT** change the `GameState` model or serialization format — snapshots are just copies of the same JSON.
- **Do NOT** add cloud backup or network features — this is local filesystem only.

## Scope Boundaries

**In scope:**
- Versioned snapshot directory: `~/.sidequest/saves/{genre}/{world}/snapshots/`
- Snapshot naming: `state-{ISO-timestamp}.json` (e.g., `state-2026-03-22T13-52-58.json`)
- Snapshot frequency: every N turns (configurable, default 5) and on explicit `/save`
- Rolling window: keep last M snapshots (configurable, default 20), delete oldest
- Restore command: `/restore` or `/load-snapshot` that lists available snapshots and loads one
- Pre-save validation: before overwriting state.json, verify the new state parses as valid GameState

**Out of scope:**
- Cloud backup / sync
- Diff-based incremental saves (full JSON copies are fine at this scale)
- Automatic restore on corruption detection (manual restore is sufficient)
- Cross-session save management UI

## AC Context

1. **Snapshots created on save cadence:** After every 5th turn (configurable), a snapshot is written to the snapshots directory with a timestamped filename. Verify by running 10 turns and checking the directory.

2. **Rolling window enforced:** When the snapshot count exceeds the configured limit (default 20), the oldest snapshot is deleted. Verify by setting limit to 3 and creating 5 snapshots.

3. **Explicit save creates snapshot:** When a player runs `/save`, a snapshot is created in addition to updating `state.json`. Verify by running `/save` and checking both files exist.

4. **Restore loads a snapshot:** A restore command lists available snapshots by timestamp and loads the selected one, replacing the current `state.json` and reloading the orchestrator's state. Verify by modifying state, restoring an earlier snapshot, and confirming the old state is active.

5. **Pre-save validation:** Before writing `state.json`, the serialized JSON is deserialized back into a `GameState` to catch corruption. If validation fails, the write is aborted and the previous state.json is preserved. Verify by attempting to save an intentionally corrupted state dict.

## Assumptions

- State files are typically 50-200KB — 20 snapshots is ~2-4MB, negligible
- `_auto_save()` is called reliably after every turn (confirmed in orchestrator)
- The save directory structure already exists and is created at game start
- ISO timestamps in filenames sort lexicographically = chronologically
