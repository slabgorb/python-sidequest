---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-9: Local browser Whisper STT — Transformers.js, WebGPU, IndexedDB caching

## Business Context

Players speak to the game via push-to-talk. Speech-to-text must happen locally in the browser — raw voice audio never leaves the client (privacy by architecture). This story implements the local Whisper STT engine using Transformers.js v3 with WebGPU acceleration.

The model is `whisper-tiny.en` (75MB), cached in IndexedDB after first download. On the M3 Max with WebGPU, transcription takes ~1.1-1.7 seconds for a 10-second clip. Fallback: WebAssembly CPU execution at ~2-3 seconds. The transcript preview UX (57-10) consumes this latency — the player reads and confirms during processing time.

This story builds the transcription engine only. PTT key binding and the transcript preview UI are 57-10.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/hooks/useWhisper.ts` | React hook: initialize Transformers.js pipeline, expose transcribe() |
| `client/src/audio/LocalTranscriber.ts` | Whisper pipeline wrapper, WebGPU detection, model loading |

### LocalTranscriber Class

```typescript
import { pipeline } from "@huggingface/transformers";

type TranscriberStatus = 'unloaded' | 'loading' | 'ready' | 'error';

class LocalTranscriber {
  private transcriber: any = null;
  status: TranscriberStatus = 'unloaded';
  private device: 'webgpu' | 'wasm' = 'wasm';

  async initialize(onProgress?: (progress: number) => void): Promise<void> {
    this.status = 'loading';
    try {
      // Detect WebGPU availability
      this.device = navigator.gpu ? 'webgpu' : 'wasm';

      this.transcriber = await pipeline(
        "automatic-speech-recognition",
        "onnx-community/whisper-tiny.en",
        {
          device: this.device,
          dtype: this.device === 'webgpu' ? 'q4' : 'q8',
          progress_callback: onProgress
            ? (p: any) => onProgress(p.progress ?? 0)
            : undefined,
        }
      );
      // Model is now cached in IndexedDB by Transformers.js
      this.status = 'ready';
    } catch (err) {
      this.status = 'error';
      throw err;
    }
  }

  async transcribe(audioBuffer: Float32Array): Promise<string> {
    if (this.status !== 'ready' || !this.transcriber) {
      throw new Error('Transcriber not initialized');
    }
    const result = await this.transcriber(audioBuffer);
    return result.text.trim();
  }

  get isWebGPU(): boolean {
    return this.device === 'webgpu';
  }
}
```

### useWhisper Hook

```typescript
interface UseWhisperResult {
  transcribe: (audio: Float32Array) => Promise<string>;
  status: TranscriberStatus;  // 'unloaded' | 'loading' | 'ready' | 'error'
  loadProgress: number;       // 0-100, for first-time model download
  isWebGPU: boolean;          // true if using WebGPU acceleration
}

