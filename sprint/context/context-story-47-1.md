---
parent: 47-context.md
workflow: tdd
---
# Story 47-1: Aside parameter on TurnManager.submit() and MessageComposer PRIVATE NOTES section

## Business Context

Players need a private channel to the Narrator that other players cannot see. A rogue pockets the ruby while "helping search the room." A player secretly resists a charm. The game engine needs to carry that secret intent from action submission through to the composed Narrator prompt — without ever exposing it to other players or other agents.

This story is the backend foundation for Secret Notes: extending the turn submission and prompt composition layers to carry and format the aside. No client UI yet — that's 47-2.

## Technical Guardrails

- **Modify:** `sidequest/game/turn_manager.py`
  - Add `asides: dict[str, str] = {}` field alongside `actions`.
  - Extend `submit(player_id, action, aside: str | None = None)` — if aside is provided and non-empty, store it in `self.asides[player_id]`.
  - Extend `reset()` to call `self.asides.clear()`.
  - Do NOT change the return type or behavior of `submit()` for callers that don't pass aside.

- **Modify:** `sidequest/game/message_composer.py`
  - Extend `compose(actions: dict[str, str], asides: dict[str, str] | None = None) -> str`.
  - When `asides` is non-empty, append a `\n\n[PRIVATE NOTES]` section listing each player's aside.
  - When `asides` is None or empty, the section is omitted entirely — no trailing whitespace, no empty header.
  - Asides are sanitized via `sanitize_player_text()` same as actions.

- **Pattern:** Follow the existing Pydantic `BaseModel` pattern in `TurnManager`. The `asides` field should mirror the `actions` field structure.

- **Do NOT modify:** `Orchestrator`, any agent, `MultiplayerSession`, or the WebSocket protocol (Epic 41's concern). This story is isolated to `turn_manager.py` and `message_composer.py`.

## Scope Boundaries

**In scope:**
- `aside: str | None = None` parameter on `TurnManager.submit()`
- `asides: dict[str, str]` storage in `TurnManager`
- `asides` cleared on `reset()`
- `compose(actions, asides=None)` in `MessageComposer`
- `[PRIVATE NOTES]` section formatting
- Full unit test coverage for both files

**Out of scope:**
- WebSocket protocol changes (Epic 41)
- `MultiplayerSession` plumbing (call site passes aside through)
- Client UI (Story 47-2)
- Narrator prompt engineering / system prompt changes

## AC Context

1. **TurnManager stores aside:** `turn_manager.submit("kael", "I help search", aside="I'm palming the ruby")` stores the aside in `turn_manager.asides["kael"]`. Verify by asserting `turn_manager.asides == {"kael": "I'm palming the ruby"}`.

2. **Aside is optional:** `turn_manager.submit("lyra", "I keep watch")` (no aside argument) succeeds without error and does not create an entry in `asides`.

3. **Asides cleared on reset:** After barrier is reached and `reset()` is called, both `actions` and `asides` are empty.

4. **Composer omits section when no asides:** `MessageComposer().compose({"Kael": "I search"})` returns a string that does NOT contain `[PRIVATE NOTES]`. No trailing newlines or empty section.

5. **Composer includes section with asides:** `MessageComposer().compose({"Kael": "I search"}, {"Kael": "I palm the ruby"})` returns a string containing `[PRIVATE NOTES]` followed by `Kael: I palm the ruby`.

6. **Multi-player asides:** When two players submit asides, both appear in `[PRIVATE NOTES]`, one per line, in the same order as they appear in the actions dict.

7. **Aside sanitization:** Aside text passes through `sanitize_player_text()`. An aside containing embedded newlines has them replaced with spaces (same behavior as actions).

## Assumptions

- `sanitize_player_text()` in `sidequest/comms/sanitize.py` is already available and handles newline stripping — no changes needed there.
- The `asides` parameter to `compose()` is optional and defaults to `None` — all existing callers of `compose(actions)` continue to work without changes.
- Turn barrier logic (when all-submitted) is unaffected by whether or not an aside was provided.
