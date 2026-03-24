---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-1: React shell — Vite + React + TS scaffold, WebSocket hook, ConnectScreen

## Business Context

This is the foundation of the React web client. A Vite + React + TypeScript project scaffold with a WebSocket connection hook and a ConnectScreen component. After this story, a player can open a URL, enter their name, connect to the existing game server, and see raw JSON messages arriving — proving the transport layer works end-to-end. Every other story in the epic depends on this.

No game logic changes. No server changes. The React client speaks the same `GameMessage` protocol the PySide6 client speaks. The server does not know or care that the client changed.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/package.json` | React 19, TypeScript, Vite |
| `client/vite.config.ts` | Dev server with WebSocket proxy to game server |
| `client/tsconfig.json` | Strict TypeScript config |
| `client/src/App.tsx` | Root component, WebSocket provider, route between ConnectScreen and game view |
| `client/src/components/ConnectScreen.tsx` | Server URL input, player name entry, "Click to enter" button |
| `client/src/hooks/useWebSocket.ts` | WebSocket lifecycle: connect, reconnect with exponential backoff, message dispatch |
| `client/src/protocol/messages.ts` | `MessageType` enum and `GameMessage` type mirroring `sidequest/server/protocol.py` |
| `client/public/index.html` | Minimal HTML shell |

### useWebSocket Hook

```typescript
interface UseWebSocketOptions {
  url: string;
  onMessage: (msg: GameMessage) => void;
  onBinaryMessage?: (data: ArrayBuffer) => void;
  reconnectMs?: number;  // initial backoff, doubles on failure
}

function useWebSocket(options: UseWebSocketOptions): {
  send: (msg: GameMessage) => void;
  connected: boolean;
  reconnecting: boolean;
};
```

Key behaviors:
- Native `WebSocket` API — no socket.io
- JSON text frames for `GameMessage`, binary frames reserved for future `VOICE_AUDIO`
- Exponential backoff reconnect (1s → 2s → 4s → 8s → max 30s)
- `send()` queues if disconnected, flushes on reconnect
- Typed to `GameMessage` for all JSON messages

### ConnectScreen Component

```typescript
function ConnectScreen({ onConnect }: {
  onConnect: (serverUrl: string, playerName: string) => void;
}) {
  // Server URL defaults to window.location (same-origin)
  // Player name is required
  // "Click to enter the game" button satisfies browser audio autoplay policy
  // On click: calls onConnect, parent switches to game view
}
```

The "Click to enter" button is mandatory — browsers block `AudioContext` creation until a user gesture. This button serves double duty: session setup and audio policy compliance.

### Protocol Mirror

`client/src/protocol/messages.ts` must mirror `sidequest/server/protocol.py` exactly:

```typescript
enum MessageType {
  PARTY_STATUS = "PARTY_STATUS",
  MAP_UPDATE = "MAP_UPDATE",
  CHARACTER_SHEET = "CHARACTER_SHEET",
  INVENTORY = "INVENTORY",
  PLAYER_ACTION = "PLAYER_ACTION",
  NARRATION = "NARRATION",
  TURN_STATUS = "TURN_STATUS",
  CHARACTER_CREATION = "CHARACTER_CREATION",
  SESSION_EVENT = "SESSION_EVENT",
  ERROR = "ERROR",
  VOICE_SIGNAL = "VOICE_SIGNAL",
  IMAGE = "IMAGE",
  AUDIO_CUE = "AUDIO_CUE",
  VOICE_TEXT = "VOICE_TEXT",
  NARRATION_CHUNK = "NARRATION_CHUNK",
  NARRATION_END = "NARRATION_END",
  ACTION_QUEUE = "ACTION_QUEUE",
  VOICE_AUDIO = "VOICE_AUDIO",
}

