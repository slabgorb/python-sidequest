---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-18: Map overlay — cartography display with fog of war, keyboard toggle

## Business Context

Players need to see where they are in the world. The map overlay renders cartography data from `MAP_UPDATE` messages as a visual map with fog of war — explored areas are visible, unexplored areas are obscured. This is a keyboard-toggled overlay (M key) that layers on top of the narrative.

The server already sends `MAP_UPDATE` messages with location data and explored regions. The React component renders this data visually. Fog of war is client-side rendering — the server only sends data for areas the player has explored (silent asymmetry).

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/components/MapOverlay.tsx` | Map rendering with fog of war, current location marker |

### MAP_UPDATE Message

```typescript
{
  type: "MAP_UPDATE",
  payload: {
    current_location: "The Ashwood Tavern",
    region: "Eldergrove",
    explored: [
      { name: "The Ashwood Tavern", x: 5, y: 3, type: "settlement", connections: ["Forest Path"] },
      { name: "Forest Path", x: 6, y: 4, type: "road", connections: ["The Ashwood Tavern", "Ruins"] }
    ],
    fog_bounds: { width: 20, height: 15 }
  }
}
```

### MapOverlay Component

```typescript
function MapOverlay({ mapData, onClose }: {
  mapData: MapState;
  onClose: () => void;
}) {
  // Renders explored locations as nodes on a grid
  // Connections between locations as paths/lines
  // Current location highlighted with a marker
  // Unexplored areas covered by fog (semi-transparent overlay)
  // Pan and zoom via mouse drag and scroll wheel
  // Location type icons (settlement, road, dungeon, wilderness)
}
```

### Fog of War Rendering

The fog is a CSS/SVG overlay that covers the full map bounds. Explored locations punch holes in the fog. Simple approach: render the fog as a dark semi-transparent layer and use CSS clip-path or SVG mask to reveal explored areas with a soft radial gradient around each explored node.

### Keyboard Integration

The map overlay registers with the `OverlayManager` from 57-17. Pressing 'M' toggles the map. Escape closes it. Same single-overlay policy — opening the map closes character sheet or inventory.

### What NOT to Touch

- `sidequest/server/app.py` — MAP_UPDATE generation is unchanged
- `sidequest/game/state.py` — world state is unchanged
- OverlayManager keyboard handling (57-17) — just add 'M' to the shortcut map

## Scope Boundaries

**In scope:**
- `MapOverlay` component rendering explored locations and connections
- Fog of war covering unexplored areas
- Current location marker
- Pan and zoom interaction
- Location type icons
- Keyboard toggle via OverlayManager ('M' key)
- Genre CSS integration for map styling

**Out of scope:**
- Interactive map actions (click to travel)
- Mini-map in the sidebar
- Real-time position tracking during combat
- Procedural map generation (server handles this)
- State mirror population (57-33)

## Dependencies

- **57-1** (React shell) — required for component rendering
- **57-17** (OverlayManager) — keyboard shortcut system
- **57-4** (Genre CSS) — map styling uses genre theme variables

## Integration Point

**Where does this get called?** `MapOverlay` is rendered by the `OverlayManager` in `App.tsx` when the 'M' key is pressed. Map data comes from `MAP_UPDATE` messages via `useWebSocket`. The server sends MAP_UPDATE via `GameServer._broadcast_map_update()` in `sidequest/server/app.py` after location changes. After 57-23, `/map` can also resolve from local cache.

## AC Context

### AC-1: Explored locations render as nodes

**What:** MAP_UPDATE data renders explored locations as labeled nodes on the map.

**Verify:** Send MAP_UPDATE with 3 explored locations. Assert 3 nodes render with correct names and types.

### AC-2: Connections render between locations

**What:** Connected locations have visible paths between them.

**Verify:** Send 2 connected locations. Assert a path element connects them visually.

### AC-3: Current location is highlighted

**What:** The player's current location has a distinct visual marker.

**Verify:** Send MAP_UPDATE with current_location set. Assert the corresponding node has an active marker class/style.

### AC-4: Fog of war covers unexplored areas

**What:** Areas outside explored locations are covered by a semi-transparent fog layer.

**Verify:** Send MAP_UPDATE with explored nodes covering a small area of the fog_bounds. Assert the fog overlay is present. Assert explored areas are visually clear while unexplored areas are obscured.

### AC-5: Map toggles on 'M' key

**What:** Pressing 'M' opens the map overlay. Pressing 'M' again or Escape closes it.

**Verify:** Press 'M'. Assert map overlay is visible. Press 'M'. Assert map overlay is hidden.
