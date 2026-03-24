# Story 57-30: WIRING: Genre theme loaded on SESSION_EVENT join — server sends theme, client injects

## Acceptance Criteria

1. When client receives SESSION_EVENT with genre info, ThemeProvider updates theme
2. Genre theme data extracted from SESSION_EVENT payload
3. ThemeProvider.setTheme called with genre colors/font from server
4. Fallback to default theme if SESSION_EVENT has no genre theme
5. Tests verify the wiring between useGameSocket messages and ThemeProvider

## Technical Approach

### Wiring
- `useGameSocket` receives SESSION_EVENT with genre theme payload
- App or a hook extracts theme data and calls `setTheme` on ThemeProvider
- New hook `useGenreTheme` or inline in App.tsx

### Key Files
- `client/src/hooks/useGenreTheme.ts` — hook that listens for SESSION_EVENT and updates theme
- `client/src/hooks/__tests__/useGenreTheme.test.ts` — tests

### Message Format
SESSION_EVENT payload includes: `{ event: "join", genre: { name: "low_fantasy", theme: { colors: {...}, fontFamily: "..." } } }`

### Constraints
- 2 points — thin wiring layer between existing components
- Must not break existing ThemeProvider or useGameSocket tests
