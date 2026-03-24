---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-28: WIRING: AudioEngine receives AUDIO_CUE from WebSocket hook and plays music/SFX from static URLs

## Business Context

Story 57-6 built the Web Audio engine with 3-channel mixer and crossfade. Story 57-8 built the music/SFX playback logic that responds to AUDIO_CUE messages. Story 57-11 serves genre pack audio files as static assets. This wiring story connects them: when an AUDIO_CUE message arrives over WebSocket, the client resolves the audio file URL and plays it through the AudioEngine.

After this story, the game world has a soundtrack. Mood changes trigger music crossfades. Combat triggers SFX.

## Technical Guardrails

### Producer: `GameServer._handle_action()` in `sidequest/server/app.py`

The AudioInterpreter detects mood changes and SFX cues from narration. The server sends AUDIO_CUE messages to clients:

```python
# Already exists in server flow after narration
await self._send_ws(ws, MessageType.AUDIO_CUE, {
    "cue_type": "mood",   # or "sfx"
    "mood": "tense",      # for mood changes
    "sfx": "sword_clash", # for SFX triggers
    "genre": "low_fantasy",
})
```

### Consumer: `useAudio` hook in `client/src/hooks/useAudio.ts`

The hook receives AUDIO_CUE messages from `useWebSocket` and routes them to the AudioEngine:

```typescript
// In useAudio — message handler
function handleAudioCue(msg: GameMessage) {
  const { cue_type, mood, sfx, genre } = msg.payload;

  if (cue_type === 'mood' && mood) {
    // Resolve music track URL from genre pack static assets
    const trackUrl = `/genre/music/${mood}_01.mp3`;
    audioEngine.playMusic(trackUrl, 3000);  // 3s crossfade
    setNowPlaying({ title: `${mood}`, mood });
  }

  if (cue_type === 'sfx' && sfx) {
    const sfxUrl = `/genre/sfx/${sfx}.mp3`;
    audioEngine.playSFX(sfxUrl);
  }
}
```

### Message Type: `AUDIO_CUE` (existing JSON message)

```typescript
{
  type: "AUDIO_CUE",
  payload: {
    cue_type: "mood" | "sfx",
    mood?: string,       // "tense", "triumphant", "mysterious", "calm"
    sfx?: string,        // "sword_clash", "door_open", "explosion"
    genre?: string,      // genre pack slug for URL resolution
  }
}
```

### Audio File URL Resolution

Genre pack audio files are served at `/genre/music/` and `/genre/sfx/` via the static route from 57-11. The client resolves URLs by convention:

- Music: `/genre/music/{mood}_{variant}.mp3` (e.g., `/genre/music/tense_01.mp3`)
- SFX: `/genre/sfx/{sfx_name}.mp3` (e.g., `/genre/sfx/sword_clash.mp3`)

If the fetch returns 404, the AudioEngine logs a warning and does nothing (silent failure for missing audio).

### What NOT to Touch

- `sidequest/server/app.py` — AUDIO_CUE sending already exists
- AudioInterpreter — mood/SFX detection unchanged
- AudioEngine internals (57-6) — just call its public API
- Music/SFX playback logic (57-8) — just wire the message to the call

## Scope Boundaries

**In scope:**
- Wire `useAudio` to handle AUDIO_CUE messages from WebSocket
- Resolve audio file URLs from genre pack convention
- Call `AudioEngine.playMusic()` for mood changes with crossfade
- Call `AudioEngine.playSFX()` for sound effects
- Update `nowPlaying` state for AudioStatus bar (57-16)
- Handle 404 gracefully (missing audio files)
- Tests: AUDIO_CUE triggers playMusic/playSFX calls with correct URLs

**Out of scope:**
- AudioEngine implementation (57-6)
- Music/SFX playback details (57-8)
- Audio file generation or management
- Volume control UI (57-16)

## Dependencies

- **57-6** (Web Audio engine) — provides AudioEngine
- **57-8** (Music/SFX playback) — playMusic/playSFX methods
- **57-11** (Static serving) — serves audio files at /genre/

## Integration Point

**Where does this get called?** `useAudio` hook in `client/src/hooks/useAudio.ts` subscribes to messages from `useWebSocket` in `App.tsx`. When an AUDIO_CUE message arrives, it calls `AudioEngine.playMusic()` or `AudioEngine.playSFX()`. The server sends AUDIO_CUE from `GameServer._handle_action()` in `sidequest/server/app.py` after AudioInterpreter detects cues in the narration response.

**Both ends:**
- **Server produces:** AudioInterpreter cue detection → `_send_ws(ws, MessageType.AUDIO_CUE, ...)` in `sidequest/server/app.py`
- **Client consumes:** `useAudio.handleAudioCue()` → `AudioEngine.playMusic()` / `AudioEngine.playSFX()` in `client/src/hooks/useAudio.ts`

## AC Context

### AC-1: Mood change triggers music crossfade

**What:** An AUDIO_CUE with `cue_type: "mood"` triggers `playMusic()` with the resolved track URL and a crossfade.

**Verify:** Send AUDIO_CUE `{ cue_type: "mood", mood: "tense" }`. Assert `AudioEngine.playMusic("/genre/music/tense_01.mp3", 3000)` was called.

### AC-2: SFX trigger plays sound effect

**What:** An AUDIO_CUE with `cue_type: "sfx"` triggers `playSFX()` with the resolved SFX URL.

**Verify:** Send AUDIO_CUE `{ cue_type: "sfx", sfx: "sword_clash" }`. Assert `AudioEngine.playSFX("/genre/sfx/sword_clash.mp3")` was called.

### AC-3: Now-playing state updates

**What:** After a mood change, the `nowPlaying` state reflects the current mood for the AudioStatus bar.

**Verify:** Send a mood AUDIO_CUE. Assert `nowPlaying` state contains the mood name.

### AC-4: Missing audio file handled gracefully

**What:** If the audio file URL returns 404, no error is thrown and no audio plays.

**Verify:** Send AUDIO_CUE for a mood with no corresponding file. Assert no unhandled exception. Assert AudioEngine logged a warning.
