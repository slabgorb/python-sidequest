---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-3: InputBar — action input, aside toggle, keyboard submit

## Business Context

The InputBar is how the player speaks to the game. A text input for game actions ("I search the room", "attack the goblin") with an optional aside field for Narrator notes ("I want to intimidate him, not fight"). After this story, a player can type actions and send them to the Orchestrator, and can privately annotate their intent for the Narrator via the aside field.

The aside field is a key differentiator — it lets the player communicate intention to the Narrator without it appearing in the game world. The PySide6 client supported this. The React client must too.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/components/InputBar.tsx` | Action input, aside toggle, submit handling |

### InputBar Component

```typescript
interface InputBarProps {
  onSubmit: (action: string, aside?: string) => void;
  disabled?: boolean;  // true while waiting for narration response
}

function InputBar({ onSubmit, disabled }: InputBarProps) {
  // Primary input: action text
  // Secondary input: aside text (hidden by default)
  // Shift+Enter toggles aside visibility
  // Enter submits (when aside is hidden)
  // Enter in aside field also submits
  // Sends PLAYER_ACTION with { action, aside? } payload
}
```

### Keyboard Behavior

| Key | Context | Action |
|-----|---------|--------|
| Enter | Action input, aside hidden | Submit action |
| Enter | Action input, aside visible | Move focus to aside |
| Enter | Aside input | Submit action + aside |
| Shift+Enter | Action input | Toggle aside field visibility |
| Escape | Aside input | Hide aside, return focus to action |

### PLAYER_ACTION Payload

```typescript
// What gets sent over WebSocket:
{
  type: "PLAYER_ACTION",
  payload: {
    action: "I search the captain's quarters",
    aside: "Looking for the murder weapon specifically"  // optional
  },
  player_id: "..."
}
```

The server already handles the `aside` field in `PLAYER_ACTION` payloads — the Orchestrator passes it to the narrator as private context.

### Disable During Response

While the server is streaming a response (between first `NARRATION_CHUNK` and `NARRATION_END`), the input should be visually disabled to prevent submitting during narration. The player can still type (preparing their next action) but Enter does not submit until narration completes.

### PTT Indicator

The InputBar reserves space for a PTT status indicator (a glow or icon) that will be wired in 57-10. For now, just a placeholder `<div>` with a CSS class.

### What NOT to Touch

- `sidequest/server/app.py` — PLAYER_ACTION handling is unchanged
- NarrativeView (57-2) — separate component
- PTT logic (57-10) — InputBar just provides the visual hook
- Character creation input routing — the server's `_route_action_to_builder()` handles this transparently

## Scope Boundaries

**In scope:**
- `InputBar` component with action text input
- Aside field with Shift+Enter toggle
- Enter/Escape keyboard handling
- `PLAYER_ACTION` message construction with action and optional aside
- Disabled state during server response streaming
- PTT indicator placeholder
- Focus management between action and aside inputs

**Out of scope:**
- PTT logic and voice input (57-10)
- Character creation choice selection UI (P2)
- Any audio/voice functionality
- Server-side changes

## Integration Point

**Where does this get called?** `InputBar` is rendered by `App.tsx` below the `NarrativeView`. Its `onSubmit` callback sends a `PLAYER_ACTION` message via the `useWebSocket` hook's `send()` function. The server receives it in `GameServer._dispatch()` → `_handle_action()` in `sidequest/server/app.py`, which routes it to the Orchestrator or CharacterBuilder.

## AC Context

### AC-1: Action text submits on Enter

**What:** Typing text and pressing Enter sends a `PLAYER_ACTION` message with the action text.

**Verify:** Type "I search the room" and press Enter. Assert a `PLAYER_ACTION` message is sent via WebSocket with `payload.action === "I search the room"`. Assert input clears after submit.

### AC-2: Aside field toggles on Shift+Enter

**What:** Pressing Shift+Enter in the action input reveals the aside field below it. Pressing Escape in the aside field hides it.

**Verify:** Focus action input. Press Shift+Enter. Assert aside field is visible. Press Escape in aside. Assert aside field is hidden.

### AC-3: Action + aside submits together

**What:** When aside is visible, Enter in the aside field submits both action and aside text in a single `PLAYER_ACTION` message.

**Verify:** Type action "attack the goblin". Toggle aside. Type aside "I want to intimidate, not kill". Press Enter. Assert PLAYER_ACTION sent with both `action` and `aside` fields. Assert both inputs clear.

### AC-4: Input disabled during narration streaming

**What:** While narration chunks are streaming (between first NARRATION_CHUNK and NARRATION_END), the submit action is blocked. The player can type but not send.

**Verify:** Start a streaming narration. Assert Enter keypress does not send a message. Assert the input shows a visual disabled indicator. After NARRATION_END, assert Enter submits normally.

### AC-5: Empty action does not submit

**What:** Pressing Enter with an empty action input does nothing. No message is sent.

**Verify:** Focus action input with no text. Press Enter. Assert no WebSocket message is sent.
