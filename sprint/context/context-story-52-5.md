---
parent: context-epic-52.md
workflow: tdd
---
# Story 52-5: Turn mode state machine — free play vs structured combat vs cinematic, narrator-driven transitions

## Business Context

The core playtest complaint driving Epic 52 is that every player action triggers a full narrator cycle, freezing the game for everyone. But not all moments in a game session are created equal: casual exploration (where players should be able to act freely and loosely), structured combat (where simultaneous blind submission and strict turn order matter), and scripted cinematic moments (where the narrator is in control and players should not be submitting input at all) each demand different pacing rules.

Without a mode concept, the server must treat every moment the same way — and it can't. A collect-window timer doesn't make sense during a narrator-driven cutscene. Barrier-sync doesn't make sense during casual banter. This story introduces `TurnMode` as the authoritative state machine that governs server behavior: how long to wait, whether to enforce submission barriers, and whether to accept input at all. The narrator (via state patches or explicit markers in narration output) and the intent router (via combat detection) drive transitions. Getting this right is the prerequisite for every other pacing story in Epic 52 to behave correctly.

## Technical Guardrails

- **Create:** `sidequest/server/turn_mode.py` — the new `TurnMode` state machine. Do not spread turn-mode logic into `app.py` or `multiplayer_session.py`; keep it in this module.
- **Three modes with distinct server semantics:**
  - `FREE_PLAY` — collect window is open; any player can act at any time; no barrier sync required; narrator responds when the collect window closes or when enough actions accumulate. This is the default starting mode.
  - `STRUCTURED` — barrier sync active; all connected players must submit before the narrator cycle fires; the collect window is replaced by the TurnManager barrier. This is combat mode.
  - `CINEMATIC` — narrator is driving; player input is queued or rejected; no narrator cycle is triggered by player actions until the narrator signals exit. This covers cutscenes, transitions, and scripted reveals.
- **Mode enum:** Use a `str` enum so values serialize cleanly to JSON for wire protocol and state patches:
  ```python
  class TurnMode(str, enum.Enum):
      FREE_PLAY = "free_play"
      STRUCTURED = "structured"
      CINEMATIC = "cinematic"
  ```
- **State machine class:** `TurnModeStateMachine` manages current mode, transition validation, and listener callbacks. It should not hold game logic — it is purely the mode tracker and transition controller.
  ```python
  class TurnModeStateMachine:
      current: TurnMode
      def transition(self, new_mode: TurnMode, reason: str) -> None: ...
      def on_transition(self, callback: Callable[[TurnMode, TurnMode, str], None]) -> None: ...
  ```
- **Transition sources — two paths:**
  1. **Narrator-driven:** The narrator output is scanned for explicit mode markers (e.g., `[TURN_MODE: structured]`, `[TURN_MODE: free_play]`) or structured state patches. The server's `_handle_action` scans narration text post-response before delivering to clients.
  2. **Intent router-driven:** `IntentRouter` already classifies player input. If it detects `IntentRoute.COMBAT`, `TurnModeStateMachine.transition(STRUCTURED, "combat_detected")` is called before the narrator cycle fires. When the narration resolves the combat, the narrator signal flips back to `FREE_PLAY`.
- **Integration point in `sidequest/server/app.py`:** `GameServer` holds a `TurnModeStateMachine` instance. Before `_handle_action` dispatches to the orchestrator, it checks current mode:
  - `CINEMATIC`: queue or reject the action, respond with a `TURN_STATUS` message explaining input is paused.
  - `STRUCTURED`: defer to `MultiplayerSession.submit_action()` (Story 52-6).
  - `FREE_PLAY`: submit to the collect window (Story 52-2) or directly to the orchestrator for now.
- **State patch format for narrator signals:** The narrator can embed a JSON patch in its output using the existing `[STATE_PATCH]...[/STATE_PATCH]` pattern (already parsed by the orchestrator). Add a new patch key `"turn_mode"` that `GameServer` reads after the narration cycle and applies to `TurnModeStateMachine`.
- **TURN_STATUS broadcast:** When the mode changes, broadcast `MessageType.TURN_STATUS` with `{"mode": new_mode.value, "reason": reason}` to all connected clients, so the client can update UI (e.g., disable input during CINEMATIC, show "Waiting for other players..." during STRUCTURED).
- **Do not modify:** `TurnManager`, `MultiplayerSession`, `MessageComposer`, `IntentRouter`. This story only reads from `IntentRouter` and creates `TurnModeStateMachine`. Story 52-6 wires `MultiplayerSession` into the action handler.
- **Pattern:** Follow the existing enum + dataclass patterns in `sidequest/game/turn_manager.py`. Use Pydantic `BaseModel` only if the state machine needs serialization; otherwise a plain class with a `str` enum is sufficient.

## Scope Boundaries

