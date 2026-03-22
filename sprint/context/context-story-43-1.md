---
parent: 43-context.md
workflow: tdd
---
# Story 43-1: Character creation flow over WebSocket

## Business Context

A new player who connects to the server needs to create a character before they can play. The `CharacterBuilder` state machine already handles all game logic — this story wires the WebSocket transport so the server can drive character creation and the client can render scenes and collect choices.

The success moment: a new player connects, the Narrator's voice says "Welcome, traveler. Let's find out who you are," genre-appropriate scenes flow through the narrative panel, the player types choices, and in 3-4 minutes they have a character with a generated portrait.

## Technical Guardrails

- **Server-side:** Add character creation handling to `sidequest/server/app.py`. When a player sends `SESSION_CONTROL {"command": "join"}` and has no existing character, start a `CharacterBuilder` for that player and send the first `CHARACTER_CREATION` message.
- **`CHARACTER_CREATION` message payload (server → client):**
  ```json
  {"state": "scene", "scene": {"narration": str, "choices": [str] | null, "scene_type": str}, "builder_state": str}
  ```
  When `choices` is `null`, freeform text is expected (e.g., name entry). When `choices` is a list, numbered selection is expected.
- **`CHARACTER_CREATION` message payload (client → server):**
  ```json
  {"command": "creation_response", "response": str}
  ```
  The `response` is either a number (choice index, 1-based) or freeform text. The server calls `builder.apply_choice()` or `builder.apply_freeform()` accordingly.
- **Client-side:** Add `CHARACTER_CREATION` handler to `GameClient` dispatch in `sidequest/client/connection.py`. Call a `CharacterCreationFlow` handler or directly call `narrative_view.append_narration()` with the scene text + choices formatted as HTML.
- **Choice rendering:** Render choices as a numbered list in the narrative panel:
  ```html
  <div class="creation-scene"><p>{narration}</p><ol class="choices"><li>...</li></ol></div>
  ```
  Player types "1", "2", etc. in the input bar and submits. The input bar's normal submit sends a `SESSION_CONTROL creation_response` during creation mode, not a `PLAYER_ACTION`.
- **Creation mode flag:** Track whether the client is in character creation mode. During creation, input bar submissions route to `creation_response` instead of `PLAYER_ACTION`. Exit creation mode when `CHARACTER_CREATION {"state": "complete"}` is received.
- **Completion message:** Server sends `CHARACTER_CREATION {"state": "complete", "character": {...}}` when `builder.build()` succeeds. Client exits creation mode, enables normal action input.
- **Pattern:** Reference `sidequest/discord/character_create.py` for the analogous Discord implementation.

## Scope Boundaries

**In scope:**
- Server: `CharacterBuilder` instantiation and session tracking per player in creation mode
- Server: translate `creation_response` messages to `builder.apply_choice()` / `apply_freeform()` / `set_name()` calls
- Server: send `CHARACTER_CREATION` messages for each scene
- Server: send `SESSION_EVENT {"event": "character_created", "character": {...}}` to all clients when creation completes
- Client: `CHARACTER_CREATION` handler renders scenes in narrative panel
- Client: creation mode flag routes input to `creation_response`
- Client: exit creation mode on `complete` state

**Out of scope:**
- Portrait generation and delivery (that is an `IMAGE` message; handled in 43-4)
- Character rejection / restart (if time permits: add "reject" response; otherwise accept first completion)
- Simultaneous multiple-player creation (each player has their own `CharacterBuilder` instance)

## AC Context

1. **Creation starts on join with no character:** A player who joins with no existing character receives `CHARACTER_CREATION {"state": "scene", ...}` as their first server message after the join event.

2. **Scene rendered in narrative panel:** The `CHARACTER_CREATION` message causes scene narration text to appear in the narrative panel inside a `.creation-scene` div.

3. **Choices rendered as numbered list:** When `choices` is present, an `<ol>` with the choice strings appears below the narration text.

4. **Choice submission advances creation:** Typing "2" and pressing Enter during creation sends `SESSION_CONTROL {"command": "creation_response", "response": "2"}` and the next scene arrives.

5. **Name entry works:** When `choices` is null (name prompt), freeform text input creates the character name and creation continues.

6. **Completion exits creation mode:** When `CHARACTER_CREATION {"state": "complete"}` arrives, the input bar returns to normal `PLAYER_ACTION` mode and a "character created" notification appears in the narrative panel.

7. **All clients notified:** When character creation completes, all other connected clients receive a `SESSION_EVENT {"event": "character_created", "character_name": ...}` message.

## Assumptions

- `CharacterBuilder` is synchronous; server calls it from async context without executor (it's fast)
- Server maintains a `dict[str, CharacterBuilder]` for players currently in creation mode
- The client tracks creation mode as a boolean flag on the `GameClient` or `SidequestClientApp`
- Freeform response vs. numeric choice is determined by whether the `choices` field was null in the most recent `CHARACTER_CREATION` scene message
