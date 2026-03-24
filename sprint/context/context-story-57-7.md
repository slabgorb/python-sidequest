---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-7: TTS voice playback — VOICE_AUDIO decoding and Web Audio playback

## Business Context

The server synthesizes TTS audio (57-5) and streams it as binary WebSocket frames. This story decodes those frames and plays them through the Web Audio engine's voice channel (57-6). After this story, the Narrator speaks — players hear narration read aloud with genre-appropriate voice presets, and music automatically ducks during voice playback.

This completes the narrator voice pipeline: server synthesis (57-5) → binary WebSocket → client decode → Web Audio playback (this story).

## Technical Guardrails

### Key Files to Create/Modify

| File | Purpose |
|------|---------|
| `client/src/hooks/useVoicePlayback.ts` | Hook that listens for VOICE_AUDIO binary frames and plays them via AudioEngine |

### Binary Frame Decoding

`VOICE_AUDIO` arrives as a binary WebSocket message with this format (defined in 57-5):

```
[4 bytes: header length (uint32 big-endian)]
[N bytes: JSON header {"type": "VOICE_AUDIO", "segment_id": "...", "format": "pcm_f32le", "sample_rate": 24000}]
[remaining bytes: audio data]
```

The decoder:

```typescript
interface VoiceAudioHeader {
  type: string;
  segment_id: string;
  format: string;       // "pcm_f32le"
  sample_rate: number;  // 24000
}

function decodeVoiceFrame(data: ArrayBuffer): {
  header: VoiceAudioHeader;
  audioData: ArrayBuffer;
} {
  const view = new DataView(data);
  const headerLen = view.getUint32(0, false);  // big-endian
  const headerBytes = new Uint8Array(data, 4, headerLen);
  const header = JSON.parse(new TextDecoder().decode(headerBytes));
  const audioData = data.slice(4 + headerLen);
  return { header, audioData };
}
```

### PCM to AudioBuffer Conversion

The audio data is raw PCM float32 mono at 24kHz. Convert to a Web Audio `AudioBuffer`:

```typescript
function pcmToAudioBuffer(
  ctx: AudioContext,
  pcmData: ArrayBuffer,
  sampleRate: number
): AudioBuffer {
  const float32 = new Float32Array(pcmData);
  const buffer = ctx.createBuffer(1, float32.length, sampleRate);
  buffer.copyToChannel(float32, 0);
  return buffer;
}
```

### useVoicePlayback Hook

```typescript
function useVoicePlayback(
  audioEngine: AudioEngine | null,
  onBinaryMessage: (handler: (data: ArrayBuffer) => void) => void
) {
  useEffect(() => {
    if (!audioEngine) return;

    const handler = (data: ArrayBuffer) => {
      const { header, audioData } = decodeVoiceFrame(data);
      if (header.type !== 'VOICE_AUDIO') return;
      audioEngine.playVoice(audioData);
      // playVoice handles ducking automatically (57-6)
    };

    onBinaryMessage(handler);
  }, [audioEngine]);
}
```

### Segment Queueing

Multiple voice segments may arrive in quick succession (e.g., narrator speaks multiple paragraphs). The segments must play sequentially, not overlapping. The AudioEngine's `playVoice()` method should queue segments:

```typescript
// Inside AudioEngine:
private voiceQueue: ArrayBuffer[] = [];
private voicePlaying: boolean = false;

async playVoice(audioData: ArrayBuffer): Promise<void> {
  this.voiceQueue.push(audioData);
  if (!this.voicePlaying) {
    await this._drainVoiceQueue();
  }
}

private async _drainVoiceQueue(): Promise<void> {
  this.voicePlaying = true;
  this.ducker.duck();  // duck music for entire voice sequence

  while (this.voiceQueue.length > 0) {
    const data = this.voiceQueue.shift()!;
    const buffer = pcmToAudioBuffer(this.ctx, data, 24000);
    await this._playBufferAndWait(buffer);
  }

  this.ducker.unduck();
  this.voicePlaying = false;
}
```

### What NOT to Touch

- `sidequest/server/app.py` — server TTS is 57-5
- `AudioEngine` core structure — use the API from 57-6, add voice queue if needed
- Music/SFX playback (57-8)
- VOICE_TEXT JSON messages — they continue to flow for accessibility/logging

## Scope Boundaries

**In scope:**
- Binary frame decoder for VOICE_AUDIO messages
- PCM float32 to AudioBuffer conversion
- `useVoicePlayback` hook wiring binary messages to AudioEngine
- Voice segment queueing for sequential playback
- Integration with AudioEngine's voice channel and ducking
- Tests: binary frame decode, PCM conversion, queue drains sequentially

**Out of scope:**
- Server-side TTS synthesis (57-5, prerequisite)
- AudioEngine construction (57-6, prerequisite)
- Music/SFX playback (57-8)
- Opus decoding (future optimization — PCM first)
- VOICE_TEXT display/subtitle UI (future polish)

## Integration Point

**Where does this get called?** `useVoicePlayback` is called by `App.tsx` with the `AudioEngine` from `useAudio` (57-6) and the binary message handler from `useWebSocket` (57-1). The binary frames originate from `GameServer.dispatch_voice_segments()` → `broadcast_binary()` in `sidequest/server/app.py` (57-5).

## AC Context

### AC-1: Binary VOICE_AUDIO frame decodes correctly

**What:** A binary WebSocket frame with the VOICE_AUDIO format is decoded into a JSON header and audio data.

**Verify:** Construct a test binary frame with known header and audio data. Decode it. Assert header fields match. Assert audio data length matches.

### AC-2: PCM audio plays through voice channel

**What:** Decoded PCM float32 audio plays through the AudioEngine's voice channel.

**Verify:** Send a VOICE_AUDIO frame with a short PCM sine wave. Assert AudioEngine's voice channel gain is non-zero during playback. Assert the AudioBufferSource is created and started.

### AC-3: Music ducks during voice playback

**What:** When voice audio plays, music volume automatically ducks and restores after voice ends.

**Verify:** Play music. Trigger voice playback. Assert music gain drops to duck level. After voice finishes, assert music gain restores.

### AC-4: Multiple segments queue and play sequentially

**What:** Three voice segments arriving in quick succession play one after another, not overlapping.

**Verify:** Send 3 VOICE_AUDIO frames within 100ms. Assert they play sequentially (segment 2 starts after segment 1 ends). Assert music stays ducked for the entire sequence, not duck-unduck-duck between segments.

### AC-5: Non-VOICE_AUDIO binary frames are ignored

**What:** Binary frames with a different type in the header are not played.

**Verify:** Send a binary frame with `type: "OTHER"`. Assert no audio playback occurs. Assert no errors logged.
