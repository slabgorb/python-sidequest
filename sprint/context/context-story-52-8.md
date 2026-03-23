---
parent: context-epic-52.md
workflow: trivial
---
# Story 52-8: Narrator idle prompt — soft nudge when no player input for N seconds

## Business Context

At a real table, silence creates its own tension — but digital silence just looks broken. When no one at the table has typed or spoken for 30-60 seconds, the narrator should gently nudge the party: "What does the party do?" or a scene-appropriate prompt that reminds everyone the world is waiting and alive. Without this, a distracted player can accidentally pause the whole session, and new players may not realize the game is waiting on them.

This is intentionally a soft feature: it is not a forced turn, not a timeout that triggers consequences, and not a loud interruption. It is a gentle ambient reminder, the same way a human GM might look up from their notes and say "So... what do you do?" after a lull. The implementation is deliberately simple — a server-side idle timer that resets on any player input, and a narrator call that generates a brief, scene-aware nudge when the threshold is reached.

## Technical Guardrails

- **Key files:**
  - `sidequest/server/app.py` — add idle timer logic
  - `sidequest/orchestrator.py` — add or extend a method for generating an idle/nudge prompt
- **Idle timer in `GameServer`:** Add an `asyncio.Task` that tracks time since last player input.
  - `self._last_input_at: float = asyncio.get_event_loop().time()` — updated on every `PLAYER_ACTION` received.
  - `self._idle_timeout: float` — configurable, loaded from environment variable `SQ_IDLE_TIMEOUT_SECONDS` (default 45.0). Acceptable range: 10–300 seconds.
  - `self._idle_task: asyncio.Task | None` — the background polling task. Started in `_init_orchestrator()`. Cancelled in a `shutdown()` method or on server stop.
  - Poll interval: check every 10 seconds (use `asyncio.sleep(10)` loop). This is not a precise timer — ±10 seconds of jitter is acceptable.
- **Idle check loop:**
  ```python
  async def _idle_check_loop(self) -> None:
      while True:
          await asyncio.sleep(10)
          elapsed = asyncio.get_event_loop().time() - self._last_input_at
          if elapsed >= self._idle_timeout and self.clients:
              await self._send_idle_prompt()
              self._last_input_at = asyncio.get_event_loop().time()  # reset after prompt
  ```
  The `self.clients` guard ensures the nudge only fires when players are connected.
- **`_send_idle_prompt()`:** Calls the orchestrator for a short, scene-aware nudge. Does NOT use the full `handle_player_input()` pipeline (which runs through the full narrator + world state + combat agents). Instead, call a lighter method — either a new `generate_idle_nudge()` on the `Orchestrator`, or inline a short `claude -p` call using the canonical subprocess pattern from `sidequest/agents/music_director.py`.
  - The prompt should include current location and last few narration lines for context.
  - Target length: 1–2 sentences. It must feel natural, not mechanical.
  - Example outputs: "The torchlight flickers. What does the party do?", "The innkeeper glances your way, waiting.", "A distant wolf howls. The night is not getting any younger."
  - Broadcasts the nudge as `MessageType.NARRATION` with `payload={"text": nudge_text, "player_id": "narrator"}`.
- **`Orchestrator.generate_idle_nudge()`:** Add this method to `sidequest/orchestrator.py`. Accepts no player action. Uses game state (location, last narration fragment) to compose the prompt. Calls the narrator agent via the existing `claude -p` subprocess pattern. Keep it short — this must complete in under 5 seconds; the user is already idle.
- **Reset on any player input:** Every `PLAYER_ACTION`, `SESSION_EVENT: connect`, and `CHARACTER_CREATION` message received must call `self._last_input_at = asyncio.get_event_loop().time()`. Place this reset at the top of `_dispatch()` (or in `handle_ws`) so it fires on every inbound message regardless of type.
- **No prompt during CINEMATIC mode:** If `TurnModeStateMachine.current == TurnMode.CINEMATIC`, skip the idle prompt — the narrator is already active. Add a guard in `_send_idle_prompt()`. If Story 52-5 is not yet merged, add a `TODO` comment and skip the guard.
- **Do not double-prompt:** After firing a nudge, reset `_last_input_at` immediately. This prevents consecutive nudges every 10 seconds if no one responds.
- **Not a forced turn:** The nudge is delivered as `NARRATION`. It does not modify game state, does not trigger combat, does not advance the turn counter. It is purely ambient flavor.

