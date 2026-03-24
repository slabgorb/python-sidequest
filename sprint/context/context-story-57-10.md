---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-10: PTT with transcript preview — key binding, local STT, preview, confirm

## Business Context

Push-to-talk is how players speak to the game by voice. Hold Space to talk, release to transcribe, read the transcript, press Enter to submit — or Escape to discard. The ~1.5 second transcription time is invisible because the player uses it to read and confirm. The confirmed text becomes a `PLAYER_ACTION` — indistinguishable from typed input. The server never sees audio, only text.

This story wires PTT key binding, MediaRecorder capture, local Whisper STT (57-9), TranscriptPreview UI, and the confirm/edit/discard flow.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/hooks/usePushToTalk.ts` | PTT key binding, MediaRecorder, STT invocation |
| `client/src/components/TranscriptPreview.tsx` | Overlay showing transcript with edit/confirm/discard |

### usePushToTalk Hook

```typescript
type PTTState = 'idle' | 'recording' | 'transcribing' | 'preview';

interface UsePushToTalkOptions {
  transcribe: (audio: Float32Array) => Promise<string>;  // from useWhisper
  onConfirm: (text: string) => void;  // sends PLAYER_ACTION
  pttKey?: string;  // default: 'Space'
}

interface UsePushToTalkResult {
  state: PTTState;
  transcript: string | null;
  duration: number;  // recording duration in seconds
  confirm: () => void;
  discard: () => void;
  editTranscript: (text: string) => void;
}

function usePushToTalk(options: UsePushToTalkOptions): UsePushToTalkResult;
```

### PTT State Machine

```
IDLE → (Space down) → RECORDING → (Space up) → TRANSCRIBING → (result) → PREVIEW
                                                                              ↓
                                                      IDLE ← (Escape) ←──────┤
                                                      IDLE ← (Enter)  ←──────┘
                                                             (confirms + sends)
```

### Key Binding

| Key | State | Action |
|-----|-------|--------|
| Space (down) | idle | Start recording, transition to 'recording' |
| Space (up) | recording | Stop recording, transition to 'transcribing', feed audio to Whisper |
| Enter | preview | Confirm transcript, call onConfirm(text), transition to 'idle' |
| Escape | preview | Discard transcript, transition to 'idle' |
| Space (down) | preview | Discard current, start new recording |

**Important:** Space key must be suppressed when the action input is not focused (prevent page scroll). When the InputBar (57-3) has focus, Space types a space character normally — PTT only activates when the input is not focused.

### MediaRecorder Capture

```typescript
// On Space down:
const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
const recorder = new MediaRecorder(stream, { mimeType: 'audio/webm;codecs=opus' });
const chunks: Blob[] = [];
recorder.ondataavailable = (e) => chunks.push(e.data);
recorder.start(250);  // 250ms chunks for progress tracking

// On Space up:
recorder.stop();
const audioBlob = new Blob(chunks, { type: 'audio/webm' });
const float32 = await audioToFloat32(audioBlob);  // from 57-9
const text = await transcribe(float32);  // from useWhisper (57-9)
```

### TranscriptPreview Component

```typescript
interface TranscriptPreviewProps {
  transcript: string;
  state: PTTState;
  onConfirm: () => void;
  onDiscard: () => void;
  onEdit: (text: string) => void;
}

