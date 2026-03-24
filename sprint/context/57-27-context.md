# Story 57-27: WIRING: NarrativeView handles all server message types

## Acceptance Criteria

1. NarrativeView renders NARRATION_CHUNK, NARRATION_END, IMAGE (already done in 57-2)
2. NarrativeView renders NARRATION (full non-streamed messages)
3. NarrativeView renders SESSION_EVENT as system messages (join/leave/genre change)
4. NarrativeView renders TURN_STATUS as turn indicator
5. NarrativeView renders ERROR messages as error alerts
6. Unknown message types ignored gracefully
7. Tests verify all message type rendering

## Technical Approach

### Wiring
- Extend NarrativeView's message handling to cover all MessageType variants
- System messages (SESSION_EVENT, TURN_STATUS) styled differently from narrative
- ERROR messages get alert styling

### Key Files
- `client/src/screens/NarrativeView.tsx` — extend existing component
- `client/src/screens/__tests__/NarrativeView.test.tsx` — add tests for new types

### Constraints
- 3 points — extending existing component with new message type handlers
- Must not break existing NarrativeView tests (10 tests from 57-2)
