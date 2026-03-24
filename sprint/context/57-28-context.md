# Story 57-28: WIRING: AudioEngine receives AUDIO_CUE from WebSocket hook and plays music/SFX from static URLs

## Acceptance Criteria

1. useAudioCue hook listens for AUDIO_CUE messages from useGameSocket
2. Extracts audio URL and cue type (music/sfx) from payload
3. Plays audio via HTML5 Audio or Web Audio API
4. Handles stop/fade commands
5. Doesn't crash on missing/invalid URLs
6. Tests verify wiring

## Technical Approach

### Wiring
- useAudioCue hook receives messages from useGameSocket
- Filters for AUDIO_CUE message type
- Creates/controls Audio elements for playback
- Static URLs served by 57-11 static asset serving

### Key Files
- `client/src/hooks/useAudioCue.ts` — hook wiring AUDIO_CUE to audio playback
- `client/src/hooks/__tests__/useAudioCue.test.ts` — tests

### Message Format
AUDIO_CUE payload: `{ cue_type: "music"|"sfx", url: string, action: "play"|"stop"|"fade", volume?: number }`

### Constraints
- 2 points — thin wiring, not full Web Audio engine (that's 57-6)
- Use basic HTML5 Audio for now, Web Audio engine comes in 57-6
- Must handle browser autoplay restrictions gracefully
