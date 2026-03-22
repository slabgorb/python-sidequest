# E50: Custom Client: Game Server & Protocol -- Epic Context

## 1. Epic Overview

E50 builds the server-side transport layer that replaces the Discord bot. The result is a WebSocket game server wrapping `MultiplayerSession`, a typed JSON message protocol, a CLI entry point (`--server` flag), image delivery via HTTP, and a Cloudflare Tunnel for remote access.

This is Phase 1 of the custom client project (see `docs/adr-custom-game-client.md`). The guiding architectural principle is the same as the Discord ADR: **don't touch the Orchestrator**. `GameServer` is a thin I/O layer — it receives JSON from clients, calls `MultiplayerSession.submit_action()`, and routes per-player narration back over WebSocket. All game mechanics (barrier-sync turns, perception rewrites, CharacterBuilder state machine) continue to work unchanged inside `MultiplayerSession`.

The server is the structural equivalent of `SidequestBot.on_message()` — one function that translates transport events into game operations. The difference is the transport: WebSocket + HTTP instead of Discord API.

### What "Done" Looks Like

- `sidequest --server` starts the WebSocket game server on port 8765, loads the genre pack, and prints a Cloudflare Tunnel URL
- A client can connect over WebSocket and exchange typed `GameMessage` JSON
- A client can submit a `PLAYER_ACTION` message and receive a `NARRATION` message back
- Session commands `join`, `save`, `load`, `start` work over `SESSION_CONTROL` messages
- Scene illustrations are served as static files via HTTP and delivered as `IMAGE` messages with a URL
- All existing tests pass; no changes to `Orchestrator`, `MultiplayerSession`, or any agent

## 2. Dependencies

### Hard Dependencies (Must Exist Before E50 Work Starts)

| Dependency | Source | Status | Why |
|---|---|---|---|
| `MultiplayerSession.submit_action()` | `sidequest/game/multiplayer_session.py` | Done | GameServer dispatches player actions through this interface |
| `MultiplayerSession.add_player()` / `remove_player()` | `sidequest/game/multiplayer_session.py` | Done | Join/leave over WebSocket |
| `TurnResult` / `TurnStatus` | `sidequest/game/multiplayer_session.py` | Done | Server reads status to decide when to deliver narration |
| `Orchestrator` | `sidequest/orchestrator.py` | Done | Passed into MultiplayerSession; server doesn't call it directly |
| `GameState.save()` / `load()` | `sidequest/game/state.py` | Done | Session management commands |
| `CharacterBuilder` state machine | `sidequest/game/character_builder.py` | Done | Driven over WebSocket for character creation |
| `SceneInterpreter` + `RenderQueue` | `sidequest/scene_interpreter.py` | Done | Wire `on_complete` callback to HTTP image delivery |
| `GenrePackLoader` | `sidequest/genre/loader.py` | Done | Server loads genre pack at startup, same as CLI |

### Downstream Dependents

| Epic | What It Needs from E50 |
|---|---|
| E42 (Client Shell & Narrative) | WebSocket server to connect to; `MessageType` enum for message dispatch |
| E43 (Game Flow) | `CHARACTER_CREATION` message type; `SESSION_EVENT` messages; `IMAGE` message + HTTP static URL |

### External Dependencies

| Dependency | Why |
|---|---|
| `aiohttp` | WebSocket server + HTTP static file serving. Not FastAPI — this is not a REST API. |
| `cloudflared` CLI | Tunnel for remote access. Installed separately; server wraps it as a subprocess. |

## 3. Design Decisions

### 3.1. aiohttp, Not FastAPI

WebSocket server with a single endpoint. FastAPI is optimized for REST + OpenAPI; aiohttp is a natural fit for WebSocket-first servers. The server only needs: one WS endpoint, one HTTP static route for images, and a health check. aiohttp handles all three cleanly.

### 3.2. GameServer Is a Thin Dispatcher

