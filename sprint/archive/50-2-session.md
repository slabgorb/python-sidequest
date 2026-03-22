---
story_id: "50-2"
jira_key: ""
epic: "50"
workflow: "tdd"
---
# Story 50-2: WebSocket server with aiohttp wrapping MultiplayerSession

## Story Details
- **ID:** 50-2
- **Jira Key:** Not assigned
- **Workflow:** tdd
- **Stack Parent:** none (standard feature)
- **Points:** 3

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22 | - | - |

## Story Context

### Business Context
This story builds the core server: `GameServer`, an aiohttp-based WebSocket server that receives `GameMessage` JSON from clients, dispatches to `MultiplayerSession`, and delivers per-player narration back over the correct WebSocket connection.

After this story, a developer can connect to the server with `wscat` or an aiohttp test client, submit a `PLAYER_ACTION`, and receive a `NARRATION` back. This is the critical path to a playable game without Discord.

### Technical Guardrails
- **Create:** `sidequest/server/app.py` — `GameServer` class
- **Pattern:** `GameServer.__init__(orchestrator: Orchestrator)` — stores orchestrator, initializes `self.clients: dict[str, WebSocketResponse] = {}` and `self.session: MultiplayerSession | None = None`
- **Pattern:** `async def handle_ws(request: web.Request) -> web.WebSocketResponse` — the aiohttp WebSocket handler. Reads messages in a loop, parses `GameMessage.from_json()`, calls `self.dispatch(player_id, msg)`.
- **Pattern:** `async def dispatch(self, player_id: str, msg: GameMessage)` — `match msg.type:` with cases for `PLAYER_ACTION`, `VOICE_SIGNAL`, `SESSION_CONTROL`. Each case calls exactly one method on `self.session` or `self.state`. No game logic in `dispatch`.
- **Pattern for narration delivery:** After `TurnStatus.RESOLVED`, iterate `result.narration.items()` and call `await self.send(player_id, MessageType.NARRATION, {"text": narration})` for each entry. This is where per-player silent asymmetry is enforced — each client gets only its own entry from the dict.
- **Helper:** `async def send(self, player_id: str, msg_type: MessageType, payload: dict)` — looks up `self.clients[player_id]`, sends `GameMessage(type=msg_type, payload=payload, player_id=player_id).to_json()`.
- **aiohttp app setup:** `web.Application()`, route `/ws` → `handle_ws`, `web.run_app(app, port=8765)`.
- **Do not** import from `sidequest.discord` — the server is an independent transport, not a wrapper around Discord code.
- **Reference:** `SidequestBot.on_message()` in `sidequest/discord/bot.py` for the structural pattern of thin dispatch.

### Scope Boundaries
**In scope:**
- `GameServer` class with WebSocket handler and `dispatch()` method
- Client connection tracking (`self.clients` dict)
- `PLAYER_ACTION` dispatch → `MultiplayerSession.submit_action()` → `NARRATION` delivery
- `TURN_STATUS` message sent to all clients when turn resolves (pending list)
- Basic error handling: unknown `player_id`, `MultiplayerSession` not initialized, malformed JSON

**Out of scope:**
- Session management commands (`join`, `save`, `load`) — Story 50-3
- CLI entry point (`--server` flag) — Story 50-4
- Image delivery — Story 50-5
- `VOICE_SIGNAL` dispatch (stub only — relay to other clients, no implementation logic needed yet)
- Character creation handling
- `MultiplayerSession` initialization (pass it in; the server doesn't construct it)

### Acceptance Criteria
1. **WebSocket accepts connections:** An aiohttp test client can connect to `ws://localhost:8765/ws` without error.
2. **PLAYER_ACTION dispatches correctly:** Sending `GameMessage(type=PLAYER_ACTION, payload={"action": "I look around"}, player_id="p1").to_json()` calls `session.submit_action("p1", "I look around")`.
3. **NARRATION delivered per-player:** When `TurnStatus.RESOLVED`, client "p1" receives a `NARRATION` message containing only `result.narration["p1"]`, and client "p2" receives only `result.narration["p2"]`. Neither receives the other's text.
4. **TURN_STATUS sent on WAITING:** When not all players have submitted, a `TURN_STATUS` message with `{"status": "waiting", "pending": [...]}` is sent back to the submitting client.
5. **Malformed JSON is handled:** Sending invalid JSON logs an error and sends no reply; the connection stays open.
6. **Unknown player_id is handled:** A `PLAYER_ACTION` from an unregistered `player_id` sends an error `SESSION_EVENT` message back, does not crash.

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

No deviations logged yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
