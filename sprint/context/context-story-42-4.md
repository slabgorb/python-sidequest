---
parent: 42-context.md
workflow: tdd
---
# Story 42-4: Connect screen (URL input, player name)

## Business Context

Players need a starting point: a screen where they paste the server URL and enter their name before the game begins. This is the only screen before the narrative panel — it should be minimal, genre-appropriate in style, and fast to get through.

The UX goal: player receives a URL via text message, opens the app, pastes the URL, types their name, hits Connect. They're in. Under 30 seconds from launch to connected.

## Technical Guardrails

- **Create:** `sidequest/client/connect_screen.py` — `ConnectScreen(QWidget)`: URL `QLineEdit`, player name `QLineEdit`, Connect `QPushButton`, error `QLabel`
- **Modify:** `sidequest/client/app.py` — show `ConnectScreen` on startup; switch to main narrative layout when connected
- **On connect button press:** Validate URL (not empty, starts with `ws://` or `wss://`) and player name (not empty). If valid, call `GameClient.connect(url)` then send `SESSION_CONTROL {"command": "join", "player_id": player_id, "player_name": player_name}`. If invalid, show error in the error label.
- **Player ID generation:** Generate a UUID at connect time: `player_id = str(uuid.uuid4())`. This is the stable identity for the session — store it on the `SidequestClientApp` instance.
- **URL normalization:** Accept `wss://foo.trycloudflare.com` and `wss://foo.trycloudflare.com/ws` — normalize to always end with `/ws` before passing to `GameClient`.
- **Pre-populated URL:** If `--client <url>` was passed on the CLI, pre-populate the URL field so the player only needs to type their name and hit Connect.
- **Switching to game view:** On successful `SESSION_EVENT {"event": "player_joined"}` from server, hide `ConnectScreen` and show the narrative panel (and eventually sidebar, input bar).
- **Styling:** The connect screen uses a dark background and neutral typography (genre CSS not yet loaded). Keep it simple — one column, centered vertically.
- **Do not** create a lobby or waiting room — the screen is just a connection entry point.

## Scope Boundaries

**In scope:**
- `ConnectScreen` widget with URL field, name field, Connect button, error display
- Validation with inline error messages
- Player ID generation
- URL normalization
- Pre-population from `--client` CLI argument
- Transition from connect screen to narrative panel on successful join

**Out of scope:**
- Session history / recent servers list
- QR code scanning
- Remember-me / saved credentials
- Genre CSS on the connect screen (comes from server after connection)

## AC Context

1. **Connect screen shown on launch:** `sidequest --client ws://localhost:8765` shows the connect screen with the URL field pre-populated.

2. **Validation rejects empty fields:** Pressing Connect with an empty name field shows "Player name is required" in the error label. The WebSocket connection is not attempted.

3. **Validation rejects bad URL:** A URL that doesn't start with `ws://` or `wss://` shows "Invalid server URL — must start with ws:// or wss://" in the error label.

4. **Successful connect transitions to game view:** After `GameClient.connect()` succeeds and `SESSION_EVENT player_joined` is received, the connect screen is hidden and the `NarrativeView` is visible.

5. **Player ID is a UUID:** The `player_id` sent in the `join` message is a valid UUID4 string (matches `[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}`).

6. **URL normalized:** Connecting to `wss://foo.trycloudflare.com` (without `/ws`) results in a connection attempt to `wss://foo.trycloudflare.com/ws`.

## Assumptions

- The connect screen does not need to be genre-themed — it is shown before the genre pack CSS is received
- Player name is display-only; identity matching uses `player_id` (UUID), not name
- Connection failure (server unreachable) shows an error message; the screen stays visible for retry
