---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-23: Client-side slash commands — /inventory /map /character /journal resolve from local cache, zero round-trip

## Business Context

When a player types `/inventory`, `/character`, `/map`, or `/journal`, the current flow sends a PLAYER_ACTION to the server, waits for the Orchestrator to format a response, and streams it back. That is a 1-2 second round-trip through Claude for what should be an instant UI action. This story intercepts slash commands in the InputBar, resolves them from the client-side state mirror (57-22), and opens the corresponding overlay (57-17, 57-18) or renders cached data directly — zero server round-trip.

The server is authoritative. The client cache is a convenience mirror. If the cache is empty (first connect, before any state has arrived), the slash command falls through to the server as a normal PLAYER_ACTION.

## Technical Guardrails

### Key Files to Create/Modify

| File | Purpose |
|------|---------|
| `client/src/commands/slashCommands.ts` | Slash command registry and resolution logic |
| `client/src/components/InputBar.tsx` | Intercept `/` prefix before sending to server |

### Slash Command Registry

```typescript
interface SlashCommand {
  name: string;
  aliases: string[];
  resolve: (state: ClientGameState) => SlashResult | null;
}

type SlashResult =
  | { action: 'overlay', overlay: 'character' | 'inventory' | 'map' }
  | { action: 'render', blocks: NarrationBlock[] }  // journal entries rendered inline
  | null;  // cache miss — fall through to server

const commands: SlashCommand[] = [
  {
    name: 'character',
    aliases: ['/character', '/char', '/c'],
    resolve: (state) => state.character ? { action: 'overlay', overlay: 'character' } : null,
  },
  {
    name: 'inventory',
    aliases: ['/inventory', '/inv', '/i'],
    resolve: (state) => state.inventory ? { action: 'overlay', overlay: 'inventory' } : null,
  },
  {
    name: 'map',
    aliases: ['/map', '/m'],
    resolve: (state) => state.map ? { action: 'overlay', overlay: 'map' } : null,
  },
  {
    name: 'journal',
    aliases: ['/journal', '/j'],
    resolve: (state) => state.journal.length > 0
      ? { action: 'render', blocks: formatJournal(state.journal) }
      : null,
  },
];
```

### InputBar Interception

```typescript
// In InputBar onSubmit handler
const handleSubmit = (action: string, aside?: string) => {
  if (action.startsWith('/')) {
    const result = resolveSlashCommand(action.trim(), gameState);
    if (result) {
      if (result.action === 'overlay') {
        setActiveOverlay(result.overlay);
      } else if (result.action === 'render') {
        appendNarrationBlocks(result.blocks);
      }
      return;  // Do NOT send to server
    }
  }
  // Not a recognized slash command or cache miss — send to server
  send({ type: MessageType.PLAYER_ACTION, payload: { action, aside }, player_id });
};
```

### Journal Rendering

`/journal` is the only slash command that renders inline in the NarrativeView rather than opening an overlay. It formats accumulated journal entries (narrative highlights, handouts from 57-24) as preformatted narration blocks.

### What NOT to Touch

- `sidequest/server/app.py` — server slash command handling remains (fallback path)
- `sidequest/orchestrator.py` — Orchestrator handles server-side slash commands unchanged
- `useGameState` (57-22) — read from it, don't modify
- OverlayManager (57-17) — use its API, don't change it

## Scope Boundaries

**In scope:**
- Slash command registry with `/character`, `/inventory`, `/map`, `/journal`
- InputBar interception of `/` prefix commands
- Resolve from client state mirror (57-22)
- Open overlays for character, inventory, map
- Render journal entries inline for `/journal`
- Fall-through to server when cache is empty
- Command aliases (`/inv`, `/char`, `/c`, `/i`, `/m`, `/j`)

**Out of scope:**
- New slash commands beyond the four listed
- Server-side slash command changes
- Command autocomplete or suggestion UI (future polish)
- `/help` command (can be added later)

## Dependencies

- **57-22** (Client state mirror) — provides the cached state to resolve from
- **57-17** (Character sheet and inventory overlays) — overlay targets
- **57-18** (Map overlay) — overlay target for `/map`
- **57-3** (InputBar) — the component that intercepts commands

## Integration Point

**Where does this get called?** `InputBar.tsx` calls `resolveSlashCommand()` from `client/src/commands/slashCommands.ts` before sending a PLAYER_ACTION. The resolver reads from `useGameState` (57-22) which holds cached state from server messages. If the resolver returns a result, InputBar either calls `setActiveOverlay()` on the `OverlayManager` (57-17) or appends narration blocks to `NarrativeView` (57-2). If the resolver returns null (cache miss), InputBar sends a normal PLAYER_ACTION to the server via `useWebSocket.send()`.

## AC Context

### AC-1: /inventory opens inventory overlay from cache

**What:** Typing `/inventory` opens the inventory overlay without a server round-trip.

**Verify:** Populate inventory cache via an INVENTORY message. Type `/inventory` and submit. Assert inventory overlay opens. Assert no PLAYER_ACTION WebSocket message was sent.

### AC-2: /character opens character sheet from cache

**What:** Typing `/character` (or `/char` or `/c`) opens the character sheet overlay.

**Verify:** Populate character cache. Type `/char`. Assert character sheet overlay opens. Assert no server message sent.

### AC-3: Cache miss falls through to server

**What:** If the client cache is empty for the requested data, the slash command is sent to the server as a PLAYER_ACTION.

**Verify:** Do not populate character cache. Type `/character`. Assert a PLAYER_ACTION message is sent to the server with action "/character".

### AC-4: /journal renders inline

**What:** Typing `/journal` renders accumulated journal entries in the NarrativeView as preformatted blocks.

**Verify:** Populate journal cache with 3 entries. Type `/journal`. Assert 3 narration blocks appear in the NarrativeView. Assert no server message sent.

### AC-5: Unknown slash commands pass through

**What:** Unrecognized slash commands (e.g., `/attack`) are sent to the server as normal PLAYER_ACTION.

**Verify:** Type `/attack goblin`. Assert PLAYER_ACTION sent to server with action "/attack goblin".
