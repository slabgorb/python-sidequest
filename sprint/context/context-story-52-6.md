---
parent: context-epic-52.md
workflow: tdd
---
# Story 52-6: Wire MultiplayerSession into server action handler — replace single-player dispatch with batched turns

## Business Context

The current server processes each `PLAYER_ACTION` in complete isolation: one action arrives, the orchestrator runs, one narration goes back to that player. Every player triggers their own full narrator cycle. With two players, every action freezes the game twice as fast as single-player. With four players, it's a mess — players talk over each other, the narrator responds to half-finished conversations, and the table experience breaks down completely.

`MultiplayerSession` and `TurnManager` already exist and implement the correct behavior: collect all player actions, wait for the barrier (all players submitted), compose a combined `[PARTY ACTIONS]` prompt, call the orchestrator once, and deliver narration to every player. They are just not wired to the server. This story does exactly that wiring — it is classified as a refactor because it replaces the single-player `_handle_action` dispatch path without adding new game logic. The result: the server routes `PLAYER_ACTION` messages through `MultiplayerSession`, which handles barrier sync via `TurnManager` and prompt composition via `MessageComposer`. Players stop triggering separate narrator cycles and the game starts feeling like a shared table.

## Technical Guardrails

- **Key files:**
  - `sidequest/server/app.py` — primary modification target
  - `sidequest/game/multiplayer_session.py` — wire in, do not modify logic
  - `sidequest/game/turn_manager.py` — used by `MultiplayerSession`, no changes needed
- **`GameServer` must own a `MultiplayerSession`:** Instantiate `MultiplayerSession` lazily (inside `_init_orchestrator`) after the orchestrator is ready. The session requires `orchestrator` and `players: dict[str, Character]`. Populate `players` from `state.characters` using `player_id` as the key.
- **Player join and leave lifecycle:** When a player connects (`SESSION_EVENT: connect`), call `multiplayer_session.add_player(player_id, character)` if the session is already initialized. When a player disconnects (in the `finally` block of `handle_ws`), call `multiplayer_session.remove_player(player_id)`. Guard both calls: if `MultiplayerSession` is not yet initialized, skip silently.
- **Replace `_handle_action` dispatch:** Instead of calling `self.orchestrator.handle_player_input(action)` directly, call `await self.multiplayer_session.submit_action(player_id, action)`.
  - If `TurnResult.status == TurnStatus.WAITING`: respond to the submitting player only with `TURN_STATUS {"status": "waiting", "pending": [...pending player names...]}`. Do NOT call the orchestrator. Do NOT broadcast narration.
  - If `TurnResult.status == TurnStatus.RESOLVED`: `TurnResult.narration` is a `dict[str, str]` mapping player_id to their narration. Send each player their personalized narration via `send()` (not `broadcast()`). Also broadcast all post-narration side effects (audio cues, render placeholders) to all clients.
- **TURN_STATUS "waiting" broadcast:** When a player submits and the barrier is not yet reached, broadcast `TURN_STATUS {"status": "waiting", "submitted": [player_ids_who_submitted], "pending": [player_ids_pending]}` to ALL clients so everyone can see who has and hasn't submitted. This is key to the "see each other's pending actions" experience.
- **Mode guard:** Check `TurnModeStateMachine.current` before routing to `MultiplayerSession`. In `STRUCTURED` mode, route through `MultiplayerSession`. In `FREE_PLAY` mode, also route through `MultiplayerSession` (the collect window in Story 52-2 will sit between them eventually; for now, `MultiplayerSession` works for both modes — barrier sync is the safe default). In `CINEMATIC` mode, the caller (`_dispatch`) already rejects the action before reaching `_handle_action`.
- **Post-narration side effects remain in `_handle_action`:** Voice segment dispatch, render placeholder broadcast, audio cues — all the logic after the orchestrator response — stays in `_handle_action`. The refactor is only the dispatch path change. Move the `response` string from `orchestrator.handle_player_input()` to `TurnResult.narration[player_id]` per-player, but the side-effect code remains largely unchanged.
- **Single-player compatibility:** When only one player is connected, `TurnManager` reaches the barrier immediately on the first submission. `MultiplayerSession` behaves identically to the old single-player path. This is by design — no special casing needed.
- **Error handling:** If `MultiplayerSession.submit_action()` raises, reset `TurnManager` (already done inside `_resolve_turn` on orchestrator failure) and send `ERROR` to the submitting player. Do not crash the server.
- **Do not modify:** `MultiplayerSession`, `TurnManager`, `MessageComposer`, `TurnReminder`. This story is server wiring only.

