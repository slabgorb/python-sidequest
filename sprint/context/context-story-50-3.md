---
parent: 50-context.md
workflow: tdd
---
# Story 50-3: Session management commands over WebSocket

## Business Context

Players need to join a session, and the host needs to save, load, and start the game — all over WebSocket. This story wires the `SESSION_CONTROL` message type to actual game state operations: player join/leave, session save/load, and game start.

After this story, the host can type `sidequest --server`, players can send a `join` command over WebSocket, the host can send `start`, and the barrier-sync turn engine begins. Save and load work over WebSocket exactly as `/save` and `/start` do in the Discord bot.

## Technical Guardrails

- **Modify:** `sidequest/server/app.py` — add `handle_session_control()` method called from `dispatch()`
- **Commands to handle:** `join`, `leave`, `save`, `load`, `start` — these are the `command` field values in `SESSION_CONTROL` payload
- **Join flow:** `{"command": "join", "player_name": str, "player_id": str}` — add player to `self.clients`, call `self.session.add_player(player_id, character)` if session already active; send `SESSION_EVENT {"event": "player_joined", "player_id": ..., "player_name": ...}` to all clients
- **Leave flow:** `{"command": "leave"}` — call `self.session.remove_player(player_id)`, send `SESSION_EVENT {"event": "player_left"}` to all
- **Save:** `{"command": "save"}` — call `self.state.save(save_path)`, send `SESSION_EVENT {"event": "saved"}` to requester
- **Load:** `{"command": "load"}` — load `GameState`, reinitialize `MultiplayerSession`, send `SESSION_EVENT {"event": "loaded"}` with a "Previously on..." recap
- **Start:** `{"command": "start"}` — transition session to active, send `SESSION_EVENT {"event": "session_started"}` to all connected clients
- **Character selection at join:** When a player joins and characters exist in `GameState`, send a `CHARACTER_CREATION` message with `{"state": "select", "characters": [...]}` for character selection (actual selection handled in E43, this story just sends the prompt)
- **Pattern:** Reference `sidequest/discord/commands.py` `save_command` and `start_command` for the analogous Discord implementations

## Scope Boundaries

**In scope:**
- `handle_session_control()` with all five command variants
- `SESSION_EVENT` broadcast for join/leave/save/load/start
- Player registration in `self.clients` on `join`
- `GameState.save()` / `load()` calls
- "Previously on..." recap text in the `loaded` event payload

**Out of scope:**
- Full character selection / character creation flow (E43 — this story only sends the prompt)
- Auto-save after every turn (wire in 41-2, not here)
- Host-only command authorization (trust the client; this is a private session, not a public server)
- `VOICE_SIGNAL` relay

## AC Context

1. **join adds client:** After `SESSION_CONTROL {"command": "join", "player_id": "p1", "player_name": "Kael"}`, `server.clients["p1"]` is set and all connected clients receive `SESSION_EVENT {"event": "player_joined"}`.

2. **leave removes client:** After a `leave` command, `server.clients` no longer contains the player's ID and all clients receive `SESSION_EVENT {"event": "player_left"}`.

3. **save persists state:** After `SESSION_CONTROL {"command": "save"}`, `GameState.save()` is called and the requester receives `SESSION_EVENT {"event": "saved"}`.

4. **load restores session:** After `SESSION_CONTROL {"command": "load"}`, `GameState.load()` is called, `MultiplayerSession` is reinitialized with the loaded state, and all clients receive a `SESSION_EVENT {"event": "loaded", "recap": "..."}`.

5. **start activates session:** After `SESSION_CONTROL {"command": "start"}`, all connected clients receive `SESSION_EVENT {"event": "session_started"}`.

6. **Unknown command handled gracefully:** An unrecognized `command` value sends a `SESSION_EVENT {"event": "error", "message": "Unknown command: ..."}` back to the requester without crashing.

## Assumptions

- `GameState` path is configured at `GameServer` construction time (passed in, not hardcoded)
- Character selection after `join` is a fire-and-forget prompt message; E43 handles the response
- No authentication: any client that connects and sends `join` with a valid `player_id` is accepted
