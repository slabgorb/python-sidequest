---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-31: WIRING: Character creation over WebSocket — CHARACTER_CREATION messages drive React builder flow

## Business Context

Story 57-14 built the React CharacterCreation component. The server's CharacterBuilder state machine (in `sidequest/game/character_builder.py`) already drives creation through scenes. The server handler `_handle_character_event()` already processes creation responses. This wiring story connects them end-to-end: player connects, server starts CharacterBuilder, CHARACTER_CREATION messages flow bidirectionally, React renders each scene, player responses advance the builder.

After this story, new players create their character through the genre-themed creation flow — the first thing they experience in the game.

## Technical Guardrails

### Producer (scenes): `GameServer._send_builder_scene()` in `sidequest/server/app.py`

The server sends CHARACTER_CREATION messages for each builder scene:

```python
async def _send_builder_scene(self, player_id, builder, ws):
    scene = builder.current_scene()
    await self._send_ws(ws, MessageType.CHARACTER_CREATION, {
        "phase": "scene",
        "scene_index": builder.current_scene_index,
        "total_scenes": len(builder.scenes),
        "narration": scene.narration,
        "choices": scene.choices if scene.input_type == "choice" else [],
        "input_type": scene.input_type,  # "choice", "freeform", "name"
        "character_preview": builder.preview_dict(),
    })
```

### Consumer (scenes): `CharacterCreation` in `client/src/components/CharacterCreation/CharacterCreation.tsx`

Receives CHARACTER_CREATION messages and renders the appropriate scene UI.

### Producer (responses): `CharacterCreation` → `useWebSocket.send()`

Player responses are sent back as CHARACTER_CREATION messages:

```typescript
// Choice response
send({
  type: MessageType.CHARACTER_CREATION,
  payload: { action: "choice", index: selectedIndex },
  player_id,
});

// Freeform response
send({
  type: MessageType.CHARACTER_CREATION,
  payload: { action: "freeform", text: inputText },
  player_id,
});

// Name response
send({
  type: MessageType.CHARACTER_CREATION,
  payload: { action: "name", name: characterName },
  player_id,
});

// Confirm final character
send({
  type: MessageType.CHARACTER_CREATION,
  payload: { action: "confirm" },
  player_id,
});
```

### Consumer (responses): `GameServer._handle_character_event()` in `sidequest/server/app.py`

Already handles choice, freeform, name, and confirm actions. Routes to `CharacterBuilder.apply_choice()`, `apply_freeform()`, `set_name()`, and `build()`.

### App.tsx Session State Routing

```typescript
// In App.tsx
const [sessionPhase, setSessionPhase] = useState<'connect' | 'creation' | 'game'>('connect');

// On SESSION_EVENT "connected" with new player → setSessionPhase('creation')
// On CHARACTER_CREATION "complete" → setSessionPhase('game')
// On SESSION_EVENT "ready" (returning player) → setSessionPhase('game')

{sessionPhase === 'creation' && <CharacterCreation messages={creationMessages} onRespond={handleCreationResponse} />}
{sessionPhase === 'game' && <GameView />}
```

### What NOT to Touch

- `sidequest/game/character_builder.py` — CharacterBuilder state machine unchanged
- `GameServer._handle_character_event()` — already handles all response types
- `GameServer._send_builder_scene()` — already sends scene data
- Genre pack character_creation YAML — data format unchanged

## Scope Boundaries

**In scope:**
- App.tsx routing between connect → creation → game phases
- Wire CharacterCreation component to receive CHARACTER_CREATION messages
- Wire response submission (choice, freeform, name, confirm) to WebSocket send
- Handle "complete" phase transition to game view
- Resume in-progress creation on reconnect
- Tests: full creation flow — connect → scene → choice → next scene → confirm → game view

**Out of scope:**
- CharacterCreation component UI (57-14)
- CharacterBuilder server logic
- Genre-specific creation content
- Three-mode character creation (future)

## Dependencies

- **57-14** (Character creation flow) — provides the React component
- **57-1** (React shell) — provides WebSocket and session routing
- **57-4** (Genre CSS) — creation UI uses genre theme

## Integration Point

**Where does this get called?** `App.tsx` detects new-player connect (no existing character for this player_name) and renders `CharacterCreation`. The server starts the CharacterBuilder in `_handle_session_event()` at ~line 542 of `sidequest/server/app.py` and sends the first scene via `_send_builder_scene()`. The React component renders the scene and sends responses. The server processes responses in `_handle_character_event()` at ~line 684 and advances the builder. On `builder.build()`, a CHARACTER_CREATION "complete" message is sent, and App.tsx transitions to the game view.

**Both ends:**
- **Server produces:** `GameServer._send_builder_scene()` → CHARACTER_CREATION "scene" messages in `sidequest/server/app.py`
- **Client produces:** `CharacterCreation.onRespond()` → CHARACTER_CREATION response messages via `useWebSocket.send()`
- **Server consumes:** `GameServer._handle_character_event()` → `CharacterBuilder.apply_choice()` etc. in `sidequest/server/app.py`
- **Client consumes:** `CharacterCreation` component renders scenes from CHARACTER_CREATION messages in `client/src/components/CharacterCreation/CharacterCreation.tsx`

## AC Context

### AC-1: New player enters character creation

**What:** A new player (no existing character) connecting to the game enters character creation mode.

**Verify:** Connect with a new player name. Assert App.tsx renders CharacterCreation, not GameView. Assert first CHARACTER_CREATION scene message is received.

### AC-2: Choice response advances builder

**What:** Selecting a choice sends a response and the server sends the next scene.

**Verify:** Receive a choice scene. Click a choice. Assert CHARACTER_CREATION response sent. Assert next scene arrives from server.

### AC-3: Freeform and name input work

**What:** Freeform text and name entry scenes send the correct response types.

**Verify:** On a freeform scene, type text and submit. Assert `action: "freeform"` response sent. On a name scene, enter a name. Assert `action: "name"` response sent.

### AC-4: Complete transitions to game view

**What:** After the final scene and confirm, the game view renders.

**Verify:** Complete all scenes. Send confirm. Assert CHARACTER_CREATION "complete" received. Assert App.tsx renders GameView.

### AC-5: Returning player skips creation

**What:** A player with an existing character goes straight to the game view.

**Verify:** Connect with a player name that has an existing character. Assert no CHARACTER_CREATION messages received. Assert GameView renders immediately.
