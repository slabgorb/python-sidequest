# Story 57-23: Client-side slash commands — /inventory, /character, /quests, /map

## Acceptance Criteria

1. InputBar detects slash commands (text starting with /)
2. /inventory — shows character inventory from local state
3. /character — shows character sheet (name, class, race, HP, statuses)
4. /quests — shows quest log from local state
5. /help — shows available commands
6. Commands render in NarrativeView as local system messages (not sent to server)
7. Unknown commands show error message
8. Tests verify command parsing and rendering

## Technical Approach

### Client Side
- useSlashCommands hook intercepts input starting with /
- Reads from useGameState context for data
- Generates local GameMessage entries inserted into message stream
- Does NOT send to server — purely client-side rendering

### Key Files
- `client/src/hooks/useSlashCommands.ts` — command parser and executor
- `client/src/hooks/__tests__/useSlashCommands.test.ts` — tests

### Constraints
- 3 points — command parsing + local state rendering
- Commands must be instant (no server round trip)
- Unknown commands should suggest /help
