# Story 57-3: InputBar — action text input with aside toggle and keyboard submit

## Acceptance Criteria

1. `InputBar` component renders text input for player actions
2. Submit on Enter key sends PLAYER_ACTION message via WebSocket
3. Aside toggle — switch between action (public) and aside (private/whisper) mode
4. Input clears after submit
5. Disabled state when not connected
6. Character count or visual feedback on input
7. All components have vitest + testing-library tests

## Technical Approach

### Stack
- React component using shadcn/ui (Input, Button, Toggle)
- Sends messages via useGameSocket hook (from story 57-1)
- vitest + @testing-library/react

### Key Files
- `client/src/components/InputBar.tsx` — action input component
- `client/src/components/__tests__/InputBar.test.tsx` — tests

### Message Types
- `PLAYER_ACTION` — `{ text: string, aside?: boolean, player_id: string }` payload

### Constraints
- Enter submits, Shift+Enter for newline (optional)
- Aside toggle visually distinct (different border/bg color)
- Must work with keyboard only (accessible)
- 2 points — keep it simple