## Scope Boundaries

**In scope:**
- `GameServer` instantiates and holds a `MultiplayerSession`
- `_handle_action` routes through `MultiplayerSession.submit_action()` instead of calling orchestrator directly
- `add_player` / `remove_player` lifecycle wired to WebSocket connect/disconnect events
- `TURN_STATUS` "waiting" broadcast to all clients showing submission state
- Per-player narration delivery via `send()` (not `broadcast()`) when turn resolves
- Post-narration side effects (audio, renders, voice segments) preserved and unchanged
- Backward compatibility: single-player session works identically to before
- Unit and integration tests covering: single-player passthrough, 2-player barrier sync, player disconnect mid-turn

**Out of scope:**
- Collect window timer (Story 52-2) — `MultiplayerSession` will sit behind it eventually but that is a separate story
- Turn mode state machine (Story 52-5) — assume FREE_PLAY / STRUCTURED distinction exists and stub if 52-5 is not yet merged
- Perception rewrites (the `MultiplayerSession.perception` hook exists; leave it `None` for now)
- `TurnReminder` UI delivery (reminders are generated but not yet sent to clients as timed notifications — out of scope for this story)
- Character creation flow changes

## AC Context

1. **Single-player: behavior unchanged:** A single connected player submits "I search the room." `MultiplayerSession.submit_action()` immediately reaches the barrier (one player = instant barrier), calls the orchestrator, and the player receives `NARRATION` with the response. Latency and behavior are identical to the pre-refactor path.

2. **Two players: first submission waits:** Player A submits "I hide behind the crate." Server responds to Player A only with `TURN_STATUS {"status": "waiting"}`. Player B has NOT yet received any narration. All clients receive a broadcast showing Player A has submitted and Player B is pending.

3. **Two players: second submission resolves:** Player B then submits "I charge the guard." `TurnResult.status == RESOLVED`. Player A receives `NARRATION` with their narration (which may differ from Player B's if perception is ever enabled). Player B receives `NARRATION` with their narration. No player receives the other's narration unless it is identical (no-perception case: both get the same text via separate `send()` calls).

4. **TURN_STATUS waiting broadcast:** When any player submits, ALL connected clients receive `GameMessage(type=TURN_STATUS, payload={"status": "waiting", "submitted": ["player_a"], "pending": ["player_b"]})`. The submitting player sees confirmation they're waiting. Other players see who has and hasn't gone.

5. **Player disconnects mid-turn:** Player A submits. Player B disconnects before submitting. `remove_player("player_b")` is called on `MultiplayerSession`. Because removing the last pending player causes `TurnManager.remove_player()` to return `True` (barrier reached), `_resolve_turn()` fires with only Player A's action. The game continues without deadlock.

6. **Player joins after session init:** A new player connects after `MultiplayerSession` is already instantiated. `add_player(new_player_id, character)` is called on the session. On the next turn, the new player must submit before the barrier resolves. No crash, no "unknown player" errors.

7. **Orchestrator error during resolve:** If `orchestrator.handle_player_input()` raises during `_resolve_turn()`, `TurnManager.reset()` is called (so players can resubmit), and the submitting player (or all players) receive `ERROR {"message": "The narrator is momentarily confused. Try again."}`. The server remains operational.

8. **Post-narration side effects fire once:** Audio cues, render placeholders, and voice segment dispatch all fire exactly once per resolved turn — not once per player submission. They fire after `TurnResult.RESOLVED`, not after each `WAITING` response.

9. **`MultiplayerSession` not initialized on early message:** If a `PLAYER_ACTION` arrives before `_init_orchestrator()` completes (race condition on first connection), the server responds with `ERROR` and does not crash. Add a guard at the top of `_handle_action`.

## Assumptions

- Story 52-5 (`TurnModeStateMachine`) may not be merged when this story starts. If so, skip the mode-guard step and add a `TODO` comment. The wiring is correct regardless of mode.
- `state.characters` is the source of truth for player characters; each character has a `player_name` field that can be used to look up by `player_id` (which is set to player name at connect time — verify this assumption in `_handle_session_event`).
- `MultiplayerSession` constructor accepts `reminder_delay: float = 30.0` — use the default for now. This becomes the idle prompt timer in Story 52-8.
- `TurnReminder.collect_reminders()` is already implemented; this story does not need to wire its output to clients (that is a future story), but the timer should not block or error.
- The perception system (`MultiplayerSession.perception`) is `None` for MVP. All players receive identical narration via separate `send()` calls (same text, separate delivery).
