---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-6: Web Audio engine — 3-channel mixer, crossfade, ducking

## Business Context

The PySide6 client used pygame-ce for audio mixing. The React web client uses the Web Audio API — a browser-native audio graph with precise timing, gain control, and buffer management. This story builds the `AudioEngine` class: a 3-channel mixer (music, SFX, voice) with crossfade between music tracks and automatic ducking of music when TTS voice plays.

This is the audio foundation. TTS playback (57-7) and music/SFX playback (57-8) depend on this engine. It handles no protocol messages itself — it provides the API that those stories wire to WebSocket events.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/audio/AudioEngine.ts` | Web Audio API wrapper, 3-channel mixer, AudioContext lifecycle |
| `client/src/audio/Crossfader.ts` | Music track crossfade via GainNode ramps |
| `client/src/audio/Ducker.ts` | TTS-triggers-music-duck policy |
| `client/src/hooks/useAudio.ts` | React hook wrapping AudioEngine for component lifecycle |

### AudioEngine Class

```typescript
class AudioEngine {
  private ctx: AudioContext;
  private channels: {
    music: GainNode;
    sfx: GainNode;
    voice: GainNode;
  };
  private masterGain: GainNode;
  private crossfader: Crossfader;
  private ducker: Ducker;

  constructor() {
    // AudioContext created but suspended — resumed on user gesture
  }

  async resume(): Promise<void> {
    // Called after user gesture (ConnectScreen "Click to enter" button)
    await this.ctx.resume();
  }

  async playMusic(url: string, fadeMs?: number): Promise<void>;
  stopMusic(fadeMs?: number): void;
  async playSfx(url: string): Promise<void>;
  async playVoice(audioData: ArrayBuffer): Promise<void>;

  setVolume(channel: 'music' | 'sfx' | 'voice' | 'master', value: number): void;
  getVolume(channel: 'music' | 'sfx' | 'voice' | 'master'): number;
  mute(channel: 'music' | 'sfx' | 'voice'): void;
  unmute(channel: 'music' | 'sfx' | 'voice'): void;

  dispose(): void;
}
```

### Audio Graph Topology

```
[BufferSource (music)] → [Crossfader GainNodes] → [music GainNode] → [masterGain] → [destination]
[BufferSource (sfx)]   →                          [sfx GainNode]   → [masterGain]
[BufferSource (voice)] →                          [voice GainNode] → [masterGain]
                                                       ↓
                                                  [Ducker] monitors voice,
                                                  ducks music GainNode
```

### Crossfader

```typescript
class Crossfader {
  private currentSource: AudioBufferSourceNode | null;
  private currentGain: GainNode;
  private nextGain: GainNode;

  async crossfade(
    ctx: AudioContext,
    newBuffer: AudioBuffer,
    targetGain: GainNode,
    fadeMs: number = 3000
  ): Promise<void> {
    // 1. Create new source + gain
    // 2. Ramp old gain to 0 over fadeMs
    // 3. Ramp new gain from 0 to 1 over fadeMs
    // 4. After fade, disconnect and clean up old source
    // Uses linearRampToValueAtTime for smooth transitions
  }
}
```

### Ducker

```typescript
class Ducker {
  private musicGain: GainNode;
  private duckLevel: number = 0.3;   // music volume during voice
  private duckRampMs: number = 200;  // ramp down time
  private unduckRampMs: number = 500; // ramp up time

  duck(): void {
    // Ramp music gain to duckLevel over duckRampMs
    this.musicGain.gain.linearRampToValueAtTime(
      this.duckLevel,
      this.musicGain.context.currentTime + this.duckRampMs / 1000
    );
  }

