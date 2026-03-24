---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-14: Character creation flow — multi-step builder over WebSocket with genre-themed UI

## Business Context

Character creation is the player's first impression of a genre. The server drives creation through the `CharacterBuilder` state machine — genre-defined scenes with choices, freeform inputs, and name entry. The PySide6 client rendered these scenes. This story builds the React equivalent: a multi-step character creation UI that receives `CHARACTER_CREATION` messages from the server and renders genre-themed creation scenes.

The server-side `CharacterBuilder` is unchanged. The React client replaces the PySide6 rendering surface. Genre-appropriate styling comes from the already-loaded genre CSS (57-4).

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/components/CharacterCreation/CharacterCreation.tsx` | Container component managing creation flow state |
| `client/src/components/CharacterCreation/SceneView.tsx` | Individual scene rendering — narration, choices, freeform input |
| `client/src/components/CharacterCreation/ChoiceList.tsx` | Clickable choice cards for menu-driven scenes |
| `client/src/components/CharacterCreation/NameEntry.tsx` | Name input with validation for the final scene |

### CHARACTER_CREATION Message Flow

The server sends `CHARACTER_CREATION` messages with scene data:

```typescript
// Server → Client: scene presentation
{
  type: "CHARACTER_CREATION",
  payload: {
    event: "scene",
    scene_index: 0,
    total_scenes: 5,
    narration: "The campfire crackles as the elder asks...",
    choices: ["The warrior's path", "The scholar's road", "Something else entirely"],
    input_type: "choice" | "freeform" | "name",
    character_preview: { /* partial character data */ }
  }
}

// Client → Server: player response
{
  type: "CHARACTER_CREATION",
  payload: {
    event: "response",
    scene_index: 0,
    value: "The warrior's path"  // or freeform text, or character name
  },
  player_id: "..."
}

// Server → Client: creation complete
{
  type: "CHARACTER_CREATION",
  payload: {
    event: "complete",
    character: { /* full character data */ }
  }
}
```

### CharacterCreation Component

```typescript
interface CharacterCreationProps {
  messages: GameMessage[];  // CHARACTER_CREATION messages
  onRespond: (value: string) => void;  // send response via WebSocket
}

function CharacterCreation({ messages, onRespond }: CharacterCreationProps) {
  // Tracks current scene from latest CHARACTER_CREATION message
  // Renders narration text with genre styling
  // Renders input based on input_type: ChoiceList, freeform textarea, or NameEntry
  // Shows progress indicator (scene X of Y)
  // On "complete" event, transitions to game view
}
```

### Scene Types

| input_type | UI | Behavior |
|---|---|---|
| `choice` | Clickable choice cards | Click selects, sends response |
| `freeform` | Textarea with submit | Enter sends text |
| `name` | Name input with validation | Enter sends name, validation for non-empty |

### Genre Theming

Character creation scenes use the same CSS classes as NarrativeView — the genre theme CSS (57-4) styles the narration text, choice cards use `--accent` and `--surface` variables, the progress bar uses `--primary`. No creation-specific CSS beyond layout.

### What NOT to Touch

- `sidequest/game/character_builder.py` — server-side builder is unchanged
- `sidequest/server/app.py` `_handle_character_event()` — server routing is unchanged
- Genre pack `character_creation` YAML — data format is unchanged
- InputBar or NarrativeView — character creation replaces them temporarily

## Scope Boundaries

**In scope:**
- `CharacterCreation` container component with scene state tracking
- `SceneView` rendering narration text with genre styling
- `ChoiceList` for menu-driven scene choices
- `NameEntry` with validation for character name input
- Freeform text input for open-ended scenes
- Progress indicator (scene X of Y)
- Character preview panel showing partial character data
- Transition to game view on "complete" event
- Genre CSS integration (uses existing CSS classes)

**Out of scope:**
- Server-side CharacterBuilder changes
- Three-mode character creation (menu/guided/freeform) — future enhancement
- Character portrait generation during creation
- Wiring CHARACTER_CREATION messages end-to-end (57-31)

## Dependencies

- **57-1** (React shell + WebSocket) — required for message transport
- **57-2** (NarrativeView) — scene narration reuses narrative rendering patterns
- **57-4** (Genre CSS) — creation UI uses genre theme variables

## Integration Point

**Where does this get called?** `CharacterCreation` is rendered by `App.tsx` when the session state indicates the player is in character creation mode. The server signals this via `SESSION_EVENT` with `event: "character_creation_start"`. CHARACTER_CREATION messages arrive via `useWebSocket` and are passed to the component. Responses are sent back via `useWebSocket.send()`. The server receives them in `GameServer._dispatch()` → `_handle_character_event()` in `sidequest/server/app.py`, which routes to the player's `CharacterBuilder` instance. The end-to-end wiring is story 57-31.

## AC Context

### AC-1: Scene renders with narration and choices

**What:** When a CHARACTER_CREATION "scene" message arrives with `input_type: "choice"`, the narration text and choice cards render.

**Verify:** Send a CHARACTER_CREATION scene message with 3 choices. Assert narration text appears. Assert 3 choice cards are rendered with correct text.

### AC-2: Choice selection sends response

**What:** Clicking a choice card sends a CHARACTER_CREATION response message with the selected value.

**Verify:** Render a scene with choices. Click the second choice. Assert a CHARACTER_CREATION message was sent with `event: "response"` and `value` matching the clicked choice.

### AC-3: Freeform input accepts text

**What:** When `input_type: "freeform"`, a textarea is rendered. Enter submits the text.

**Verify:** Render a freeform scene. Type "A wandering bard". Press Enter. Assert response sent with value "A wandering bard".

### AC-4: Progress indicator shows scene position

**What:** The progress indicator shows "Scene X of Y" based on scene_index and total_scenes.

**Verify:** Send scene with `scene_index: 2, total_scenes: 5`. Assert progress indicator shows "3 of 5" (1-indexed display).

### AC-5: Complete event transitions to game view

**What:** When a CHARACTER_CREATION "complete" message arrives, the character creation UI unmounts and the game view renders.

**Verify:** Send a "complete" event. Assert CharacterCreation component unmounts. Assert NarrativeView/InputBar are rendered.