interface GameMessage {
  type: MessageType;
  payload: Record<string, any>;
  player_id: string;
}
```

### Vite Config

```typescript
// vite.config.ts
export default defineConfig({
  server: {
    proxy: {
      '/ws': {
        target: 'http://localhost:8080',
        ws: true,
      },
    },
  },
});
```

The dev server proxies `/ws` to the game server so the React app can connect during development without CORS issues. In production, the game server serves the React build directly (57-11).

### App.tsx State Machine

```
DISCONNECTED → (user clicks "Enter") → CONNECTING → CONNECTED → GAME_VIEW
                                          ↓                        ↓
                                       ERROR ←───── RECONNECTING ←─┘
```

On connect, `App.tsx` sends a `SESSION_EVENT` with `event: "connect"` and `player_name` — identical to what the PySide6 client sends. The server handles it the same way.

### What NOT to Touch

- `sidequest/server/app.py` — no server changes in this story
- `sidequest/server/protocol.py` — protocol mirror only, no server modifications
- Any game logic, orchestrator, or agent code
- Audio, TTS, STT — those are later stories

## Scope Boundaries

**In scope:**
- Vite + React 19 + TypeScript project scaffold in `client/`
- `useWebSocket` hook with reconnect and typed messages
- `ConnectScreen` component with server URL, player name, and "Click to enter" button
- `MessageType` enum and `GameMessage` type mirroring server protocol
- `App.tsx` with state machine routing between ConnectScreen and game view
- Vite dev server proxy config for WebSocket
- `package.json` with minimal dependencies (react, react-dom, typescript, vite)

**Out of scope:**
- NarrativeView rendering (57-2)
- InputBar (57-3)
- Genre CSS theming (57-4)
- Any audio/voice functionality (57-5 through 57-10)
- Static asset serving from game server (57-11)
- Any server-side changes

## Integration Point

**Where does this get called?** The player opens `http://localhost:5173` (Vite dev server) or `http://localhost:8080` (production, after 57-11). The React app connects to the game server's existing `/ws` WebSocket endpoint. The server receives a `SESSION_EVENT` with `event: "connect"` — identical to the PySide6 client's connection flow in `GameServer.handle_ws()` and `_handle_session_event()` in `sidequest/server/app.py`.

## AC Context

### AC-1: Vite project builds and serves

**What:** `npm run dev` starts the Vite dev server. `npm run build` produces a `client/dist/` directory with the production build.

**Verify:** Run `cd client && npm install && npm run build`. Assert `client/dist/index.html` exists. Assert `client/dist/assets/` contains JS and CSS bundles.

### AC-2: WebSocket connects to game server

**What:** `useWebSocket` establishes a WebSocket connection to the game server's `/ws` endpoint. Messages are typed to `GameMessage`.

**Verify:** Start game server. Open React app. Assert WebSocket connection establishes (readyState === OPEN). Send a `SESSION_EVENT` connect message. Assert server logs "Player registered".

### AC-3: ConnectScreen collects player info and satisfies audio policy

**What:** ConnectScreen renders server URL (defaulting to same-origin), player name input, and "Click to enter the game" button. Button click triggers `onConnect` callback.

**Verify:** Render ConnectScreen. Assert player name input is present. Assert button is present. Enter name, click button. Assert `onConnect` called with correct URL and name.

### AC-4: Reconnect with exponential backoff

**What:** When the WebSocket disconnects, `useWebSocket` attempts reconnection with exponential backoff (1s, 2s, 4s, 8s, max 30s). Reconnection re-sends the connect event.

**Verify:** Connect, then kill the server. Assert reconnection attempts at increasing intervals. Restart server. Assert connection re-establishes and `SESSION_EVENT` connect is re-sent.

### AC-5: MessageType enum mirrors server protocol

**What:** The TypeScript `MessageType` enum contains all 18 values matching `sidequest/server/protocol.py` (17 existing + VOICE_AUDIO).

**Verify:** Compare enum values in `messages.ts` against `protocol.py`. Assert all values present and identical.
