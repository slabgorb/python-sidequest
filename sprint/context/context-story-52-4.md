---
parent: context-epic-52.md
workflow: tdd
---

# Story 52-4: Action queue broadcast — players see each others pending actions during collect window

## Business Context

During the collect window (52-2) players are waiting. Without feedback, the UI looks frozen — they cannot tell whether the server received their input or whether they are waiting for others to act. This creates pressure to re-submit, which resets the timer and makes the problem worse.

The action queue broadcast makes the wait visible and social. As each player submits their action, all connected clients see a live list of "who has gone so far." Players see their own submission confirmed, and they see their party members' intent appearing in real time. The table question "is everyone ready?" becomes a visual UX instead of a verbal interruption. When the last player submits and the window flushes, the queue disappears and narration begins.

This is the "anyone else?" social space that makes the collect window feel like a table rather than a polling loop.

## Technical Guardrails

- **New `MessageType`:** Add `ACTION_QUEUE` to `MessageType` enum in `sidequest/server/protocol.py`.

- **Payload shape for `ACTION_QUEUE`:**
  ```json
  {
    "pending": [
      {
        "player_id": "player-abc",
        "player_name": "Eryndal",
        "action": "I search the bookshelf",
        "frame_tag": "ACTION",
        "submitted_at": 1742900000.123
      }
    ],
    "window_open": true,
    "window_expires_at": 1742900003.123
  }
  ```
  - `pending` is ordered by `submitted_at` ascending
  - `window_open: false` with an empty `pending` list signals the window has closed and narration is starting
  - `window_expires_at` is the wall-clock time (UTC epoch float) when the current timer will fire, so clients can show a countdown

- **Broadcast trigger:** `CollectWindow.submit` (from 52-2) calls an injected `broadcast_queue: Callable[[], Awaitable[None]]` after updating its internal pending list. `GameServer` provides this callable, which reads the current pending state from `CollectWindow` and broadcasts `ACTION_QUEUE` to all clients.

- **Broadcast on flush:** When the window flushes (timer fires or `flush()` is called), send one final `ACTION_QUEUE` with `window_open: false` and `pending: []` so clients know to clear the queue display.

- **`CollectWindow` additions:** Add `expires_at: float | None` property that returns the monotonic timestamp when the current timer will fire. `GameServer` converts this to a UTC epoch float for the `window_expires_at` field.

- **Client: new queue panel in `sidequest/client/views.py` or a new `QWidget`:**
  - Display while `window_open == true`: list of player names with their submitted action text and frame tag badge
  - Clear (hide or fade) when `window_open == false`
  - Highlight the current player's own entry (if their `player_id` matches)
  - Show a countdown progress bar using `window_expires_at` (refresh every 250ms via `QTimer`)

- **Player name resolution:** `GameServer` keeps `self.player_names: dict[str, str]`. When building the `ACTION_QUEUE` payload, look up each `player_id` in `player_names` to populate `player_name`. Fall back to `player_id` if name is not yet registered.

- **Frame tag display:** Show the `frame_tag` as a small badge next to the action text. Color coding: ACTION=blue, SPEECH=green, EMOTE=purple, META=orange.

- **Do NOT touch:**
  - `CollectWindow` core timer logic (only add the broadcast hook)
  - `Orchestrator` — no changes needed
  - Any TTS or render pipeline

## Scope Boundaries

**In scope:**
- `ACTION_QUEUE` in `protocol.py`
- `broadcast_queue` callback wired into `CollectWindow` from `GameServer`
- Broadcast on each `submit` and on `flush`
- `window_expires_at` in payload (for client countdown)
- Client queue panel: list of pending actions with player names, frame tag badges, countdown bar, own-entry highlight
- Tests: broadcast fires on each submit, broadcast fires on flush with `window_open: false`, payload contains correct player names and tags

