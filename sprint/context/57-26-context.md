# Story 57-26: WIRING: Server attaches state_delta to NARRATION and TURN_STATUS messages

## Acceptance Criteria

1. Server includes `state_delta` in NARRATION message payloads after processing player action
2. Server includes `state_delta` in TURN_STATUS message payloads
3. state_delta contains: updated characters (HP, conditions), location changes, quest log updates, inventory changes
4. state_delta is a JSON diff — only changed fields, not full state
5. No state_delta when state hasn't changed
6. Tests verify delta attachment

## Technical Approach

### Server Side
- After orchestrator processes player action and updates GameState, compute delta
- Attach delta to outgoing NARRATION/TURN_STATUS messages
- Delta format: `{ characters: [...], location: "...", quests: {...}, inventory: [...] }`

### Key Files
- `sidequest/server/app.py` or `sidequest/server/session_handler.py` — attach delta to messages
- `sidequest/game/state.py` — GameState.diff() or snapshot/compare method
- `tests/test_state_delta.py` — tests

### Constraints
- 3 points — server-side wiring
- Delta must be lightweight — no full state dumps
- Must not break existing message flow
