---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-27: WIRING: NarrativeView handles all server message types — NARRATION_CHUNK, IMAGE, COMBAT_EVENT, SESSION_EVENT

## Business Context

Story 57-2 built NarrativeView to handle NARRATION, NARRATION_CHUNK, NARRATION_END, and IMAGE messages. But the server sends additional message types that should appear in the narrative flow: COMBAT_EVENT (combat round results), SESSION_EVENT with `event: "ready"` (scene greetings), and TURN_STATUS (whose turn it is). This wiring story connects all remaining message types to the NarrativeView rendering pipeline.

After this story, every server event that should be visible in the narrative actually appears in it — no dropped messages, no invisible state changes.

## Technical Guardrails

### Producer: `GameServer._handle_action()`, `_handle_session_event()`, `broadcast_party_status()` in `sidequest/server/app.py`

These handlers send various message types over WebSocket. The messages already arrive at the client via `useWebSocket`. This story ensures NarrativeView renders them.

### Consumer: `NarrativeView` in `client/src/components/NarrativeView.tsx`

Expand the message handler to cover additional types:

```typescript
function handleMessage(msg: GameMessage) {
  switch (msg.type) {
    // Already handled (57-2):
    case MessageType.NARRATION:
    case MessageType.NARRATION_CHUNK:
    case MessageType.NARRATION_END:
    case MessageType.IMAGE:
      break;

    // NEW: combat events render as styled combat blocks
    case MessageType.COMBAT_EVENT:
      appendBlock({
        id: generateId(),
        html: formatCombatEvent(msg.payload),
        cssClass: 'combat-event',
        streaming: false,
      });
      break;

    // NEW: session events render as system messages
    case MessageType.SESSION_EVENT:
      if (['ready', 'player_joined', 'player_left'].includes(msg.payload.event)) {
        appendBlock({
          id: generateId(),
          html: `<p class="session-event">${msg.payload.message}</p>`,
          cssClass: 'session-event',
          streaming: false,
        });
      }
      break;

    // NEW: turn status renders as a subtle indicator
    case MessageType.TURN_STATUS:
      appendBlock({
        id: generateId(),
        html: formatTurnStatus(msg.payload),
        cssClass: 'turn-status',
        streaming: false,
      });
      break;
  }
}
```

### Message Type: Multiple existing types

| Message Type | Rendering | CSS Class |
|---|---|---|
| `COMBAT_EVENT` | Combat round results — attacker, target, result, damage | `.combat-event` |
| `SESSION_EVENT` (ready, player_joined, player_left) | System announcement | `.session-event` |
| `TURN_STATUS` | Subtle turn indicator ("Kael's turn" / "Waiting for players") | `.turn-status` |
| `ERROR` | Error message with warning styling | `.error-message` |

### Combat Event Formatting

```typescript
function formatCombatEvent(payload: Record<string, any>): string {
  // Format combat results as narrative-style blocks
  // e.g., "Kael strikes the goblin with an Elven Longbow — 12 damage!"
  // Style with genre CSS: .combat-event uses --accent for damage numbers
  return `<div class="combat-event">
    <span class="attacker">${payload.attacker}</span>
    ${payload.description}
    ${payload.damage ? `<span class="damage">${payload.damage} damage</span>` : ''}
  </div>`;
}
```

### What NOT to Touch

- `sidequest/server/app.py` — message sending unchanged
- NarrativeView streaming logic (57-2) — already works for NARRATION_CHUNK
- Genre CSS theming (57-4) — just add CSS classes that genre themes can target
- InputBar — unrelated

## Scope Boundaries

**In scope:**
- NarrativeView handles COMBAT_EVENT, SESSION_EVENT (ready/join/leave), TURN_STATUS, ERROR
- Formatting functions for each message type
- CSS classes for genre theme targeting
- Auto-scroll applies to all new block types
- Tests: each message type renders its expected DOM structure

**Out of scope:**
- Server-side message format changes
- Combat animation or visual effects (future)
- Sound effects triggered by combat events (57-28 handles audio cues)
- New message types

## Dependencies

- **57-2** (NarrativeView) — the component being extended
- **57-4** (Genre CSS) — provides CSS variable context for combat and session styling

## Integration Point

**Where does this get called?** `NarrativeView` in `client/src/components/NarrativeView.tsx` receives all messages from `useWebSocket`'s `onMessage` callback, routed by `App.tsx`. The server sends COMBAT_EVENT from combat resolution in the Orchestrator's combat agent. SESSION_EVENT messages are sent from `GameServer._handle_session_event()`. TURN_STATUS is sent from `GameServer._broadcast_turn_status()`. All in `sidequest/server/app.py`.

**Both ends:**
- **Server produces:** Various handlers in `GameServer` (`_handle_action`, `_handle_session_event`, `broadcast_party_status`) in `sidequest/server/app.py`
- **Client consumes:** `NarrativeView.handleMessage()` switch statement in `client/src/components/NarrativeView.tsx`

## AC Context

### AC-1: Combat events render in narrative

**What:** COMBAT_EVENT messages appear as styled combat blocks in the narrative flow.

**Verify:** Send a COMBAT_EVENT with attacker, description, and damage. Assert a `.combat-event` block appears in the DOM with the attacker name and damage.

### AC-2: Session events render as announcements

**What:** SESSION_EVENT "player_joined" and "player_left" render as system messages.

**Verify:** Send SESSION_EVENT with event "player_joined". Assert a `.session-event` block appears with the player's name.

### AC-3: Turn status renders as indicator

**What:** TURN_STATUS messages render as a subtle turn indicator.

**Verify:** Send TURN_STATUS with active_player "Kael". Assert a `.turn-status` block appears indicating it is Kael's turn.

### AC-4: Error messages render with warning style

**What:** ERROR messages render as visible warnings in the narrative.

**Verify:** Send an ERROR message. Assert an `.error-message` block appears with the error text.

### AC-5: Auto-scroll applies to all block types

**What:** New combat, session, turn, and error blocks trigger auto-scroll.

**Verify:** Fill the narrative to overflow. Send a COMBAT_EVENT. Assert the panel scrolls to show the new block.
