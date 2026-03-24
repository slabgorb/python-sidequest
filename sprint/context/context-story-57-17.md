---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-17: Character sheet and inventory overlays — keyboard toggle, WebSocket state sync

## Business Context

Players need to check their character sheet (stats, abilities, backstory) and inventory (items, equipment) during play. These render as overlays on top of the narrative — keyboard-toggled modal panels that do not navigate away from the game view. Data comes from `CHARACTER_SHEET` and `INVENTORY` messages from the server.

The overlays are read-only displays. Players cannot modify stats or drop items from these panels — they are inspection windows, not editors.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/components/CharacterSheet.tsx` | Character stats, abilities, backstory overlay |
| `client/src/components/InventoryPanel.tsx` | Item list, equipment slots, descriptions overlay |
| `client/src/components/OverlayManager.tsx` | Keyboard shortcut handler, overlay rendering |

### Message Types

```typescript
// CHARACTER_SHEET — sent by server on request or state change
{
  type: "CHARACTER_SHEET",
  payload: {
    name: "Kael",
    class: "Ranger",
    level: 3,
    stats: { strength: 14, dexterity: 18, ... },
    abilities: ["Tracker", "Beast Companion"],
    backstory: "Born in the Ashwood...",
    portrait_url: "/renders/kael.png"
  }
}

// INVENTORY — sent by server on request or state change
{
  type: "INVENTORY",
  payload: {
    items: [
      { name: "Elven Longbow", type: "weapon", equipped: true, description: "..." },
      { name: "Healing Potion", type: "consumable", quantity: 3, description: "..." }
    ],
    gold: 42
  }
}
```

### Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `C` | Toggle character sheet overlay |
| `I` | Toggle inventory overlay |
| `Escape` | Close any open overlay |

Only one overlay is open at a time. Opening a new one closes the previous. Shortcuts are disabled when the InputBar or aside field has focus (to avoid triggering while typing).

### OverlayManager

```typescript
function OverlayManager({ children }: { children: React.ReactNode }) {
  const [activeOverlay, setActiveOverlay] = useState<'character' | 'inventory' | null>(null);
  // Keyboard event listener (C, I, Escape)
  // Renders the active overlay on top of children
  // Backdrop click also closes overlay
}
```

### Genre CSS Integration

Overlays use genre theme variables: `--surface` for panel background, `--primary` for stat labels, `--accent` for equipped item highlights. The character sheet backstory text uses `--font-narrative`.

### What NOT to Touch

- `sidequest/server/app.py` — server already sends CHARACTER_SHEET and INVENTORY
- Character or inventory data models — server-side unchanged
- NarrativeView, InputBar — overlays render above them

## Scope Boundaries

**In scope:**
- `CharacterSheet` overlay with stats, abilities, backstory, portrait
- `InventoryPanel` overlay with item list, equipment, gold
- `OverlayManager` with keyboard shortcuts (C, I, Escape)
- Single-overlay policy (only one open at a time)
- Backdrop click to close
- Genre CSS variable integration
- Smooth enter/exit animations (CSS transitions)

**Out of scope:**
- Item use/drop/equip actions (future)
- Character editing or stat allocation
- Map overlay (57-18)
- Client-side slash commands resolving from cache (57-23)
- State mirror population (57-33)

## Dependencies

- **57-1** (React shell) — required for component rendering and WebSocket
- **57-4** (Genre CSS) — overlays use genre theme variables

## Integration Point

**Where does this get called?** `OverlayManager` wraps the game view in `App.tsx`. Character and inventory data come from `CHARACTER_SHEET` and `INVENTORY` messages via `useWebSocket`. The server sends these when the player types `/character` or `/inventory` — routed through `GameServer._handle_action()` → `Orchestrator.handle_player_input()` which returns the formatted data as narration. Alternatively, after 57-23, these resolve from local cache without a server round-trip.

## AC Context

### AC-1: Character sheet opens on 'C' key

**What:** Pressing 'C' (when InputBar is not focused) opens the character sheet overlay.

**Verify:** Press 'C'. Assert CharacterSheet component is visible. Assert it displays the character's name, stats, and abilities.

### AC-2: Inventory opens on 'I' key

**What:** Pressing 'I' opens the inventory overlay with the current item list.

**Verify:** Press 'I'. Assert InventoryPanel is visible. Assert items and gold display correctly.

### AC-3: Only one overlay at a time

**What:** Opening inventory while character sheet is open closes the character sheet first.

**Verify:** Press 'C' to open character sheet. Press 'I'. Assert character sheet is hidden. Assert inventory is visible.

### AC-4: Escape and backdrop close overlays

**What:** Pressing Escape or clicking the backdrop closes the active overlay.

**Verify:** Open an overlay. Press Escape. Assert overlay is hidden. Reopen. Click backdrop. Assert overlay is hidden.

### AC-5: Shortcuts disabled during text input

**What:** Pressing 'C' or 'I' while the InputBar is focused does not open overlays — it types the character.

**Verify:** Focus the InputBar. Press 'C'. Assert no overlay opens. Assert 'c' was typed into the input.
