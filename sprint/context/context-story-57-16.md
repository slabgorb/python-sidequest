---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-16: AudioStatus bar — now-playing track, volume sliders for music/SFX/voice

## Business Context

Players need control over the audio experience — what music is playing, how loud each channel is, and mute toggles. The AudioStatus bar docks at the bottom of the screen showing the current track name, per-channel volume sliders (music, SFX, voice), and mute buttons. Volume preferences persist in localStorage so they survive page reloads.

This is a UI component only. It reads state from and sends commands to the AudioEngine (57-6). It does not handle audio playback itself.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/components/AudioStatus.tsx` | Bottom dock bar with track info and volume controls |

### AudioStatus Component

```typescript
interface AudioStatusProps {
  nowPlaying: { title: string; mood: string } | null;
  volumes: { music: number; sfx: number; voice: number };  // 0-1
  muted: { music: boolean; sfx: boolean; voice: boolean };
  onVolumeChange: (channel: string, value: number) => void;
  onMuteToggle: (channel: string) => void;
}

function AudioStatus(props: AudioStatusProps) {
  // Now-playing: track title and mood badge (e.g. "tense", "triumphant")
  // Three volume sliders with channel labels
  // Mute toggle per channel (speaker icon → muted icon)
  // Compact layout: single row at bottom of viewport
}
```

### Volume Persistence

```typescript
// On mount: read from localStorage
const saved = localStorage.getItem('sq-audio-volumes');
const volumes = saved ? JSON.parse(saved) : { music: 0.7, sfx: 0.8, voice: 1.0 };

// On change: write to localStorage
localStorage.setItem('sq-audio-volumes', JSON.stringify(volumes));
```

### Layout

The AudioStatus bar is a fixed-position element at the bottom of the viewport. It should be unobtrusive — collapsed to a thin strip by default, expanding on hover or click to show full controls. This preserves the Primer metaphor: audio controls are utility, not narrative.

### Genre CSS Integration

The bar uses `--surface` for background, `--text-muted` for labels, `--accent` for the active volume slider fill. Minimal visual footprint.

### What NOT to Touch

- `client/src/audio/AudioEngine.ts` — the AudioStatus bar sends commands, doesn't implement audio
- `sidequest/server/app.py` — no server changes
- NarrativeView, InputBar — unrelated

## Scope Boundaries

**In scope:**
- `AudioStatus` component with now-playing track display
- Three volume sliders (music, SFX, voice) with 0-100% range
- Mute toggle per channel
- Volume persistence in localStorage
- Compact bottom-dock layout with expand on interaction
- Genre CSS variable integration

**Out of scope:**
- Audio playback logic (57-6, 57-7, 57-8)
- Audio cue handling (57-28)
- Crossfade or ducking controls
- Equalizer or advanced audio settings

## Dependencies

- **57-1** (React shell) — required for component rendering
- **57-6** (Web Audio engine) — provides the volume/mute API the status bar calls

## Integration Point

**Where does this get called?** `AudioStatus` is rendered by `App.tsx` at the bottom of the viewport. Its `onVolumeChange` and `onMuteToggle` callbacks call methods on the `AudioEngine` instance exposed by the `useAudio` hook (57-6). The `nowPlaying` state comes from the `useAudio` hook tracking the current AUDIO_CUE mood.

## AC Context

### AC-1: Now-playing track displayed

**What:** When audio is playing, the AudioStatus bar shows the track title and mood.

**Verify:** Set nowPlaying to `{ title: "Tense Battle", mood: "tense" }`. Assert track title and mood badge are visible in the DOM.

### AC-2: Volume sliders control channel levels

**What:** Dragging a volume slider calls `onVolumeChange` with the channel name and new value.

**Verify:** Render the component. Change the music slider to 50%. Assert `onVolumeChange` called with `("music", 0.5)`.

### AC-3: Mute toggles silence channels

**What:** Clicking a mute button calls `onMuteToggle` and visually toggles the icon.

**Verify:** Click the SFX mute button. Assert `onMuteToggle` called with `"sfx"`. Assert muted icon is displayed.

### AC-4: Volumes persist across reloads

**What:** Volume settings are saved to localStorage and restored on mount.

**Verify:** Set music volume to 0.3. Unmount and remount the component. Assert music slider initializes to 0.3.

### AC-5: Compact layout does not obscure narrative

**What:** The AudioStatus bar occupies minimal vertical space in its default state.

**Verify:** Render the component in default state. Assert its height is 40px or less. Assert it uses `position: fixed` at the bottom.