  unduck(): void {
    // Ramp music gain back to 1.0 over unduckRampMs
    this.musicGain.gain.linearRampToValueAtTime(
      1.0,
      this.musicGain.context.currentTime + this.unduckRampMs / 1000
    );
  }
}
```

### useAudio Hook

```typescript
function useAudio(): {
  engine: AudioEngine | null;
  resume: () => Promise<void>;  // call on user gesture
  playMusic: (url: string, fadeMs?: number) => Promise<void>;
  playSfx: (url: string) => Promise<void>;
  playVoice: (audioData: ArrayBuffer) => Promise<void>;
  setVolume: (channel: string, value: number) => void;
} {
  // Creates AudioEngine on mount
  // Disposes on unmount
  // Exposes engine methods as stable callbacks
}
```

### AudioContext Lifecycle

Browsers require a user gesture before creating/resuming an AudioContext. The `AudioEngine` creates a suspended context on construction. `resume()` is called when the player clicks "Click to enter the game" on the ConnectScreen (57-1). This is wired in `App.tsx`.

### Volume Persistence

Volume levels are saved to `localStorage` and restored on page load:

```typescript
const STORAGE_KEY = 'sidequest_audio_volumes';
// { music: 0.8, sfx: 1.0, voice: 1.0, master: 1.0 }
```

### What NOT to Touch

- `sidequest/server/app.py` — no server changes
- Protocol messages — the engine does not handle messages directly
- Actual audio file fetching — that is 57-8
- TTS binary frame decoding — that is 57-7
- Any game logic

## Scope Boundaries

**In scope:**
- `AudioEngine` class with 3-channel mixer and master gain
- `Crossfader` for smooth music track transitions
- `Ducker` for automatic music ducking during voice playback
- `useAudio` React hook
- AudioContext lifecycle (create suspended, resume on gesture)
- Per-channel volume control (set, get, mute, unmute)
- Volume persistence in localStorage
- `dispose()` cleanup

**Out of scope:**
- WebSocket message handling (57-7, 57-8 wire messages to engine)
- Audio file fetching from server (57-8)
- TTS binary frame decoding (57-7)
- AudioStatus UI component (P2)
- WebRTC voice (P2)

## Integration Point

**Where does this get called?** `useAudio` is called by `App.tsx`. The returned `engine` reference is passed down to 57-7 (TTS playback) and 57-8 (music/SFX playback) as they handle WebSocket messages. `resume()` is called when the player clicks the ConnectScreen button, which was built in 57-1.

## AC Context

### AC-1: AudioContext resumes on user gesture

**What:** `AudioEngine.resume()` transitions the AudioContext from "suspended" to "running".

**Verify:** Create AudioEngine. Assert `ctx.state === "suspended"`. Call `resume()`. Assert `ctx.state === "running"`.

### AC-2: Music crossfade transitions smoothly

**What:** `playMusic()` with a new URL crossfades from the current track to the new one over the specified duration.

**Verify:** Play track A. Call `playMusic(trackB, 1000)`. Assert track A's gain ramps to 0 over 1000ms. Assert track B's gain ramps from 0 to 1 over 1000ms. Assert track A's source is disconnected after fade.

### AC-3: Voice playback ducks music automatically

**What:** When `playVoice()` is called, music volume ducks to 0.3 over 200ms. When the voice buffer finishes, music unducks to 1.0 over 500ms.

**Verify:** Play music at volume 1.0. Play a voice buffer. Assert music gain drops to 0.3 within 200ms. When voice ends, assert music gain returns to 1.0 within 500ms.

### AC-4: Per-channel volume control works

**What:** `setVolume('music', 0.5)` sets the music channel gain to 0.5 without affecting other channels.

**Verify:** Set music to 0.5, sfx to 0.8, voice to 1.0. Assert each channel's gain value matches. Assert master gain is unaffected.

### AC-5: Volume persists across page loads

**What:** Volume settings are saved to localStorage and restored when AudioEngine is created.

**Verify:** Set music volume to 0.6. Create a new AudioEngine instance. Assert music gain initializes to 0.6.

### AC-6: dispose() cleans up resources

**What:** `dispose()` closes the AudioContext, disconnects all nodes, and stops all sources.

**Verify:** Create engine, play music, call `dispose()`. Assert AudioContext state is "closed". Assert no audio sources are playing.
