---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-22: Client state mirror — server piggybacks game state on messages, client caches in localStorage

## Business Context

The React client needs to know the current game state to render overlays (character sheet, inventory, map, party) without round-tripping to the server every time a player presses a key. This story builds the client-side state mirror: the server piggybacks `state_delta` fields on outgoing messages, and the client merges them into a local cache backed by localStorage.

After this story, the client maintains a reasonably fresh copy of the player's visible game state. Slash commands (57-23) and overlay panels (57-33) can read from this cache instead of asking the server.

The server already has all the data — GameState, party info, inventory, map. This story adds a lightweight delta piggyback to existing outgoing messages so the client can build up state incrementally. No new message types. No new server endpoints.

## Technical Guardrails

### Key Files to Create/Modify

| File | Purpose |
|------|---------|
| `client/src/hooks/useGameState.ts` | Client-side state store — merge deltas, persist to localStorage |
| `client/src/protocol/state.ts` | TypeScript types for game state slices |

### State Structure

```typescript
interface ClientGameState {
  character: CharacterState | null;   // from CHARACTER_SHEET payloads
  inventory: InventoryState | null;   // from INVENTORY payloads
  party: PartyState | null;           // from PARTY_STATUS payloads
  map: MapState | null;               // from MAP_UPDATE payloads
  session: SessionState | null;       // from SESSION_EVENT payloads
  journal: JournalEntry[];            // accumulated narrative highlights + handouts
  lastUpdated: number;                // timestamp
}
```

### Delta Merge Strategy

The client state mirror updates from two sources:

1. **Full state messages:** When the server sends `CHARACTER_SHEET`, `INVENTORY`, `PARTY_STATUS`, or `MAP_UPDATE`, the entire payload replaces that slice of client state.

2. **state_delta piggyback:** When the server sends `NARRATION` or `TURN_STATUS` messages, it can include an optional `state_delta` field in the payload with partial updates:

```typescript
// NARRATION message with state_delta piggyback
{
  type: "NARRATION",
  payload: {
    text: "You find a healing potion on the shelf.",
    state_delta: {
      inventory: { items: [{ name: "Healing Potion", ... }] },
      character: { hp: 28, hp_max: 30 }
    }
  }
}
```

The client merges `state_delta` into the corresponding state slices using shallow merge (top-level keys replace, nested objects are replaced wholesale — not deep-merged).

### useGameState Hook

```typescript
function useGameState(): {
  state: ClientGameState;
  updateSlice: (slice: keyof ClientGameState, data: any) => void;
  mergeDeltas: (deltas: Record<string, any>) => void;
  getSlice: <K extends keyof ClientGameState>(key: K) => ClientGameState[K];
} {
  // Initialize from localStorage on mount
  // Merge updates and persist to localStorage on change
  // Debounce localStorage writes (100ms)
}
```

### localStorage Persistence

```typescript
const STORAGE_KEY = 'sq-game-state';

// On mount
const saved = localStorage.getItem(STORAGE_KEY);
const initial = saved ? JSON.parse(saved) : emptyState();

// On change (debounced)
localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
```

State survives page reloads. Cleared on new session connect (different server/player combo).

### Message Handler Integration

The hook subscribes to WebSocket messages and routes them:

```typescript
function handleMessage(msg: GameMessage) {
  // Full state messages → replace slice
  switch (msg.type) {
    case MessageType.CHARACTER_SHEET:
      updateSlice('character', msg.payload);
      break;
    case MessageType.INVENTORY:
      updateSlice('inventory', msg.payload);
      break;
    case MessageType.PARTY_STATUS:
      updateSlice('party', msg.payload);
      break;
    case MessageType.MAP_UPDATE:
      updateSlice('map', msg.payload);
      break;
  }
  // Delta piggyback → merge
  if (msg.payload.state_delta) {
    mergeDeltas(msg.payload.state_delta);
  }
}
```

### What NOT to Touch

- `sidequest/server/app.py` — state_delta attachment is 57-26 (wiring story)
- Game state, Orchestrator — unchanged
- NarrativeView, InputBar — unchanged

## Scope Boundaries

**In scope:**
- `useGameState` hook with state store, slice updates, delta merge
- `ClientGameState` TypeScript type definitions
- localStorage persistence with debounced writes
- Message handler routing for full state messages
- Delta merge from `state_delta` piggyback field
- State cleared on new session
- Tests: delta merge, localStorage round-trip, slice replacement

**Out of scope:**
- Server-side state_delta attachment (57-26)
- Slash command resolution from cache (57-23)
- Populating UI components from cache (57-33)
- Conflict resolution (server is authoritative — last write wins)
- Offline state editing

## Dependencies

- **57-1** (React shell + WebSocket) — required for message routing

## Integration Point

**Where does this get called?** `useGameState` is called by `App.tsx` and provides state to child components via props or context. It receives messages from the `useWebSocket` hook. The state_delta payloads are attached server-side by story 57-26 in `GameServer._send_ws()` or `GameServer._handle_action()` in `sidequest/server/app.py`. Until 57-26 is done, the hook still works — it just only receives full state messages, not deltas.

## AC Context

### AC-1: Full state messages update slices

**What:** Receiving a CHARACTER_SHEET message replaces the `character` slice in client state.

**Verify:** Send CHARACTER_SHEET with character data. Assert `getSlice('character')` returns the sent data.

### AC-2: state_delta merges into existing state

**What:** A NARRATION message with a `state_delta` field merges the delta into the appropriate slices.

**Verify:** Set initial character state with hp=30. Send NARRATION with `state_delta: { character: { hp: 24 } }`. Assert character.hp is now 24.

### AC-3: State persists in localStorage

**What:** State survives page reload.

**Verify:** Update character slice. Unmount and remount the hook. Assert character data is restored from localStorage.

### AC-4: State cleared on new session

**What:** Connecting with a different player name or server URL clears stale state.

**Verify:** Set character state. Simulate new session connect with different player_id. Assert all slices are null.

### AC-5: Multiple deltas merge correctly

**What:** Rapid state_delta merges from sequential messages accumulate correctly.

**Verify:** Send 3 NARRATION messages with different state_delta fields (inventory, party, character). Assert all 3 slices reflect the latest data.
