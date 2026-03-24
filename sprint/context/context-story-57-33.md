---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-33: WIRING: State mirror populates PartyPanel, map overlay, inventory modal from cached game state

## Business Context

Stories 57-15 (PartyPanel), 57-17 (character sheet and inventory overlays), and 57-18 (map overlay) each render data from direct WebSocket messages. Story 57-22 built the client state mirror that caches all this data in localStorage. This wiring story connects the UI components to the state mirror so they can render from cache — even if the direct message was missed (reconnect, tab switch) or hasn't arrived yet for this session.

After this story, opening the character sheet always shows data (from cache), the PartyPanel renders on reconnect without waiting for a fresh PARTY_STATUS, and the map persists across page reloads.

## Technical Guardrails

### Producer: `useGameState` in `client/src/hooks/useGameState.ts`

Exposes cached game state slices:

```typescript
const { state, getSlice } = useGameState();
const party = getSlice('party');        // PartyState | null
const character = getSlice('character'); // CharacterState | null
const inventory = getSlice('inventory'); // InventoryState | null
const map = getSlice('map');             // MapState | null
```

### Consumer: UI Components

```typescript
// PartyPanel — reads from cache, falls back to empty
<PartyPanel
  characters={party?.characters ?? []}
  collapsed={sidebarCollapsed}
  onToggle={() => setSidebarCollapsed(!sidebarCollapsed)}
/>

// CharacterSheet — reads from cache
<CharacterSheet character={character} />

// InventoryPanel — reads from cache
<InventoryPanel inventory={inventory} />

// MapOverlay — reads from cache
<MapOverlay mapData={map} onClose={closeOverlay} />
```

### Dual Data Source Pattern

Components should render from the **most recent data available**, whether from a direct WebSocket message or the state mirror cache. The state mirror is always updated by direct messages (57-22 already handles this), so components can simply read from the state mirror for all cases:

```typescript
// In App.tsx — single source of truth via state mirror
const { state } = useGameState();

// Components read from state mirror, which is updated by:
// 1. Direct messages (PARTY_STATUS, CHARACTER_SHEET, etc.)
// 2. state_delta piggybacks (from 57-26)
// 3. localStorage restoration on page reload
```

This eliminates the need for components to separately handle direct messages AND cache. The state mirror is the mediator.

### Reconnect Behavior

On reconnect (page reload, tab restore), the state mirror restores from localStorage. Components render immediately with cached data. When the server sends fresh state messages, the cache updates and components re-render with current data.

### Empty State

If the cache is empty (first ever connect, no data received yet), components render empty states:
- PartyPanel: "Waiting for party..."
- CharacterSheet: "No character data"
- InventoryPanel: "No inventory data"
- MapOverlay: "No map data"

### What NOT to Touch

- `useGameState` (57-22) — just read from it
- PartyPanel, CharacterSheet, InventoryPanel, MapOverlay component internals — just pass cached data as props
- Server-side state sending — unchanged

## Scope Boundaries

**In scope:**
- Wire PartyPanel to read from `useGameState.getSlice('party')`
- Wire CharacterSheet to read from `useGameState.getSlice('character')`
- Wire InventoryPanel to read from `useGameState.getSlice('inventory')`
- Wire MapOverlay to read from `useGameState.getSlice('map')`
- Remove duplicate direct-message handling from components (state mirror is the mediator)
- Empty state rendering for each component
- Tests: components render from cache on mount, update when cache changes

**Out of scope:**
- useGameState implementation (57-22)
- state_delta attachment (57-26)
- Component UI changes — just data source wiring
- Real-time state subscriptions or optimistic updates

## Dependencies

- **57-22** (Client state mirror) — provides cached state
- **57-15** (PartyPanel) — component to wire
- **57-17** (Character sheet and inventory overlays) — components to wire
- **57-18** (Map overlay) — component to wire

## Integration Point

**Where does this get called?** `App.tsx` calls `useGameState()` and passes the cached slices as props to `PartyPanel`, `CharacterSheet`, `InventoryPanel`, and `MapOverlay`. The state mirror receives updates from `useWebSocket` message handlers. Components re-render when the state mirror updates.

**Both ends:**
- **State mirror produces:** `useGameState` exposes `getSlice()` in `client/src/hooks/useGameState.ts`, fed by WebSocket messages and localStorage
- **UI consumes:** `PartyPanel` reads `party`, `CharacterSheet` reads `character`, `InventoryPanel` reads `inventory`, `MapOverlay` reads `map` — all in their respective component files under `client/src/components/`

## AC Context

### AC-1: PartyPanel renders from cache on mount

**What:** PartyPanel renders character cards from cached party state without waiting for a PARTY_STATUS message.

**Verify:** Populate party cache. Mount PartyPanel. Assert character cards render immediately.

### AC-2: Character sheet shows cached data

**What:** Opening the character sheet overlay shows cached character data.

**Verify:** Populate character cache. Press 'C' to open overlay. Assert character name, stats, and abilities display from cache.

### AC-3: Inventory renders from cache

**What:** Opening inventory overlay shows cached items.

**Verify:** Populate inventory cache. Press 'I'. Assert items display correctly from cache.

### AC-4: Map persists across page reload

**What:** Map data cached in localStorage renders after page reload.

**Verify:** Receive MAP_UPDATE. Reload page. Press 'M' to open map. Assert explored locations render from restored cache.

### AC-5: Cache updates propagate to components

**What:** When a new PARTY_STATUS message updates the cache, PartyPanel re-renders with the new data.

**Verify:** Render PartyPanel from cache with 2 characters. Send PARTY_STATUS with 3 characters. Assert PartyPanel updates to show 3 characters.

### AC-6: Empty cache shows empty state

**What:** With no cached data, components render empty states instead of errors.

**Verify:** Clear localStorage. Mount PartyPanel. Assert "Waiting for party..." or equivalent empty message displays.
