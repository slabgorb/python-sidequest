---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-2: NarrativeView — scrolling HTML narrative with inline images and streaming chunks

## Business Context

The NarrativeView is the Primer — the illustrated book that dominates the screen. It renders narration blocks as styled HTML with auto-scroll, supports streaming chunks for real-time text delivery, and displays inline images within the narrative flow. After this story, a player can read the narrator's prose as it arrives, see scene illustrations embedded in the story, and scroll back through the session's narrative.

This is the core reading experience. Genre CSS (57-4) will theme it later, but the structural rendering — appending blocks, streaming chunks, inline images, auto-scroll — must work first.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/components/NarrativeView.tsx` | Scrolling narrative panel, message handling, auto-scroll |

### Message Types Handled

| Message Type | Behavior |
|---|---|
| `NARRATION` | Append a complete narration block as a styled `<div>` |
| `NARRATION_CHUNK` | Append text to the current in-progress narration (streaming) |
| `NARRATION_END` | Finalize the current streaming narration block |
| `IMAGE` | Insert an inline `<img>` within the narrative flow |
| `SESSION_EVENT` (event: "ready") | Append the scene greeting as the first narration block |

### NarrativeView Component

```typescript
interface NarrationBlock {
  id: string;
  html: string;
  images: string[];  // URLs of inline images
  streaming: boolean;  // true while chunks are arriving
}

function NarrativeView({ messages }: { messages: GameMessage[] }) {
  // Maintains a list of NarrationBlocks
  // Auto-scrolls to bottom on new content (unless user scrolled up)
  // Handles streaming: NARRATION_CHUNK appends to current block,
  //   NARRATION_END finalizes it
  // IMAGE messages insert <img> after the most recent narration block
}
```

### Streaming Behavior

The server sends narration as streaming chunks:
1. `NARRATION_CHUNK` messages arrive with `{ text, seq }` — append text to the current block
2. `NARRATION_END` signals the block is complete — finalize and prepare for next block
3. If `NARRATION_CHUNK.payload.format === "preformatted"`, render in a `<pre>` block (slash command output)

The component must handle rapid chunk arrival without layout thrashing. Use a ref for the accumulating text and batch DOM updates.

### Auto-Scroll Policy

- Auto-scroll to bottom when new content arrives
- If the user has scrolled up (reading history), pause auto-scroll
- Resume auto-scroll when user scrolls back to bottom (within ~50px threshold)
- A "scroll to bottom" indicator appears when auto-scroll is paused

### Inline Images

`IMAGE` messages contain `{ url, tier, description, render_id }`. The image is inserted after the most recent narration block. If a `SESSION_EVENT` with `event: "render_start"` preceded it, the placeholder can be replaced with the actual image.

Images use the narrative panel's full width with genre-appropriate styling (borders, shadows — deferred to 57-4 CSS).

### HTML Rendering

Narration text from the server may contain basic formatting that should be preserved. The component renders text as HTML with sanitization (strip `<script>`, `<iframe>`, etc. — allow `<p>`, `<em>`, `<strong>`, `<blockquote>`, `<br>`).

### What NOT to Touch

- `sidequest/server/app.py` — no server changes
- InputBar (57-3) — separate component
- Genre CSS theming (57-4) — NarrativeView uses CSS classes that genre themes will override
- Audio of any kind (57-5 through 57-10)

## Scope Boundaries

**In scope:**
- `NarrativeView` component rendering narration blocks as styled HTML
- Streaming chunk handling (NARRATION_CHUNK → NARRATION_END)
- Inline image rendering from IMAGE messages
- Auto-scroll with user-scroll-up pause and resume
- Scene greeting rendering from SESSION_EVENT "ready"
- Preformatted block rendering for slash command output
- HTML sanitization for narration text
- CSS class hooks for genre theming (applied in 57-4)

**Out of scope:**
- Genre CSS styling (57-4)
- PartyPanel, quest log, inventory panels (P2/P3)
- Character creation flow rendering (P2)
- Map overlay (P3)
- Any audio or voice functionality

## Integration Point

**Where does this get called?** `NarrativeView` is rendered by `App.tsx` as the main content area after connection. It receives messages from the `useWebSocket` hook. The message flow is: `GameServer._handle_action()` in `sidequest/server/app.py` sends `NARRATION_CHUNK`, `NARRATION_END`, and `IMAGE` messages → WebSocket → `useWebSocket` hook → `NarrativeView` props.

## AC Context

### AC-1: Narration blocks render as styled HTML

**What:** When a `NARRATION` or completed streaming narration arrives, it is rendered as a styled block in the narrative panel.

**Verify:** Send a NARRATION message with formatted text. Assert the text appears in the DOM as a `<div>` with the narration CSS class. Assert basic HTML formatting (em, strong) is preserved.

### AC-2: Streaming chunks append in real-time

**What:** `NARRATION_CHUNK` messages append text to the current block as they arrive. `NARRATION_END` finalizes the block.

**Verify:** Send 5 NARRATION_CHUNK messages followed by NARRATION_END. Assert text accumulates visibly after each chunk. Assert the block is finalized (no longer streaming) after NARRATION_END.

### AC-3: Auto-scroll follows new content

**What:** The narrative panel auto-scrolls to show new content as it arrives. Scrolling up pauses auto-scroll. Scrolling back to bottom resumes it.

**Verify:** Add enough narration to overflow the panel. Assert panel is scrolled to bottom. Scroll up manually. Add more narration. Assert panel stays at the scrolled-up position. Scroll to bottom. Add more narration. Assert auto-scroll resumes.

### AC-4: Inline images render within narrative flow

**What:** `IMAGE` messages render as `<img>` elements after the most recent narration block, within the narrative scroll.

**Verify:** Send a NARRATION message, then an IMAGE message with a test URL. Assert the image element appears after the narration block. Assert the image src matches the URL.

### AC-5: Preformatted blocks render for slash commands

**What:** `NARRATION_CHUNK` with `format: "preformatted"` renders in a `<pre>` block with monospace styling.

**Verify:** Send NARRATION_CHUNK with format "preformatted". Assert content renders inside a `<pre>` element.