## Scope Boundaries

**In scope:**
- `_last_input_at` tracking in `GameServer`
- `_idle_check_loop` asyncio task started in `_init_orchestrator()`
- `SQ_IDLE_TIMEOUT_SECONDS` environment variable (default 45s)
- `_send_idle_prompt()` calling `orchestrator.generate_idle_nudge()`
- `Orchestrator.generate_idle_nudge()` — short narrator subprocess call
- Broadcast result as `NARRATION` to all connected clients
- Reset timer on any inbound player message
- Guard: no prompt when no clients are connected
- Guard: no prompt during CINEMATIC mode (if 52-5 merged)

**Out of scope:**
- Per-player idle tracking (one shared timer for the whole party)
- Escalating urgency (one nudge is the limit — no repeated pestering)
- Configuring idle timeout per-session or per-genre (env var is sufficient for MVP)
- Idle timeout triggering automatic game state changes (session timeout, auto-save, etc.)
- Client-side idle indicators (spinners, "waiting" states)
- Different nudge styles per turn mode (future)

## AC Context

1. **Timer resets on player input:** When a `PLAYER_ACTION` is received, `_last_input_at` is updated to the current event loop time. A subsequent idle check within the next 45 seconds does NOT fire a nudge. Verify with a test that submits an action then checks `_last_input_at` updated.

2. **Idle prompt fires after threshold:** When no player input is received for `>= SQ_IDLE_TIMEOUT_SECONDS` seconds and at least one client is connected, `_send_idle_prompt()` is called. All connected clients receive `GameMessage(type=NARRATION, payload={"text": "<nudge>", "player_id": "narrator"})`. Verify with a test that mocks `asyncio.sleep` and `time()` to fast-forward the clock.

3. **No prompt when no clients connected:** With `self.clients == {}`, the idle timer fires but `_send_idle_prompt()` is not called. No narration is broadcast to an empty room.

4. **No double-prompt:** After `_send_idle_prompt()` fires, `_last_input_at` is reset. If no player input arrives in the next polling interval (10s), the next check sees `elapsed < idle_timeout` (because the timer just reset) and does not fire again immediately. The next nudge cannot fire until another full `idle_timeout` duration elapses.

5. **Default timeout is 45 seconds:** With `SQ_IDLE_TIMEOUT_SECONDS` not set, `self._idle_timeout == 45.0`. With `SQ_IDLE_TIMEOUT_SECONDS=30`, `self._idle_timeout == 30.0`. With an invalid value (`SQ_IDLE_TIMEOUT_SECONDS=abc`), the default 45.0 is used and a warning is logged.

6. **`generate_idle_nudge()` returns scene-aware text:** The method calls the narrator agent (via `claude -p`) with a prompt containing the current location and recent game context. It returns a string of 1–2 sentences. It does NOT return an empty string (add a fallback: `"The story awaits your next move."` if the subprocess fails or returns empty).

7. **Idle task cancelled cleanly:** When the server shuts down (or `_idle_task` is cancelled), no `CancelledError` propagates to the caller. The task handles `asyncio.CancelledError` with a `try/except` and exits cleanly.

8. **CINEMATIC guard (if 52-5 merged):** When `TurnModeStateMachine.current == TurnMode.CINEMATIC`, `_send_idle_prompt()` returns immediately without calling the orchestrator or broadcasting anything. The timer is not reset — it continues counting so the nudge fires when CINEMATIC ends.

## Assumptions

- `asyncio.get_event_loop().time()` is the correct clock for measuring elapsed time in the aiohttp event loop. Confirm at implementation time — `loop.time()` returns a monotonic float in seconds.
- The orchestrator is initialized before `_idle_check_loop` starts (it is started inside `_init_orchestrator()`), so `generate_idle_nudge()` always has a valid orchestrator instance.
- `Orchestrator.generate_idle_nudge()` is a light call — it invokes only the narrator agent, not combat or NPC agents. Acceptable latency is under 5 seconds.
- The idle timer fires "at most once" per threshold period — the double-prompt guard via `_last_input_at` reset is sufficient without needing a separate boolean flag.
- `SQ_IDLE_TIMEOUT_SECONDS` being an environment variable (rather than a game config) is acceptable: it is an operator-level tuning knob, not a player-visible setting. Document in a comment or README update if needed.
