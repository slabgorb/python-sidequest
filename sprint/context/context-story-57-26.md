---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-26: WIRING: Server attaches state_delta to NARRATION and TURN_STATUS messages for client mirror

## Business Context

Story 57-22 built the client-side state mirror that merges `state_delta` fields from incoming messages. But the server does not yet attach those deltas. This wiring story modifies the server's outgoing message flow to piggyback game state changes on NARRATION and TURN_STATUS messages, feeding the client mirror.

After this story, the client cache stays fresh without dedicated state-push messages. The player's character sheet, inventory, map, and party data update incrementally as narration flows.

## Technical Guardrails

### Producer: `GameServer._send_ws()` and `GameServer._handle_action()` in `sidequest/server/app.py`

After narration completes, the server reads the current game state and computes a delta (or sends the full relevant slices) to attach to the outgoing message.

### Consumer: `useGameState.handleMessage()` in `client/src/hooks/useGameState.ts`

Already reads `msg.payload.state_delta` and merges it into cached state. No client changes needed.

### Message Type: `NARRATION` and `TURN_STATUS` (existing JSON messages, augmented payload)

```typescript
// NARRATION with state_delta piggyback
{
  type: "NARRATION",
  payload: {
    text: "You drink the potion. Warmth flows through your veins.",
    state_delta: {
      character: { hp: 30, hp_max: 30 },
      inventory: { items: [...] }
    }
  }
}

// TURN_STATUS with state_delta piggyback
{
  type: "TURN_STATUS",
  payload: {
    active_player: "player_1",
    status: "waiting",
    state_delta: {
      party: { characters: [...] }
    }
  }
}
```

### Wiring Code — Server Side

```python
# In GameServer, after narration completes
async def _attach_state_delta(self, player_id: str, payload: dict) -> dict:
    """Attach relevant game state slices to outgoing message payload."""
    state = self.orchestrator.state
    player_name = self.player_names.get(player_id, "")

    delta = {}

    # Character data for this player
    char = next((c for c in state.characters if c.player_name == player_name), None)
    if char:
        delta["character"] = {
            "name": char.name,
            "hp": char.hp,
            "hp_max": char.hp_max,
            "class": char.char_class,
            "level": char.level,
            "stats": char.stats,
        }

    # Inventory for this player
    if char and char.inventory:
        delta["inventory"] = {"items": [item.to_dict() for item in char.inventory]}

    # Party summary (visible to all)
    delta["party"] = {
        "characters": [
            {"name": c.name, "hp": c.hp, "hp_max": c.hp_max, "class": c.char_class}
            for c in state.characters
        ]
    }

    if delta:
        payload["state_delta"] = delta
    return payload
```

### Where to Call

Attach state_delta in two places:
1. After narration streaming completes (in `_handle_action()`, before or after NARRATION_END)
2. In TURN_STATUS messages (in `_broadcast_turn_status()`)

The simplest approach: add a post-narration `SESSION_EVENT` with `event: "state_sync"` that carries the full state_delta, or attach it to the NARRATION_END message payload.

### What NOT to Touch

- `useGameState` (57-22) — client already handles state_delta, no changes needed
- Orchestrator, game state — read only, no mutations
- NARRATION_CHUNK streaming — do not add deltas to streaming chunks (only to final messages)
- PerceptionRewriter — state deltas respect the same player visibility the server already enforces

## Scope Boundaries

**In scope:**
- `_attach_state_delta()` helper method on GameServer
- Attach state_delta to NARRATION_END payload after narration completes
- Attach state_delta to TURN_STATUS payload
- Only include state the player is allowed to see (use existing player filtering)
- Tests: assert state_delta present on outgoing messages, assert correct player filtering

**Out of scope:**
- True incremental diffing (send full relevant slices for now)
- Client-side changes (57-22 already handles this)
- Compression of state_delta payloads
- Rate limiting delta frequency

## Dependencies

- **57-22** (Client state mirror) — the consumer that reads state_delta
- **57-1** (React shell) — WebSocket transport

## Integration Point

**Where does this get called?** `_attach_state_delta()` is called in `GameServer._handle_action()` in `sidequest/server/app.py` after narration completes (~line 341, after NARRATION_END). It is also called in any method that sends TURN_STATUS. The client-side consumer is `useGameState.handleMessage()` in `client/src/hooks/useGameState.ts` which reads `msg.payload.state_delta` and calls `mergeDeltas()`.

**Both ends:**
- **Server produces:** `GameServer._attach_state_delta()` → augments NARRATION_END and TURN_STATUS payloads in `sidequest/server/app.py`
- **Client consumes:** `useGameState.handleMessage()` → `mergeDeltas(msg.payload.state_delta)` in `client/src/hooks/useGameState.ts`

## AC Context

### AC-1: NARRATION_END carries state_delta

**What:** After narration completes, the NARRATION_END message payload includes a `state_delta` field with current character and party data.

**Verify:** Submit a player action. Capture the NARRATION_END WebSocket message. Assert `payload.state_delta` exists and contains character data.

### AC-2: TURN_STATUS carries state_delta

**What:** TURN_STATUS messages include state_delta with party data.

**Verify:** Trigger a turn change. Capture TURN_STATUS message. Assert `payload.state_delta.party` contains character summaries.

### AC-3: State_delta respects player visibility

**What:** A player only receives state_delta for their own character details, not other players' private data (inventory, stats).

**Verify:** Set up 2 players. After narration, assert player 1's state_delta.character matches player 1's character, not player 2's.

### AC-4: Client cache updates from server deltas

**What:** End-to-end: server sends state_delta, client cache is updated.

**Verify:** Submit action that changes HP. Assert client's `getSlice('character').hp` reflects the new value after the NARRATION_END message is processed.