**In scope:**
- `sidequest/server/turn_mode.py` with `TurnMode` enum and `TurnModeStateMachine` class
- Transition validation (e.g., can't transition CINEMATIC → STRUCTURED directly without going through FREE_PLAY, if that's the design decision — document the valid transitions)
- `on_transition` callback mechanism for `GameServer` to react to mode changes
- Narrator marker scanning for `[TURN_MODE: ...]` in narration output
- Intent router integration: combat detection triggers STRUCTURED
- `TURN_STATUS` broadcast to clients on every transition
- `GameServer` holding and consulting `TurnModeStateMachine` in `_handle_action`
- Unit tests for all state transitions and both transition sources (narrator and intent router)

**Out of scope:**
- The collect window timer itself (Story 52-2)
- MultiplayerSession wiring (Story 52-6)
- Client-side UI changes for mode display (client epic)
- Narrator instruction about how to signal mode transitions (that is a genre pack / system prompt concern, not this story)
- CINEMATIC input queue (for now, reject with TURN_STATUS message — queueing is a future enhancement)

## AC Context

1. **TurnMode enum serializes cleanly:** `TurnMode.STRUCTURED.value == "structured"`. Enum values must be lowercase strings suitable for JSON transport and state patches.

2. **Default mode is FREE_PLAY:** A freshly constructed `TurnModeStateMachine()` has `current == TurnMode.FREE_PLAY`.

3. **Transition fires callback:** When `state_machine.transition(TurnMode.STRUCTURED, "combat_detected")` is called, all registered `on_transition` callbacks are invoked with `(TurnMode.FREE_PLAY, TurnMode.STRUCTURED, "combat_detected")` — i.e., `(old_mode, new_mode, reason)`.

4. **TURN_STATUS broadcast on transition:** After any mode transition, all connected WebSocket clients receive `GameMessage(type=TURN_STATUS, payload={"mode": "structured", "reason": "combat_detected"})`. Verify with a test that mocks `GameServer.broadcast`.

5. **Narrator marker triggers transition:** When narration output contains `[TURN_MODE: cinematic]`, the server calls `state_machine.transition(TurnMode.CINEMATIC, "narrator")` before the next player action is accepted. The marker is stripped from the narration text delivered to clients (clients should not see raw markers).

6. **Intent router triggers STRUCTURED:** When `IntentRouter` returns `IntentRoute.COMBAT` for a player's action, and the current mode is `FREE_PLAY`, `GameServer` calls `state_machine.transition(TurnMode.STRUCTURED, "combat_detected")` before dispatching to the orchestrator.

7. **CINEMATIC rejects input:** When `current == TurnMode.CINEMATIC` and a `PLAYER_ACTION` arrives, the server responds with `GameMessage(type=TURN_STATUS, payload={"mode": "cinematic", "message": "The narrator is speaking. Your action will be heard when the scene ends."})`. The orchestrator is NOT called. No crash or exception.

8. **Transition to same mode is a no-op:** Calling `state_machine.transition(TurnMode.FREE_PLAY, "reason")` when already in `FREE_PLAY` does not fire callbacks and does not broadcast `TURN_STATUS`. This prevents redundant broadcasts when the narrator repeatedly describes non-combat scenes.

9. **State machine tests pass without a running server:** `TurnModeStateMachine` has no async dependencies and can be tested synchronously. All state transition tests run in the standard pytest suite without aiohttp or network.

## Assumptions

- The existing narrator output pipeline already extracts `[STATE_PATCH]` blocks; adding `[TURN_MODE: ...]` as a sibling marker pattern (or as a key inside `STATE_PATCH`) is the path of least resistance. Confirm the marker format before implementation and document the decision in a comment.
- `IntentRouter` is already importable from `sidequest/agents/intent_router.py` and returns `IntentRoute.COMBAT` reliably for combat inputs; if the classifier is unreliable, the intent-router transition is best-effort (combat is confirmed via narrator, not intent router alone).
- Story 52-6 (MultiplayerSession wiring) may be in-flight in parallel; the `TurnModeStateMachine` integration in `GameServer._handle_action` should stub the STRUCTURED path with a `TODO: route through MultiplayerSession (52-6)` comment if 52-6 is not yet merged.
- `MessageType.TURN_STATUS` already exists in `sidequest/server/protocol.py` — verify before adding.

## Interaction Patterns

Mode transitions visible to the player:

- `FREE_PLAY → STRUCTURED`: Client receives `TURN_STATUS {mode: "structured"}`. Input bar shows "Waiting for all players to submit." Input is still enabled (player can still type their action), but the submit button changes to "Submit Turn."
- `STRUCTURED → FREE_PLAY`: Client receives `TURN_STATUS {mode: "free_play"}`. Input bar returns to normal "What do you do?" state.
- `FREE_PLAY → CINEMATIC`: Client receives `TURN_STATUS {mode: "cinematic"}`. Input bar is visually dimmed, placeholder says "The narrator is speaking...". Input is disabled.
- `CINEMATIC → FREE_PLAY`: Client receives `TURN_STATUS {mode: "free_play"}`. Input re-enables.
