---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-8: Music and SFX playback — AUDIO_CUE handling, static fetch, crossfade

## Business Context

The game server already sends `AUDIO_CUE` messages with mood changes and SFX triggers. The PySide6 client played these via pygame-ce. This story wires `AUDIO_CUE` messages to the Web Audio engine (57-6): fetch genre pack audio files from the server's static route (57-11), play music with crossfade on mood changes, and trigger SFX for combat and environment sounds.

After this story, the world has a soundtrack. Music shifts with the narrative mood. Sword clashes and door creaks punctuate the action.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/hooks/useMusicPlayer.ts` | Hook that listens for AUDIO_CUE messages and drives music playback |
| `client/src/hooks/useSfxPlayer.ts` | Hook that listens for AUDIO_CUE SFX triggers |

### AUDIO_CUE Payload

The server sends `AUDIO_CUE` messages with this structure (already defined):

```typescript
interface AudioCuePayload {
  mood?: string;             // e.g., "tense", "triumphant", "exploration"
  music_track?: string;      // relative path: "music/tense_01.mp3"
  sfx_triggers?: Array<{
    sound: string;           // relative path: "sfx/sword_clash.mp3"
    delay_ms?: number;       // optional delay before playing
  }>;
}
```

### Music Playback

```typescript
function useMusicPlayer(
  audioEngine: AudioEngine | null,
  genreBaseUrl: string | null,  // e.g., "/genre" from static serving
  onMessage: (type: MessageType, handler: (payload: any) => void) => void
) {
  // Listen for AUDIO_CUE messages
  // When mood changes and music_track is provided:
  //   1. Construct full URL: `${genreBaseUrl}/${music_track}`
  //   2. Call audioEngine.playMusic(url, 3000) — crossfade over 3s
  // Track current mood to avoid re-triggering same track
}
```

Music tracks are served as static files by the game server (57-11 adds the `/genre` static route). The client fetches them via standard HTTP and decodes with `AudioContext.decodeAudioData()`.

### SFX Playback

```typescript
function useSfxPlayer(
  audioEngine: AudioEngine | null,
  genreBaseUrl: string | null,
  onMessage: (type: MessageType, handler: (payload: any) => void) => void
) {
  // Listen for AUDIO_CUE messages with sfx_triggers
  // For each trigger:
  //   1. Construct full URL: `${genreBaseUrl}/${trigger.sound}`
  //   2. Wait trigger.delay_ms if specified
  //   3. Call audioEngine.playSfx(url)
  // SFX play immediately (no crossfade), can overlap
}
```

### Audio File Caching

Fetch audio files once and cache the decoded AudioBuffers:

```typescript
class AudioCache {
  private cache: Map<string, AudioBuffer> = new Map();

  async getBuffer(ctx: AudioContext, url: string): Promise<AudioBuffer> {
    if (this.cache.has(url)) return this.cache.get(url)!;
    const response = await fetch(url);
    const arrayBuffer = await response.arrayBuffer();
    const audioBuffer = await ctx.decodeAudioData(arrayBuffer);
    this.cache.set(url, audioBuffer);
    return audioBuffer;
  }
}
```

This avoids re-fetching tracks that repeat across mood changes (e.g., returning to "exploration" mood after combat).

### Genre Base URL

The genre base URL comes from the server on connect. The `SESSION_EVENT` with `event: "connected"` already includes `pack_dir`. After 57-11, the static route is `/genre/{relative_path}`. The hook maps `music_track` paths to full URLs.

### What NOT to Touch

- `sidequest/server/app.py` — `_broadcast_audio_cue()` is unchanged
- `sidequest/audio/interpreter.py` — AudioInterpreter mood/SFX detection is unchanged
- AudioEngine internals (57-6) — use the public API
- TTS playback (57-7) — separate concern

## Scope Boundaries

**In scope:**
- `useMusicPlayer` hook wiring AUDIO_CUE mood changes to AudioEngine.playMusic()
- `useSfxPlayer` hook wiring AUDIO_CUE sfx_triggers to AudioEngine.playSfx()
- AudioCache for decoded AudioBuffer reuse
- Genre base URL resolution for audio file paths
- Music crossfade on mood change (3s default)
- SFX delay support (delay_ms)
- Current mood tracking to avoid redundant track loads
- Tests: AUDIO_CUE handling, URL construction, cache hit/miss, mood deduplication

**Out of scope:**
- AudioEngine construction (57-6, prerequisite)
- Static file serving (57-11, prerequisite for file fetching)
- TTS playback (57-7)
- AudioStatus UI (volume sliders, now-playing — P2)
- Audio file format conversion
- Ambient/loop tracks (future enhancement)

## Integration Point

**Where does this get called?** `useMusicPlayer` and `useSfxPlayer` are called by `App.tsx` with the `AudioEngine` from `useAudio` (57-6) and the message handler from `useWebSocket` (57-1). AUDIO_CUE messages originate from `GameServer._broadcast_audio_cue()` in `sidequest/server/app.py`, which calls `AudioInterpreter.interpret()` and `build_audio_cue_payload()` to detect mood and SFX cues from narration text. Audio files are served from the `/genre` static route added in 57-11.

## AC Context

### AC-1: Mood change triggers music crossfade

**What:** An AUDIO_CUE with `mood: "tense"` and `music_track: "music/tense_01.mp3"` triggers a crossfade from the current track to the new one.

**Verify:** Play exploration music. Send AUDIO_CUE with mood "tense" and a track URL. Assert AudioEngine.playMusic() is called with the full URL and crossfade duration.

### AC-2: SFX triggers play with optional delay

**What:** An AUDIO_CUE with `sfx_triggers: [{ sound: "sfx/sword.mp3", delay_ms: 500 }]` plays the sound after a 500ms delay.

**Verify:** Send AUDIO_CUE with one SFX trigger with delay_ms 500. Assert AudioEngine.playSfx() is called after ~500ms. Assert the URL is correctly resolved.

### AC-3: Same mood does not re-trigger music

**What:** If the current mood is "tense" and another AUDIO_CUE arrives with `mood: "tense"`, the music is not restarted.

**Verify:** Send AUDIO_CUE with mood "tense". Send another AUDIO_CUE with mood "tense". Assert playMusic() was called exactly once.

### AC-4: Audio cache avoids redundant fetches

**What:** Fetching the same audio file URL twice returns the cached AudioBuffer without a second HTTP request.

**Verify:** Call getBuffer() with the same URL twice. Assert fetch() was called exactly once. Assert both calls return the same AudioBuffer.

### AC-5: Multiple SFX triggers in one cue play correctly

**What:** An AUDIO_CUE with 3 SFX triggers plays all 3, respecting individual delays.

**Verify:** Send AUDIO_CUE with triggers at delay_ms 0, 200, and 500. Assert all 3 play. Assert timing approximately matches the specified delays.