`GameServer.dispatch()` is a `match` on `MessageType`. Each case calls exactly one method on `MultiplayerSession` or `GameState`. No game logic lives in `GameServer`. This is the same principle as `SidequestBot` — Discord events → game operations, nothing more.

### 3.3. Per-Player WebSocket Map

`GameServer.clients: dict[str, WebSocketResponse]` maps `player_id` to their WebSocket connection. When `MultiplayerSession` resolves a turn and returns `TurnResult.narration: dict[str, str]`, the server iterates that dict and sends each player their personalized narration over their own WebSocket. Silent asymmetry is native — the routing happens in the dict lookup, not in any filtering logic.

### 3.4. Image Delivery via HTTP Static Serving

`RenderQueue.on_complete` fires when a scene illustration is ready. The server registers a callback that: (1) copies the image to a static directory served over HTTP, (2) sends an `IMAGE` message to the appropriate client(s) containing the HTTP URL. Clients fetch the image via that URL and render it inline. This avoids binary data over WebSocket and lets the browser engine in `QWebEngineView` handle image loading natively.

### 3.5. Cloudflare Tunnel as a Subprocess

The server starts `cloudflared tunnel --url localhost:8765` as a subprocess, parses the tunnel URL from stdout, and prints it. No Cloudflare account required (the free `trycloudflare.com` domain). This is a convenience wrapper — if `cloudflared` is not installed, the server still starts and prints the local URL.

### 3.6. No Frontend ABC

Same decision as E9 (Discord bot). The WebSocket server wraps `MultiplayerSession` differently from the Discord bot. No shared abstraction needed.

## 4. Story Breakdown

| Story | Points | Priority | Description |
|---|---|---|---|
| 41-1 | 2 | P1 | Define `MessageType` enum and `GameMessage` dataclass in `sidequest/server/protocol.py` |
| 41-2 | 3 | P1 | `GameServer` class with aiohttp WebSocket handler and `dispatch()` method |
| 41-3 | 2 | P1 | Session management commands: `join`, `leave`, `save`, `load`, `start` over `SESSION_CONTROL` |
| 41-4 | 1 | P1 | `--server` CLI flag in `main.py`, Cloudflare Tunnel subprocess wrapper, startup logging |
| 41-5 | 2 | P1 | HTTP static file route for images; wire `RenderQueue.on_complete` to `IMAGE` message delivery |

**Total: 10 points**

## 5. Risk & Mitigation

| Risk | Severity | Mitigation |
|---|---|---|
| aiohttp WebSocket and asyncio integration with Orchestrator | Low | Orchestrator is already async (`handle_player_input` is `async`). No executor bridging needed. |
| `cloudflared` not installed on host machine | Low | Detect absence, print local URL fallback, log install instructions. Never fail the server start. |
| `RenderQueue.on_complete` callback API — may need to add a callback registration mechanism | Medium | Verify current `RenderQueue` interface before 41-5. If no hook exists, add one — it's a small addition to existing code. |
| Port conflict on 8765 | Low | Make port configurable via `--port` flag. |
| Race condition: IMAGE message sent before client has rendered narration text | Low | Client renders in order of receipt. IMAGE arrives after NARRATION in same turn cycle. |

## 6. Testing Strategy

- **Unit:** `GameServer.dispatch()` is pure logic — test each `MessageType` case by mocking `MultiplayerSession`
- **Unit:** `GameMessage` serialization / deserialization round-trips (JSON → dataclass → JSON)
- **Unit:** `SESSION_CONTROL` command handler for each command variant
- **Integration:** Start a live `GameServer`, connect a `aiohttp` test client, send a `PLAYER_ACTION`, assert `NARRATION` comes back
- **Integration:** `IMAGE` delivery — mock `RenderQueue.on_complete`, assert `IMAGE` message sent with correct HTTP URL
- **Subprocess:** Verify `sidequest --server` starts and listens on port without crashing (smoke test)
- **No changes test:** Existing `MultiplayerSession` and Orchestrator tests must pass unchanged
