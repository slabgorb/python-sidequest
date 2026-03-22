---
parent: 42-context.md
workflow: tdd
---
# Story 42-3: WebSocket client connection and message dispatch

## Business Context

The client needs a persistent WebSocket connection to the game server to receive narration and send actions. This story creates `GameClient`: the aiohttp WebSocket client that connects to the server URL, receives `GameMessage` JSON in a loop, and dispatches each message to the appropriate handler.

After this story, `NARRATION` messages received from the server call `NarrativeView.append_narration()`. The full receive loop is wired; sending actions (Story 42-5) and the connect screen (Story 42-4) complete the interaction.

## Technical Guardrails

- **Create:** `sidequest/client/connection.py` — `GameClient` class
- **`GameClient.__init__`:** Takes `url: str` and a `dispatch: dict[MessageType, Callable]` handler map
- **`async def connect()`:** Opens `aiohttp.ClientSession().ws_connect(url)`, stores the WebSocket, starts the receive loop as an asyncio task
- **`async def _receive_loop()`:** `async for msg in ws:` — parse `GameMessage.from_json(msg.data)`, look up `msg.type` in the handler dict, call the handler with `msg.payload`. Handle `WSMsgType.CLOSE` and `WSMsgType.ERROR` gracefully.
- **`async def send(msg_type: MessageType, payload: dict, player_id: str | None = None)`:** Constructs a `GameMessage` and sends via `ws.send_str(msg.to_json())`
- **Reconnection:** If the WebSocket drops, wait 5 seconds and retry `connect()` up to 3 times. Emit a `SESSION_EVENT`-style notification to the UI on reconnect attempt and success.
- **Handler registration pattern:** The main app constructs `GameClient` with a handler dict at instantiation — not via a registration method. Example:
  ```python
  client = GameClient(url, dispatch={
      MessageType.NARRATION: self._on_narration,
      MessageType.IMAGE: self._on_image,
      ...
  })
  ```
- **Thread safety:** All handler calls happen on the asyncio event loop (qasync). No `QMetaObject.invokeMethod` needed — Qt slots can be called directly from the qasync loop.
- **Do not** use `asyncio.run()` — use `asyncio.ensure_future()` to start the receive loop task within the qasync loop.

## Scope Boundaries

**In scope:**
- `GameClient` with `connect()`, `send()`, `_receive_loop()`, and reconnect logic
- Dispatch to handlers registered at construction time
- `NARRATION` handler wired to `NarrativeView.append_narration()`
- `SESSION_EVENT` handler (basic: log and optionally update UI status label)
- `TURN_STATUS` handler (basic: log for now; sidebar in E43)
- Connection error display (show error in narrative panel as a system message)

**Out of scope:**
- `IMAGE` handler implementation (stub only — E43 wires it to `NarrativeView.append_image()`)
- `CHARACTER_CREATION` handler (E43)
- `PARTY_STATUS` handler (E43)
- Actual `SESSION_CONTROL` join message (Story 42-4 sends this after the connect screen)

## AC Context

1. **GameClient connects:** `await client.connect()` establishes a WebSocket connection to a running `GameServer` without error.

2. **NARRATION dispatched:** When the server sends a `NARRATION` message, the registered `on_narration` handler is called with the payload dict.

3. **NARRATION appears in panel:** After the full wiring, a `NARRATION` message from the server causes text to appear in `NarrativeView`.

4. **send() transmits correctly:** Calling `await client.send(MessageType.PLAYER_ACTION, {"action": "look around"})` causes the server to receive a parseable `GameMessage` with the correct type and payload.

5. **Reconnect attempted on drop:** When the WebSocket closes unexpectedly, the client waits 5 seconds and retries. A reconnect attempt log message appears.

6. **Unknown message type handled:** A message with an unrecognized `type` is logged as a warning and discarded — the receive loop continues.

## Assumptions

- `aiohttp` is already in `pyproject.toml` (added for server in E41)
- The server URL passed in may be `ws://`, `wss://`, or `http(s)://` — aiohttp `ws_connect` handles both WS and WSS
- Handler functions are sync (plain methods, not coroutines) for simplicity; if any handler needs to be async, wrap with `asyncio.ensure_future()`
