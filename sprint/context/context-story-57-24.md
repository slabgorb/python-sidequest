---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-24: Handout persistence — one-time asset delivery cached locally, viewable from journal anytime

## Business Context

The Narrator delivers handouts during play — maps, letters, portraits, clues. These are one-time assets: the server sends them once, and the player should be able to view them again anytime from their journal. This story caches handout assets in the client state mirror and makes them viewable from the `/journal` command.

Handouts are `IMAGE` messages with a `handout: true` flag in the payload. They differ from inline scene illustrations in that they are persistent — a letter found in Act 1 should be readable in Act 3. Scene illustrations are ephemeral mood-setting; handouts are narrative artifacts the player keeps.

## Technical Guardrails

### Key Files to Create/Modify

| File | Purpose |
|------|---------|
| `client/src/hooks/useGameState.ts` | Add journal entries for handout messages |
| `client/src/components/JournalView.tsx` | Handout gallery accessible from /journal |

### Handout Detection

```typescript
// IMAGE message with handout flag
{
  type: "IMAGE",
  payload: {
    url: "/renders/ancient_letter_001.png",
    tier: "handout",
    description: "A weathered letter found in the captain's quarters",
    handout: true,
    render_id: "abc123"
  }
}
```

When `useGameState` receives an IMAGE message with `handout: true`, it appends the asset to the journal array:

```typescript
if (msg.type === MessageType.IMAGE && msg.payload.handout) {
  appendJournal({
    type: 'handout',
    url: msg.payload.url,
    description: msg.payload.description,
    timestamp: Date.now(),
    render_id: msg.payload.render_id,
  });
}
```

### JournalView Component

```typescript
function JournalView({ entries }: { entries: JournalEntry[] }) {
  // Grid of handout thumbnails with descriptions
  // Click opens full-size image in a lightbox
  // Sorted by timestamp (most recent first)
  // Empty state: "No handouts yet."
}
```

### localStorage Persistence

Handouts are stored in the `journal` array of `ClientGameState` (57-22). They survive page reloads via localStorage. The URL is stored, not the image data — images are fetched from the server when viewed. If the server is unreachable, the browser cache may serve them.

### What NOT to Touch

- `sidequest/server/app.py` — the server already sends IMAGE messages; the `handout` flag may need to be added to the render pipeline but that is server-side scope
- NarrativeView inline image rendering — handout images still appear inline when first delivered; this story adds persistence, not changes to initial display
- `useGameState` core logic — just add journal append

## Scope Boundaries

**In scope:**
- Detect `handout: true` flag on IMAGE messages
- Append handout assets to journal array in client state
- `JournalView` component with thumbnail grid and lightbox
- localStorage persistence of journal entries
- Integration with `/journal` slash command (57-23)
- De-duplication (same render_id is not added twice)

**Out of scope:**
- Server-side handout flag addition (may need a small server change to tag handout images)
- Narrative highlight extraction (future: auto-detect important narrative moments)
- Export/share handouts
- Handout annotations or player notes

## Dependencies

- **57-22** (Client state mirror) — journal array storage
- **57-23** (Slash commands) — `/journal` renders the journal view
- **57-2** (NarrativeView) — handouts also render inline on first delivery

## Integration Point

**Where does this get called?** The `useGameState` hook in `client/src/hooks/useGameState.ts` detects IMAGE messages with `handout: true` in its message handler. It appends them to the `journal` array which persists to localStorage. The `JournalView` component is rendered by the slash command `/journal` (57-23) or could be added to the OverlayManager as a 'J' keyboard shortcut. The server sends IMAGE messages from `GameServer._handle_action()` in `sidequest/server/app.py` after the render pipeline produces an image.

## AC Context

### AC-1: Handout images cached in journal

**What:** When an IMAGE message with `handout: true` arrives, it is stored in the journal array.

**Verify:** Send an IMAGE message with `handout: true`. Assert `getSlice('journal')` contains an entry with the image URL and description.

### AC-2: Journal survives page reload

**What:** Handout journal entries persist in localStorage and are restored on mount.

**Verify:** Add a handout to journal. Unmount and remount useGameState. Assert journal still contains the handout.

### AC-3: JournalView renders handout gallery

**What:** The JournalView component renders a thumbnail grid of cached handout images.

**Verify:** Populate journal with 3 handout entries. Render JournalView. Assert 3 thumbnail images are displayed with descriptions.

### AC-4: Lightbox opens on thumbnail click

**What:** Clicking a handout thumbnail opens the full-size image in a lightbox overlay.

**Verify:** Render JournalView with entries. Click a thumbnail. Assert a lightbox overlay appears with the full-size image.

### AC-5: Duplicate handouts are not added

**What:** If the same render_id arrives again (reconnect, replay), the journal does not get a duplicate entry.

**Verify:** Send the same IMAGE handout message twice (same render_id). Assert journal contains exactly 1 entry for that render_id.
