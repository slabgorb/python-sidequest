# Story 57-1: React shell — Vite + React + TypeScript scaffold with WebSocket hook and ConnectScreen

## Acceptance Criteria

1. Vite + React + TypeScript project scaffolded under `client/` directory
2. shadcn/ui installed and configured as the component library
3. `useGameSocket` custom hook connects to the existing WebSocket server (`sidequest/server/app.py`)
4. Hook handles connect/disconnect/reconnect and message parsing per `sidequest/server/protocol.py` MessageType enum
5. `ConnectScreen` component — player enters name/genre, initiates WebSocket connection
6. Basic app shell with routing placeholder for future views
7. Dev server proxies WebSocket to the sidequest game server
8. All components have tests (vitest + testing-library)

## Technical Approach

### Stack
- Vite + React 19 + TypeScript
- shadcn/ui (Tailwind CSS + Radix primitives)
- vitest + @testing-library/react for tests
- WebSocket native API (no socket.io — server uses raw WS via aiohttp)

### Key Files
- `client/` — new React app root
- `client/src/hooks/useGameSocket.ts` — WebSocket hook matching server protocol
- `client/src/screens/ConnectScreen.tsx` — initial connection UI
- `client/src/App.tsx` — shell with router placeholder

### Server Protocol Reference
The server at `sidequest/server/app.py` uses aiohttp WebSockets with JSON messages following `sidequest/server/protocol.py`:
- `MessageType` enum: NARRATION, PLAYER_ACTION, SESSION_EVENT, AUDIO_CUE, IMAGE, etc.
- `GameMessage` dataclass with `type`, `payload`, `player_id` fields
- Wire format: `{"type": "NARRATION", "payload": {...}, "player_id": "..."}`

### Constraints
- No socket.io — raw WebSocket to match aiohttp server
- shadcn/ui for all UI components (user requirement)
- Client lives in `client/` subdirectory, separate from Python package
