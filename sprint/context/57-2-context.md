# Story 57-2: NarrativeView — scrolling HTML narrative with inline images and narration chunks

## Acceptance Criteria

1. `NarrativeView` component renders scrolling narrative content
2. Handles NARRATION_CHUNK messages — appends narrative text incrementally
3. Handles NARRATION_END — marks narrative segment complete
4. Handles IMAGE messages — renders inline images within narrative flow
5. Auto-scrolls to bottom on new content
6. Supports HTML formatting in narrative text (bold, italic, line breaks)
7. Responsive layout — fills available space
8. All components have vitest + testing-library tests

## Technical Approach

### Stack
- React component using shadcn/ui primitives (ScrollArea)
- Receives messages via useGameSocket hook (from story 57-1)
- vitest + @testing-library/react

### Key Files
- `client/src/screens/NarrativeView.tsx` — main narrative display component
- `client/src/screens/__tests__/NarrativeView.test.tsx` — tests
- `client/src/types/protocol.ts` — already has NARRATION_CHUNK, NARRATION_END, IMAGE types

### Message Types (from protocol.ts)
- `NARRATION_CHUNK` — `{ text: string }` payload, streamed incrementally
- `NARRATION_END` — signals end of narration segment
- `IMAGE` — `{ url: string, alt?: string, caption?: string }` payload
- `NARRATION` — full narration message (non-streamed fallback)

### Constraints
- Must handle rapid chunk streaming without layout thrash
- Images inline with narrative flow, not in separate panel
- Auto-scroll must not fight user scrolling (detect user scroll-up)
- HTML in narrative text must be sanitized (DOMPurify or similar)
