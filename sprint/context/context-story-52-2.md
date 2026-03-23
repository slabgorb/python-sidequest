---
parent: context-epic-52.md
workflow: tdd
---

# Story 52-2: Collect window — adaptive timer batches player actions before narrator call

## Business Context

In the current server, every `PLAYER_ACTION` message immediately triggers a full narrator cycle. In a multiplayer session this means that whichever player types fastest gets their action narrated while others' actions are silently dropped or queued out of context. The table feels like a race condition rather than a collaborative story.

The collect window is the server-side gate that holds incoming actions for a brief period, waits to see if more players submit, then sends the entire batch to the narrator as one turn. The delay scales with party size: a solo player experiences no delay, a small party waits up to 3 seconds, a full table waits up to 5 seconds. The timer resets whenever a new action arrives within the window, creating a natural "anyone else?" pause.

This story builds the foundational batching component that all subsequent multiplayer pacing work (52-4, 52-6) depends on.

## Technical Guardrails

- **New file:** `sidequest/server/collect_window.py` — `CollectWindow` class
  - Constructor: `CollectWindow(on_flush: Callable[[list[PendingAction]], Awaitable[None]], timer_for_count: Callable[[int], float] | None = None)`
  - Method: `async def submit(player_id: str, action: str, frame_tag: str = "") -> None` — adds to pending, resets timer, broadcasts pending queue to all clients (via callback or injected broadcast fn)
  - Method: `async def flush() -> None` — cancels timer, fires `on_flush` with current batch, clears state
  - Method: `async def start() -> None` / `async def stop() -> None` — lifecycle management
  - Internal timer: `asyncio.create_task` with `asyncio.sleep(delay)` for the countdown; cancel and recreate on each `submit`

- **Timer table (default):**
  - 0 players pending → 0s (flush immediately — solo player path)
  - 1 player pending → 0s (single input, no wait)
  - 2-3 players pending → 3s
  - 4+ players pending → 5s
  - Delay is determined by the count of connected players on the server, not the count of actions already received

- **`PendingAction` dataclass:** `player_id: str`, `action: str`, `frame_tag: str`, `submitted_at: float` (from `time.monotonic()`)

- **Integration point:** `GameServer._handle_action` in `app.py` currently calls `self.orchestrator.handle_player_input(action)` directly. After this story, it calls `self.collect_window.submit(player_id, action)`. The `on_flush` callback (wired in `GameServer`) calls `MultiplayerSession.submit_action` (52-6) or falls back to direct orchestrator call for solo play.

- **Broadcast during window:** When a new action arrives, `CollectWindow` must broadcast the current pending list to all clients so players can see who has submitted. This is the `ACTION_QUEUE` message defined in 52-4 — `CollectWindow` calls an injected `broadcast_queue: Callable` that the server provides.

- **Player count source:** `CollectWindow` needs to know how many players are connected to pick the right delay. Inject `player_count: Callable[[], int]` at construction time — the server provides `lambda: len(self.clients)`.

- **Idempotency:** If a player submits a second action during the same window, replace their existing pending action (last write wins). Do not accumulate duplicates.

- **Do NOT touch:**
  - `MultiplayerSession` (that is 52-6's job)
  - `Orchestrator.handle_player_input` (only the server integration changes)
  - Any client-side code in this story

## Scope Boundaries

**In scope:**
- `sidequest/server/collect_window.py` — `CollectWindow`, `PendingAction` dataclass
- `sidequest/server/app.py` — wire `CollectWindow` into `_handle_action`; `CollectWindow` initialized in `GameServer.__init__` or lazy in `_init_orchestrator`
- Timer: adaptive delay based on connected player count
- Timer reset on each new submission within the window
- Idempotent duplicate submission (replace, not append)
- Flush triggers `on_flush` callback with the full batch
- Tests: timer fires after delay, timer resets on new submission, flush called with correct batch, duplicate submission replaces previous

**Out of scope:**
- `ACTION_QUEUE` broadcast message shape and client rendering (52-4)
- Wiring the flush output into `MultiplayerSession` (52-6)
- Turn mode state machine (52-5) — `CollectWindow` does not implement free play vs. combat vs. cinematic
- Any changes to `Orchestrator` itself
- Narrator idle prompt (52-8)

## AC Context

1. **Solo player — zero delay:** When `len(clients) == 1`, submitting an action flushes immediately (no timer wait). Test: mock `player_count` returning 1; assert `on_flush` called within 50ms of `submit`.

2. **Two players — 3-second timer:** When `player_count` returns 2, the first `submit` starts a 3-second timer. After 3 seconds `on_flush` is called with the one pending action. Test with mocked `asyncio` sleep or time acceleration.

3. **Timer resets on second submission:** If player A submits at t=0 and player B submits at t=2s (3s window), the flush does not fire until t=5s (2s reset). Test: two submits 100ms apart; assert flush happens at 3s from the second submit, not the first.

4. **Batch contains both actions:** After both players submit in a 2-player session, `on_flush` receives a list with exactly two `PendingAction` items, each with the correct `player_id` and `action`. Test: two sequential `submit` calls; inspect `on_flush` argument.

5. **Duplicate submission replaces:** If the same `player_id` submits twice within a window, `on_flush` receives exactly one `PendingAction` for that player (the second submission). Test: same `player_id`, two different action strings; assert only the second action appears in the batch.

6. **Manual flush:** Calling `flush()` directly cancels the pending timer and calls `on_flush` immediately with whatever is in the batch. Test: submit one action, immediately call `flush()`, assert `on_flush` fires before the timer would expire.

7. **Empty flush is a no-op:** Calling `flush()` with no pending actions does not call `on_flush`. Test: `flush()` on a fresh `CollectWindow`; assert `on_flush` not called.

8. **Player count lookup is live:** If `player_count` changes between submits (a third player joins mid-window), the next timer reset uses the updated count. Test: `player_count` mock returns 2 on first call and 4 on second; assert second reset uses 5s delay.

## Assumptions

- The asyncio event loop is already running when `CollectWindow` is used (it runs inside aiohttp)
- `time.monotonic()` is used for `submitted_at` timestamps, not `time.time()`
- The `on_flush` callback is an async coroutine; `CollectWindow` awaits it
- `CollectWindow` is not thread-safe — it runs entirely in the asyncio event loop, consistent with the rest of the server
- The 0s solo delay means submitting while no timer is running flushes synchronously within the same `submit` call (no task created)

## Interaction Patterns

**Timer lifecycle during a 2-player session:**
```
t=0.0s  Player A submits "I open the door"       → timer starts (3s)
t=1.5s  Player B submits "I ready my crossbow"   → timer RESETS (3s from now)
t=4.5s  Timer fires                               → on_flush([A's action, B's action])
```

**Duplicate submission:**
```
t=0.0s  Player A submits "I attack"    → timer starts
t=1.0s  Player A submits "I dodge"     → replaces previous; timer resets
t=4.0s  Timer fires                    → on_flush([{player_A, "I dodge"}])
```
