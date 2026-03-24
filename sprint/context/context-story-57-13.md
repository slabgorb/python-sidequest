---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-13: PTT mic muting — hold key cuts WebRTC track, routes to local STT, release unmutes

## Business Context

When a player holds the PTT key to give a game command, their voice should not leak into the group voice channel. This story bridges two systems: the WebRTC group voice (57-12) and the push-to-talk flow (57-10). Holding PTT mutes the outgoing WebRTC audio track and routes mic audio to the local Whisper STT recorder instead. Releasing PTT unmutes the WebRTC track, restoring group voice.

This creates a clean separation: group voice is always-on casual conversation, PTT is directed game input. The two never overlap — you are either talking to friends or talking to the Narrator, never both simultaneously.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|---------|
| `client/src/hooks/usePushToTalk.ts` | Add WebRTC track muting on PTT press/release |
| `client/src/hooks/useVoiceChat.ts` | Expose `muteOutgoing()` / `unmuteOutgoing()` methods |

### PTT + WebRTC Integration

```typescript
// In usePushToTalk — augmented with WebRTC muting
const onKeyDown = (e: KeyboardEvent) => {
  if (e.code !== 'Space' || e.repeat) return;
  // 1. Mute outgoing WebRTC track
  voiceChat.muteOutgoing();
  // 2. Start recording for local STT (existing 57-10 logic)
  startRecording();
};

const onKeyUp = async (e: KeyboardEvent) => {
  if (e.code !== 'Space') return;
  // 1. Stop recording
  const audioBlob = stopRecording();
  // 2. Unmute outgoing WebRTC track
  voiceChat.unmuteOutgoing();
  // 3. Transcribe locally (existing 57-10 logic)
  const transcript = await transcriber.transcribe(audioBlob);
  onTranscript(transcript);
};
```

### WebRTC Track Muting

```typescript
// In useVoiceChat / PeerMesh
muteOutgoing(): void {
  // Disable the local audio track on all peer connections
  for (const sender of this.getSenders()) {
    if (sender.track?.kind === 'audio') {
      sender.track.enabled = false;
    }
  }
}

unmuteOutgoing(): void {
  for (const sender of this.getSenders()) {
    if (sender.track?.kind === 'audio') {
      sender.track.enabled = true;
    }
  }
}
```

Setting `track.enabled = false` silences the track without renegotiation — other peers receive silence frames, not a disconnection. This is the correct approach for momentary muting.

### What NOT to Touch

- `sidequest/server/app.py` — no server changes
- `useWhisper.ts` — STT transcription logic is unchanged
- `TranscriptPreview.tsx` — preview UI is unchanged
- NarrativeView, InputBar — unrelated

## Scope Boundaries

**In scope:**
- `muteOutgoing()` / `unmuteOutgoing()` on useVoiceChat
- PTT key press mutes WebRTC before starting recording
- PTT key release unmutes WebRTC after stopping recording
- Order guarantee: mute happens before record start, unmute happens after record stop
- Tests: assert track.enabled toggled correctly during PTT lifecycle

**Out of scope:**
- WebRTC peer mesh setup (57-12)
- Local Whisper STT (57-9)
- PTT recording and transcript preview (57-10)
- End-to-end PTT wiring (57-29)
- Visual indicator for muted state (exists in InputBar from 57-3 placeholder)

## Dependencies

- **57-10** (PTT + transcript) — the PTT flow this story augments
- **57-12** (WebRTC group voice) — the voice chat this story mutes during PTT

## Integration Point

**Where does this get called?** `usePushToTalk` in `client/src/hooks/usePushToTalk.ts` calls `voiceChat.muteOutgoing()` on key down and `voiceChat.unmuteOutgoing()` on key up. The `voiceChat` object comes from `useVoiceChat` in `client/src/hooks/useVoiceChat.ts`. Both hooks are composed in `App.tsx`.

## AC Context

### AC-1: PTT press mutes WebRTC track

**What:** When the PTT key is pressed, the local audio track on all RTCPeerConnection senders is set to `enabled = false`.

**Verify:** Initialize with an active WebRTC connection. Press PTT key. Assert all sender tracks have `enabled === false`.

### AC-2: PTT release unmutes WebRTC track

**What:** When the PTT key is released, the local audio track on all senders is set to `enabled = true`.

**Verify:** Press PTT, then release. Assert all sender tracks have `enabled === true` after release.

### AC-3: Mute happens before recording starts

**What:** The WebRTC track is muted before the MediaRecorder begins capturing, preventing any game-command audio from leaking into group voice.

**Verify:** Instrument mute and recording calls with timestamps. Assert mute timestamp precedes recording start timestamp.

### AC-4: Unmute happens after recording stops

**What:** The WebRTC track is unmuted after the MediaRecorder stops, preventing any trailing audio from being lost from group voice.

**Verify:** Instrument unmute and recording stop calls. Assert recording stop timestamp precedes unmute timestamp.