function TranscriptPreview({
  transcript, state, onConfirm, onDiscard, onEdit
}: TranscriptPreviewProps) {
  // Overlay that appears at the bottom of the screen above InputBar
  // Shows:
  //   - "Recording..." with duration counter when state === 'recording'
  //   - "Transcribing..." with spinner when state === 'transcribing'
  //   - Editable transcript text when state === 'preview'
  //   - Enter to confirm, Escape to discard instructions
  // Transcript is an editable text field — player can fix STT errors
}
```

### Mic Permission

First PTT press triggers `getUserMedia()` permission prompt. If denied, PTT is disabled with a visual indicator. The permission state should be tracked:

```typescript
const [micPermission, setMicPermission] = useState<'prompt' | 'granted' | 'denied'>('prompt');
```

### InputBar Coordination

PTT must not interfere with typing. Rules:
- If InputBar has focus → Space types a space, PTT is inactive
- If InputBar does not have focus → Space activates PTT
- When TranscriptPreview is showing → keyboard shortcuts (Enter, Escape) go to preview, not InputBar

### What NOT to Touch

- Server-side code — PTT is entirely client-side
- `useWhisper` / `LocalTranscriber` (57-9) — use transcribe() as-is
- AudioEngine (57-6) — PTT does not play audio
- InputBar (57-3) — coordinate with it, don't modify it

## Scope Boundaries

**In scope:**
- `usePushToTalk` hook with state machine, key binding, MediaRecorder
- `TranscriptPreview` component with edit/confirm/discard
- Space key binding with InputBar focus coordination
- Mic permission handling and denied state
- Recording duration display
- Transcript editing before confirm
- Tests: PTT state transitions, key binding, transcript confirm sends PLAYER_ACTION, discard clears transcript, InputBar focus prevents PTT

**Out of scope:**
- Whisper STT engine (57-9, prerequisite)
- WebRTC voice muting during PTT (P2 — WebRTC is a separate epic)
- Configurable PTT key (Space only for now)
- Voice activity detection (manual PTT only)

## Integration Point

**Where does this get called?** `usePushToTalk` is called by `App.tsx` with the `transcribe` function from `useWhisper` (57-9) and an `onConfirm` callback that sends a `PLAYER_ACTION` via `useWebSocket.send()` (57-1). The `TranscriptPreview` component is rendered by `App.tsx` as an overlay above the `InputBar` (57-3). The confirmed text reaches the server at `GameServer._dispatch()` → `_handle_action()` in `sidequest/server/app.py` — identical to typed input.

## AC Context

### AC-1: Space key starts and stops recording

**What:** Pressing Space (when InputBar not focused) starts MediaRecorder. Releasing Space stops it and begins transcription.

**Verify:** Mock getUserMedia. Press Space. Assert MediaRecorder starts. Assert state is 'recording'. Release Space. Assert MediaRecorder stops. Assert state transitions to 'transcribing'.

### AC-2: Transcript preview appears after transcription

**What:** After Whisper returns text, TranscriptPreview shows the transcript in an editable field.

**Verify:** Mock transcribe() returning "I search the room". Complete PTT cycle. Assert TranscriptPreview renders with text "I search the room". Assert state is 'preview'.

### AC-3: Enter confirms and sends PLAYER_ACTION

**What:** Pressing Enter in preview state calls onConfirm with the transcript text and returns to idle.

**Verify:** Complete PTT cycle to preview state. Press Enter. Assert onConfirm was called with the transcript. Assert state returns to 'idle'. Assert TranscriptPreview is hidden.

### AC-4: Escape discards transcript

**What:** Pressing Escape in preview state discards the transcript and returns to idle without sending.

**Verify:** Complete PTT cycle to preview state. Press Escape. Assert onConfirm was NOT called. Assert state returns to 'idle'.

### AC-5: Space in InputBar types normally

**What:** When InputBar has focus, Space key types a space character and does not activate PTT.

**Verify:** Focus InputBar. Press Space. Assert InputBar value contains a space. Assert PTT state remains 'idle'.

### AC-6: Transcript is editable before confirm

**What:** The player can edit the transcript text before confirming to fix STT errors.

**Verify:** Complete PTT cycle. Transcript shows "I searched the room". Edit to "I search the room". Press Enter. Assert onConfirm called with "I search the room" (edited version).

### AC-7: Mic permission denied disables PTT

**What:** If the user denies microphone permission, PTT shows a disabled indicator and Space does nothing.

**Verify:** Mock getUserMedia to reject with NotAllowedError. Press Space. Assert state remains 'idle'. Assert mic permission state is 'denied'.
