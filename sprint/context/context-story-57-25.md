---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-25: WIRING: Server dispatch routes VOICE_TEXT through TTS service, streams VOICE_AUDIO to client

## Business Context

Story 57-5 built the TTSService and binary frame infrastructure. Story 57-7 built the client-side VOICE_AUDIO decoder and Web Audio voice channel playback. This wiring story connects them: when `dispatch_voice_segments()` sends VOICE_TEXT, it also synthesizes audio via TTSService and streams VOICE_AUDIO binary frames to the target client(s).

After this story, narration is heard aloud. The narrator speaks.

## Technical Guardrails

### Producer: `GameServer.dispatch_voice_segments()` in `sidequest/server/app.py`

Currently sends VOICE_TEXT JSON messages only. This story adds TTS synthesis and VOICE_AUDIO binary frame sending alongside the existing VOICE_TEXT flow.

### Consumer: `useAudio` hook → `AudioEngine.playVoice()` in `client/src/hooks/useAudio.ts` / `client/src/audio/AudioEngine.ts`

The `useWebSocket` hook's `onBinaryMessage` callback receives binary frames, unpacks the JSON header + audio data, and passes audio bytes to `AudioEngine.playVoice()` which decodes and plays via the Web Audio voice channel.

### Message Type: `VOICE_AUDIO` (binary frame)

```
Frame format:
  [4 bytes: header length (uint32 big-endian)]
  [N bytes: JSON header {"type": "VOICE_AUDIO", "segment_id": "..."}]
  [remaining bytes: PCM float32 audio data at 24kHz mono]
```

### Wiring Code — Server Side

```python
# In GameServer.dispatch_voice_segments()
async def dispatch_voice_segments(self, segments: list[NarrationSegment]) -> None:
    for segment in segments:
        # Existing: send VOICE_TEXT
        if segment.audience == Audience.ALL:
            await self.broadcast_voice_text(segments=[segment])
        elif segment.audience == Audience.SPECIFIC_PLAYER and segment.target_player:
            await self.send_voice_text_to_player(segment.target_player, segment)

        # NEW: synthesize and send VOICE_AUDIO
        if self.tts_service:
            audio_bytes = await self.tts_service.synthesize(
                segment.text, voice_preset=segment.voice_preset or ""
            )
            if audio_bytes:
                if segment.audience == Audience.ALL:
                    await self.broadcast_binary(
                        MessageType.VOICE_AUDIO, audio_bytes,
                        metadata={"segment_id": segment.id}
                    )
                elif segment.target_player:
                    await self.send_binary(
                        segment.target_player, MessageType.VOICE_AUDIO, audio_bytes,
                        metadata={"segment_id": segment.id}
                    )
```

### Wiring Code — Client Side

```typescript
// In useWebSocket onBinaryMessage handler
const handleBinaryMessage = (data: ArrayBuffer) => {
  const { header, audioData } = unpackBinaryFrame(data);
  if (header.type === 'VOICE_AUDIO') {
    audioEngine.playVoice(audioData);
  }
};
```

### What NOT to Touch

- TTSService internals (57-5) — just call `synthesize()`
- AudioEngine voice playback internals (57-7) — just call `playVoice()`
- Binary frame packing/unpacking (57-5) — just use the existing methods
- Narrator or Orchestrator — unchanged

## Scope Boundaries

**In scope:**
- Modify `dispatch_voice_segments()` to call TTSService and send binary frames
- Wire `useWebSocket.onBinaryMessage` to `AudioEngine.playVoice()`
- Binary frame unpacking in client
- Integration test: narration produces audible TTS

**Out of scope:**
- TTSService implementation (57-5)
- AudioEngine implementation (57-6, 57-7)
- Binary frame format changes
- Streaming partial synthesis (future optimization)

## Dependencies

- **57-5** (Server TTS) — provides TTSService
- **57-6** (Web Audio engine) — provides AudioEngine
- **57-7** (TTS voice playback) — provides playVoice()

## Integration Point

**Where does this get called?** `dispatch_voice_segments()` is called in `GameServer._handle_action()` at line ~353 of `sidequest/server/app.py` after narration streaming completes. The binary frame is received by `useWebSocket`'s binary message handler in `client/src/hooks/useWebSocket.ts`, which calls `AudioEngine.playVoice()` from `client/src/audio/AudioEngine.ts`.

**Both ends:**
- **Server produces:** `GameServer.dispatch_voice_segments()` → `TTSService.synthesize()` → `send_binary()` in `sidequest/server/app.py`
- **Client consumes:** `useWebSocket.onBinaryMessage` → `unpackBinaryFrame()` → `AudioEngine.playVoice()` in `client/src/audio/AudioEngine.ts`

## AC Context

### AC-1: Narration produces VOICE_AUDIO frames

**What:** When a player action results in narration, VOICE_AUDIO binary frames are sent alongside VOICE_TEXT.

**Verify:** Submit a player action. Assert the WebSocket receives both VOICE_TEXT JSON and VOICE_AUDIO binary frames.

### AC-2: Client plays received audio

**What:** The client decodes VOICE_AUDIO binary frames and plays them through the Web Audio voice channel.

**Verify:** Trigger narration. Assert `AudioEngine.playVoice()` is called with decoded audio data. Assert audio context has an active source node on the voice channel.

### AC-3: Music ducks during voice playback

**What:** When VOICE_AUDIO plays, the music channel volume is ducked.

**Verify:** Start music playback. Trigger narration with TTS. Assert music channel gain is reduced during voice playback and restored after.

### AC-4: Silent asymmetry preserved for targeted TTS

**What:** Whisper segments (targeted to a specific player) only send VOICE_AUDIO to that player.

**Verify:** Dispatch a whisper segment targeting player 1. Assert player 1 received VOICE_AUDIO. Assert player 2 did not.
