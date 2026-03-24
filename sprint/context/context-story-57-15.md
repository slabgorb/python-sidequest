---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-15: PartyPanel — character portraits, HP bars, status effects sidebar

## Business Context

Players need to see their party at a glance — who is in the session, their character portraits, health, and active status effects. The PartyPanel is a collapsible sidebar showing character cards updated in real-time via `PARTY_STATUS` messages from the server.

Silent asymmetry is preserved: the server only sends party data the player is allowed to see. The React component renders whatever it receives without filtering — the privacy boundary is server-side in `PerceptionRewriter`.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/components/PartyPanel.tsx` | Sidebar component with character cards |
| `client/src/components/CharacterCard.tsx` | Individual character card — portrait, HP bar, status effects |

### PARTY_STATUS Message

```typescript
// Server → Client
{
  type: "PARTY_STATUS",
  payload: {
    characters: [
      {
        player_id: "abc",
        name: "Kael",
        portrait_url: "/renders/kael_portrait.png",
        hp: 24,
        hp_max: 30,
        status_effects: ["poisoned", "inspired"],
        class: "Ranger",
        level: 3
      }
    ]
  }
}
```

### PartyPanel Component

```typescript
interface PartyPanelProps {
  characters: CharacterSummary[];
  collapsed: boolean;
  onToggle: () => void;
}

function PartyPanel({ characters, collapsed, onToggle }: PartyPanelProps) {
  // Collapsed: shows only portrait icons in a vertical strip
  // Expanded: shows full character cards with HP, status, class
  // Toggle button at top of sidebar
  // Keyboard shortcut: 'P' toggles panel
}
```

### CharacterCard Component

```typescript
function CharacterCard({ character }: { character: CharacterSummary }) {
  // Portrait image (fallback to initials if no portrait)
  // Name and class/level
  // HP bar (color-coded: green > 50%, yellow > 25%, red <= 25%)
  // Status effect badges (icons/text from genre CSS)
}
```

### HP Bar Styling

The HP bar uses CSS variables from the genre theme for colors. Base implementation:
- Green (`--hp-healthy` or `#4caf50`) above 50%
- Yellow (`--hp-warning` or `#ff9800`) above 25%
- Red (`--hp-critical` or `#f44336`) at or below 25%

### Collapsed Mode

When collapsed, the panel shows only portrait thumbnails in a vertical strip — minimal screen real estate. Hovering a portrait shows a tooltip with name and HP. This preserves the Primer metaphor: the narrative panel dominates.

### What NOT to Touch

- `sidequest/server/app.py` — PARTY_STATUS generation is unchanged
- `PerceptionRewriter` — privacy filtering is server-side
- NarrativeView — separate component
- Any game logic

## Scope Boundaries

**In scope:**
- `PartyPanel` sidebar component with collapse/expand
- `CharacterCard` with portrait, HP bar, status effects
- `PARTY_STATUS` message handling
- Collapsed icon strip mode
- Keyboard toggle ('P' key)
- HP bar color coding
- Status effect badges
- Genre CSS variable integration
- Portrait fallback (initials when no image)

**Out of scope:**
- Character sheet overlay (57-17)
- Inventory display (57-17)
- Map overlay (57-18)
- State mirror population (57-33) — this story handles direct PARTY_STATUS messages; 57-33 wires cached state
- Interactive actions on character cards (future)

## Dependencies

- **57-1** (React shell) — required for WebSocket message handling
- **57-4** (Genre CSS) — character cards use genre theme variables

## Integration Point

**Where does this get called?** `PartyPanel` is rendered by `App.tsx` as a sidebar alongside `NarrativeView`. It receives character data from `PARTY_STATUS` messages via the `useWebSocket` hook. The server sends `PARTY_STATUS` via `GameServer._broadcast_party_status()` in `sidequest/server/app.py`, which is called after state changes (combat, status effects, player join/leave).

## AC Context

### AC-1: Character cards render from PARTY_STATUS

**What:** When a PARTY_STATUS message arrives, character cards render with name, portrait, HP bar, and status effects.

**Verify:** Send PARTY_STATUS with 3 characters. Assert 3 CharacterCard components render. Assert names and HP values match the payload.

### AC-2: HP bar color-coded by health percentage

**What:** The HP bar changes color based on current HP as a percentage of max HP.

**Verify:** Render a character with 80% HP. Assert bar is green. Render at 30%. Assert yellow. Render at 20%. Assert red.

### AC-3: Panel collapses to icon strip

**What:** Clicking the toggle button or pressing 'P' collapses the panel to portrait thumbnails only.

**Verify:** Assert panel starts expanded. Click toggle. Assert panel shows only portrait icons. Assert NarrativeView expands to fill the space.

### AC-4: Portrait fallback for missing images

**What:** If `portrait_url` is empty or the image fails to load, the card shows character initials as a fallback.

**Verify:** Render a character with no portrait_url. Assert initials badge appears instead of an image.

### AC-5: Status effect badges display

**What:** Active status effects render as badges on the character card.

**Verify:** Send a character with status_effects ["poisoned", "inspired"]. Assert two status badges render with correct text.
