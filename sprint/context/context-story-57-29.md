---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-29: WIRING: PTT flow end-to-end — key press, mic mute, record, local Whisper, preview, confirm, PLAYER_ACTION

## Business Context

Stories 57-9 (local Whisper STT), 57-10 (PTT + transcript preview), 57-12 (WebRTC voice), and 57-13 (PTT mic muting) each built a piece of the voice input pipeline. This wiring story connects them into the full end-to-end flow: Space key press mutes WebRTC, starts recording, release transcribes locally, shows preview, confirm sends PLAYER_ACTION.

After this story, a player can hold Space, say "I search the room", release, see their transcript, confirm with Enter, and the Narrator responds — indistinguishable from typing.

## Technical Guardrails

### Component Chain

```
1. Space keydown → usePushToTalk
2. usePushToTalk → useVoiceChat.muteOutgoing() (57-13)
3. usePushToTalk → MediaRecorder.start() (57-10)
4. Space keyup → usePushToTalk
5. usePushToTalk → MediaRecorder.stop() (57-10)
6. usePushToTalk → useVoiceChat.unmuteOutgoing() (57-13)
7. usePushToTalk → useWhisper.transcribe(audioBuffer) (57-9)
8. usePushToTalk → TranscriptPreview.show(transcript) (57-10)
9. User presses Enter → TranscriptPreview
10. TranscriptPreview → useWebSocket.send(PLAYER_ACTION) (57-1)
```

### Wiring in App.tsx

```typescript
// In App.tsx — composing all PTT hooks
const { send } = useWebSocket(wsOptions);
const whisper = useWhisper();
const voiceChat = useVoiceChat({ localStream, peers, onSignal: ... });
const { transcript, recording, showPreview } = usePushToTalk({
  whisper,
  voiceChat,
  onConfirm: (text: string) => {
    send({
      type: MessageType.PLAYER_ACTION,
      payload: { action: text },
      player_id,
    });
  },
});
```

### InputBar PTT Indicator

The InputBar shows a visual indicator when PTT is active (recording). The `recording` boolean from `usePushToTalk` drives a glow effect on the PTT placeholder div in InputBar (57-3).

```typescript
// In InputBar
<div className={`ptt-indicator ${recording ? 'recording' : ''}`} />
```

### TranscriptPreview Wiring

```typescript
// TranscriptPreview receives transcript text and callbacks
<TranscriptPreview
  visible={showPreview}
  text={transcript}
  onConfirm={(editedText) => onConfirm(editedText)}
  onDiscard={() => hidePreview()}
/>
```

### What NOT to Touch

- `useWhisper` internals (57-9) — just call `transcribe()`
- `usePushToTalk` recording logic (57-10) — just wire external dependencies
- `useVoiceChat` mute logic (57-13) — just call `muteOutgoing()`/`unmuteOutgoing()`
- Server-side PLAYER_ACTION handling — voice input is indistinguishable from typing

## Scope Boundaries

**In scope:**
- Compose usePushToTalk, useWhisper, useVoiceChat in App.tsx
- Wire TranscriptPreview confirm to PLAYER_ACTION send
- Wire InputBar PTT indicator to recording state
- End-to-end integration test: keydown → record → keyup → transcribe → preview → confirm → PLAYER_ACTION sent
- Handle edge cases: PTT while Whisper is still loading, rapid press/release

**Out of scope:**
- Individual component implementations (57-9, 57-10, 57-12, 57-13)
- Server-side changes
- Custom PTT key binding (Space only for now)
- Voice input history/undo

## Dependencies

- **57-9** (Local Whisper STT) — provides transcriber
- **57-10** (PTT + transcript preview) — provides recording and preview flow
- **57-12** (WebRTC voice) — provides voice chat for muting
- **57-13** (PTT mic muting) — provides mute/unmute methods
- **57-1** (React shell) — provides WebSocket send
- **57-3** (InputBar) — provides PTT indicator placeholder

## Integration Point

**Where does this get called?** `App.tsx` composes all the PTT hooks and passes them as props/context to child components. The `usePushToTalk` hook registers the Space key listener on `document`. When the player confirms a transcript, `TranscriptPreview` calls `onConfirm` which calls `useWebSocket.send()` with a PLAYER_ACTION message. The server receives it in `GameServer._dispatch()` → `_handle_action()` in `sidequest/server/app.py` — identical to typed input.

**Both ends:**
- **Client produces:** `TranscriptPreview.onConfirm()` → `useWebSocket.send(PLAYER_ACTION)` in `client/src/hooks/useWebSocket.ts`
- **Server consumes:** `GameServer._dispatch()` → `_handle_action()` in `sidequest/server/app.py`

## AC Context

### AC-1: Space key triggers recording with WebRTC mute

**What:** Holding Space mutes WebRTC outgoing audio and starts the MediaRecorder.

**Verify:** Press Space. Assert `voiceChat.muteOutgoing()` was called. Assert MediaRecorder state is "recording".

### AC-2: Release triggers transcription and preview

**What:** Releasing Space stops recording, unmutes WebRTC, transcribes audio, and shows the TranscriptPreview.

**Verify:** Press and release Space (with test audio). Assert `voiceChat.unmuteOutgoing()` was called. Assert `whisper.transcribe()` was called. Assert TranscriptPreview becomes visible with transcript text.

### AC-3: Confirm sends PLAYER_ACTION

**What:** Pressing Enter in TranscriptPreview sends the transcript as a PLAYER_ACTION via WebSocket.

**Verify:** Show TranscriptPreview with "I search the room". Press Enter. Assert PLAYER_ACTION sent with `payload.action === "I search the room"`.

### AC-4: Discard cancels without sending

**What:** Pressing Escape in TranscriptPreview hides it without sending any message.

**Verify:** Show TranscriptPreview. Press Escape. Assert preview hides. Assert no WebSocket message was sent.

### AC-5: InputBar shows recording indicator

**What:** While Space is held, the InputBar's PTT indicator glows/animates.

**Verify:** Press Space. Assert `.ptt-indicator` element has the `recording` CSS class. Release Space. Assert the class is removed.