**Out of scope:**
- Showing the action queue in the TUI (TUI has no collect window)
- Showing action queue in Discord (Discord narration delivery is handled separately)
- Animated "typing indicator" per player (static list is sufficient)
- Editing or cancelling a pending action via the UI (a submitted action can be replaced by resubmitting, but the UI does not offer an explicit cancel button in this story)
- Narrator progress indicator (that is 52-1's streaming story)

## AC Context

1. **`ACTION_QUEUE` in protocol:** `MessageType.ACTION_QUEUE` exists and can be imported without error. `GameMessage(type=MessageType.ACTION_QUEUE, payload={...})` serializes and deserializes correctly. Test: round-trip serialization.

2. **Broadcast fires on each submit:** When player A submits an action, all connected clients receive one `ACTION_QUEUE` message containing A's action. When player B then submits, all clients receive a second `ACTION_QUEUE` containing both A and B. Test: two mock WebSocket clients; count `ACTION_QUEUE` messages received.

3. **Payload shape is correct:** Each entry in `pending` has `player_id`, `player_name`, `action`, `frame_tag`, and `submitted_at`. `window_open` is `true` during the window and `false` after flush. Test: assert against exact payload structure.

4. **Broadcast fires on flush:** When the collect window flushes (timer or manual), one `ACTION_QUEUE` with `window_open: false` and `pending: []` is broadcast. Test: submit one action, trigger flush; assert final broadcast has empty pending list.

5. **Player names resolved:** The `player_name` field in `pending` matches `GameServer.player_names[player_id]`. If `player_names` does not contain the ID, `player_name` equals `player_id`. Test: register a player name, submit, inspect payload.

6. **`window_expires_at` is a future timestamp:** `window_expires_at` in the payload is greater than the current time when the window is open. Test: receive `ACTION_QUEUE`, assert `payload["window_expires_at"] > time.time()`.

7. **Client queue panel appears:** After receiving `ACTION_QUEUE` with `window_open: true`, the client UI shows the queue panel with at least the submitting player's name and action text. Test: inject mock `ACTION_QUEUE` message into client message handler; assert queue panel is visible and contains expected text.

8. **Client queue panel clears:** After receiving `ACTION_QUEUE` with `window_open: false`, the queue panel is hidden or empty. Test: inject `window_open: false` message; assert panel hidden.

9. **Own-entry highlight:** When the client's own `player_id` appears in `pending`, that entry is visually distinct from others (e.g., bold or differently colored). Test: inject a queue where the local `player_id` is in the list; assert the entry has the highlight CSS class.

10. **Frame tag badge rendered:** Each queue entry displays its `frame_tag` value as a visible badge. Test: inject an entry with `frame_tag: "SPEECH"`; assert the badge text "SPEECH" appears in the UI.

## Assumptions

- `CollectWindow` from 52-2 is merged before this story begins; the `broadcast_queue` hook is an extension of that component, not a rebuild
- `FramingClassifier` from 52-3 is merged before this story begins; `frame_tag` is already populated on `PendingAction`
- The client is a PySide6 QWidget application; `QTimer` is available for the countdown refresh
- `window_expires_at` is computed by converting the `CollectWindow.expires_at` monotonic time to a UTC epoch float using `time.time() + (expires_at - time.monotonic())` — this is close enough for a countdown display
- Player names are registered via the `SESSION_EVENT connect` message flow (already implemented in `app.py`) before any actions are submitted

## Interaction Patterns

**Queue state progression for a 2-player session:**
```
t=0.0  Player A submits "I grab the torch"
       → ACTION_QUEUE broadcast:
         { window_open: true, pending: [{A, "I grab the torch", ACTION}], window_expires_at: t+3 }

t=1.2  Player B submits "I draw my sword"
       → ACTION_QUEUE broadcast:
         { window_open: true, pending: [{A, "I grab the torch", ACTION}, {B, "I draw my sword", ACTION}], window_expires_at: t+4.2 }

t=4.2  Timer fires → flush
       → ACTION_QUEUE broadcast:
         { window_open: false, pending: [] }
       → Narrator begins (NARRATION_CHUNK stream starts)
```

**Client queue panel layout:**
```
┌─ Pending Actions (2s) ────────────────────┐
│ ★ Eryndal   [ACTION]  I grab the torch    │
│   Thandrel  [ACTION]  I draw my sword     │
│ ████████░░░░░░░░░░░░░░░  2.1s remaining   │
└───────────────────────────────────────────┘
```
(★ marks the local player's own entry)