function useWhisper(): UseWhisperResult {
  // Creates LocalTranscriber on mount
  // Starts initialization immediately (model download + compile)
  // Exposes transcribe() that throws if not ready
  // Reports loading progress for UI feedback
}
```

### Audio Preprocessing

MediaRecorder output (Blob) must be converted to Float32Array at 16kHz mono for Whisper:

```typescript
async function audioToFloat32(audioBlob: Blob, targetSampleRate: number = 16000): Promise<Float32Array> {
  const arrayBuffer = await audioBlob.arrayBuffer();
  // Use OfflineAudioContext to decode and resample
  const audioCtx = new OfflineAudioContext(1, 1, targetSampleRate);
  const decoded = await audioCtx.decodeAudioData(arrayBuffer);
  // Resample if needed
  const offlineCtx = new OfflineAudioContext(
    1, Math.ceil(decoded.duration * targetSampleRate), targetSampleRate
  );
  const source = offlineCtx.createBufferSource();
  source.buffer = decoded;
  source.connect(offlineCtx.destination);
  source.start();
  const resampled = await offlineCtx.startRendering();
  return resampled.getChannelData(0);
}
```

### Model Caching

Transformers.js v3 caches models in IndexedDB automatically. The 75MB download happens once. Subsequent page loads use the cached model. The `loadProgress` state in the hook tracks download progress for first-time users.

### WebGPU Detection and Fallback

```typescript
// WebGPU check
const hasWebGPU = !!navigator.gpu;
// If no WebGPU: fall back to WASM (CPU)
// WASM is slower (~2-3s for 10s audio) but still usable
// The transcript preview UX (57-10) makes this latency invisible
```

### Dependencies

Add to `client/package.json`:
```json
{
  "@huggingface/transformers": "^3.0.0"
}
```

Transformers.js v3 bundles ONNX Runtime for both WebGPU and WASM backends.

### What NOT to Touch

- Server-side code — STT is entirely client-side
- AudioEngine (57-6) — STT uses a separate audio path (MediaRecorder → Whisper)
- PTT key binding (57-10) — this story is the engine, 57-10 is the UX
- TranscriptPreview component (57-10)

## Scope Boundaries

**In scope:**
- `LocalTranscriber` class with Transformers.js pipeline initialization
- WebGPU detection and WASM fallback
- `useWhisper` hook with status, progress, and transcribe()
- Audio preprocessing (Blob → Float32Array at 16kHz)
- Model loading progress reporting
- Tests: audio preprocessing, transcriber status lifecycle, WebGPU detection

**Out of scope:**
- PTT key binding and MediaRecorder (57-10)
- TranscriptPreview UI (57-10)
- Server-side STT (not needed — local only)
- Model fine-tuning or custom vocabulary
- Multi-language support (English only for now)

## Integration Point

**Where does this get called?** `useWhisper` is called by `App.tsx` at mount time to begin model loading. The `transcribe()` function is passed to `usePushToTalk` (57-10), which feeds it captured audio from MediaRecorder and displays the result in TranscriptPreview. The confirmed transcript is sent as a `PLAYER_ACTION` — identical to typed input — via `useWebSocket.send()`.

## AC Context

### AC-1: Transcriber initializes and reports status

**What:** `LocalTranscriber.initialize()` loads the Whisper model and transitions status from 'unloaded' → 'loading' → 'ready'.

**Verify:** Create LocalTranscriber. Assert status is 'unloaded'. Call initialize(). Assert status transitions to 'loading' then 'ready'. Assert transcriber is non-null.

### AC-2: WebGPU detected when available

**What:** On hardware with WebGPU support, the transcriber initializes with `device: 'webgpu'` and `dtype: 'q4'`.

**Verify:** Mock `navigator.gpu` as truthy. Initialize transcriber. Assert `isWebGPU === true`. Assert pipeline was called with device 'webgpu'.

### AC-3: Falls back to WASM without WebGPU

**What:** On hardware without WebGPU, the transcriber initializes with `device: 'wasm'` and `dtype: 'q8'`.

**Verify:** Mock `navigator.gpu` as undefined. Initialize transcriber. Assert `isWebGPU === false`. Assert pipeline was called with device 'wasm'.

### AC-4: Audio preprocessed to 16kHz Float32Array

**What:** `audioToFloat32()` converts a MediaRecorder Blob to a Float32Array at 16kHz mono.

**Verify:** Create a test audio Blob at 48kHz stereo. Convert via `audioToFloat32()`. Assert result is a Float32Array. Assert effective sample rate is 16kHz (check array length vs duration).

### AC-5: Transcribe returns text from audio

**What:** `transcribe()` accepts a Float32Array and returns the recognized text string.

**Verify:** Initialize transcriber with mocked pipeline. Call transcribe() with test audio. Assert result is a non-empty trimmed string.

### AC-6: Loading progress reported during model download

**What:** During first-time model download, `loadProgress` updates from 0 to 100.

**Verify:** Initialize with progress callback. Assert progress callback is called with increasing values. Assert final status is 'ready'.
