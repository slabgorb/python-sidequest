# Story 57-22: Client state mirror — server piggybacks state_delta, client applies to local state

## Acceptance Criteria

1. useGameState hook maintains local mirror of game state
2. Reads state_delta from NARRATION and TURN_STATUS message payloads
3. Applies deltas to update local state (characters, location, quests, inventory)
4. Provides current state to consuming components via context
5. Handles initial full state from SESSION_EVENT join
6. Tests verify delta application and state updates

## Technical Approach

### Client Side
- GameStateProvider context holds local state mirror
- useGameState hook reads messages, extracts state_delta, applies to state
- Components read state via useGameState() for slash commands, UI panels

### Key Files
- `client/src/providers/GameStateProvider.tsx` — context + state management
- `client/src/hooks/useStateMirror.ts` — extracts and applies deltas from messages
- `client/src/providers/__tests__/GameStateProvider.test.tsx` — tests

### State Shape (mirrors server GameState)
```ts
interface ClientGameState {
  characters: CharacterState[];
  location: string;
  quests: Record<string, string>;
  inventory: InventoryItem[];
}
```

### Constraints
- 5 points — significant client-side state management
- Must handle out-of-order or missing deltas gracefully
- Initial state from SESSION_EVENT, incremental updates from deltas
