---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-5: Server TTS streaming — Kokoro synthesis on server, binary WebSocket frames

## Business Context

In the PySide6 client, TTS ran locally on each client machine. With a web client, the browser cannot run Kokoro or Piper — those are Python/native libraries. TTS moves to the server: the game server synthesizes narration audio via Kokoro and streams it to clients as binary WebSocket frames.

The server already sends `VOICE_TEXT` messages with text segments. This story adds synthesis: for each `VOICE_TEXT` segment, the server synthesizes audio and sends a `VOICE_AUDIO` binary frame. The client (57-7) will play it. The M3 Max has headroom — Kokoro synthesis is ~80ms per utterance, and narration is sequential (one player at a time).

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/server/protocol.py` | Add `VOICE_AUDIO` to `MessageType` enum |
| `sidequest/server/app.py` | Add TTS synthesis service, modify `dispatch_voice_segments()` to synthesize and stream binary frames |
| `sidequest/server/tts_service.py` | New file: server-side TTS wrapper using existing Kokoro engine |

### VOICE_AUDIO Message Type

Add to `sidequest/server/protocol.py`:

```python
class MessageType(str, enum.Enum):
    # ... existing types ...
    VOICE_AUDIO = "VOICE_AUDIO"
```

`VOICE_AUDIO` is a binary message — not JSON. The WebSocket frame contains raw audio bytes (PCM or opus). A small JSON header precedes the binary payload to identify the segment:

```
Frame format:
  [4 bytes: header length (uint32 big-endian)]
  [N bytes: JSON header {"segment_id": "...", "format": "pcm_f32le", "sample_rate": 24000}]
  [remaining bytes: audio data]
```

### TTS Service

```python
# sidequest/server/tts_service.py
class TTSService:
    """Server-side TTS synthesis using Kokoro."""

    def __init__(self, enable: bool = True) -> None:
        self._enable = enable
        self._engine = None  # lazy init

    async def _init_engine(self) -> None:
        """Lazy-init the Kokoro TTS engine."""
        if self._engine is not None:
            return
        from sidequest.voice.kokoro_engine import KokoroEngine
        self._engine = KokoroEngine()
        await self._engine.initialize()

    async def synthesize(self, text: str, voice_preset: str = "") -> bytes:
        """Synthesize text to PCM audio bytes.

        Returns raw PCM float32 audio at 24kHz mono.
        """
        if not self._enable:
            return b""
        await self._init_engine()
        return await self._engine.synthesize(text, preset=voice_preset)
```

The TTSService wraps the existing Kokoro engine (`sidequest/voice/kokoro_engine.py`). Same synthesis code, different caller — the server instead of the PySide6 client.

### GameServer Integration

Modify `dispatch_voice_segments()` to synthesize and stream:

```python
async def dispatch_voice_segments(self, segments: list[NarrationSegment]) -> None:
    """Synthesize TTS and stream audio to clients."""
    for segment in segments:
        if segment.audience == Audience.ALL:
            audio_bytes = await self.tts_service.synthesize(
                segment.text, voice_preset=segment.voice_preset or ""
            )
            if audio_bytes:
                await self.broadcast_binary(
                    MessageType.VOICE_AUDIO, audio_bytes,
                    metadata={"segment_id": segment.id}
                )
            # Also send VOICE_TEXT for clients that want text
            await self.broadcast_voice_text(segments=[segment])
        elif segment.audience == Audience.SPECIFIC_PLAYER and segment.target_player:
            audio_bytes = await self.tts_service.synthesize(
                segment.text, voice_preset=segment.voice_preset or ""
            )
            if audio_bytes:
                await self.send_binary(
                    segment.target_player, MessageType.VOICE_AUDIO, audio_bytes,
                    metadata={"segment_id": segment.id}
                )
            await self.send_voice_text_to_player(segment.target_player, segment)
```

### Binary WebSocket Sending

Add `send_binary()` and `broadcast_binary()` methods to `GameServer`:

```python
async def send_binary(self, player_id: str, msg_type: MessageType,
                      audio_data: bytes, metadata: dict | None = None) -> None:
    """Send binary audio data to a specific player."""
    ws = self.clients.get(player_id)
    if ws is None or ws.closed:
        return
    frame = self._pack_binary_frame(msg_type, audio_data, metadata or {})
    await ws.send_bytes(frame)

async def broadcast_binary(self, msg_type: MessageType, audio_data: bytes,
                           metadata: dict | None = None) -> None:
    """Send binary audio data to all connected clients."""
    frame = self._pack_binary_frame(msg_type, audio_data, metadata or {})
    for ws in self.clients.values():
        if not ws.closed:
            await ws.send_bytes(frame)

def _pack_binary_frame(self, msg_type: MessageType, audio_data: bytes,
                       metadata: dict) -> bytes:
    """Pack a binary frame: header length + JSON header + audio data."""
    import struct
    header = json.dumps({"type": msg_type.value, **metadata}).encode()
    return struct.pack(">I", len(header)) + header + audio_data
```

### Kokoro Engine Pattern

The existing Kokoro engine uses `claude -p` for voice preset selection but synthesis itself is a direct library call. The TTSService wraps this — no new LLM calls. If Kokoro is not available (dependency missing), TTS is silently disabled and only `VOICE_TEXT` messages are sent.

### What NOT to Touch

- `sidequest/voice/kokoro_engine.py` — use it as-is, just call from server context
- Web Audio playback — that is 57-7
- Client-side code — this is a server-only story
- The existing `VOICE_TEXT` message flow — `VOICE_AUDIO` is additive, not a replacement

## Scope Boundaries

**In scope:**
- `VOICE_AUDIO` added to `MessageType` enum
- `TTSService` class wrapping Kokoro for server-side synthesis
- `send_binary()` and `broadcast_binary()` methods on GameServer
- Binary frame packing with JSON header + audio data
- Modified `dispatch_voice_segments()` to synthesize + stream
- Graceful degradation: if Kokoro unavailable, only VOICE_TEXT sent
- Tests: binary frame packing/unpacking, TTSService with mocked engine, dispatch routes audio to correct players

**Out of scope:**
- Client-side audio playback (57-7)
- Web Audio engine (57-6)
- Voice preset selection changes
- Streaming partial synthesis (send whole segment as one frame for now)
- Opus encoding (send PCM initially; opus optimization is future polish)

## Integration Point

**Where does this get called?** `dispatch_voice_segments()` is already called in `GameServer._handle_action()` in `sidequest/server/app.py` after narration completes. This story modifies it to synthesize audio before sending. The `TTSService` is initialized in `GameServer.__init__()` and lazy-loads the Kokoro engine on first use.

## AC Context

### AC-1: VOICE_AUDIO type exists in protocol

**What:** `MessageType.VOICE_AUDIO` is a valid enum value in `sidequest/server/protocol.py`.

**Verify:** Import `MessageType`. Assert `MessageType.VOICE_AUDIO` exists and has value `"VOICE_AUDIO"`.

### AC-2: TTSService synthesizes audio

**What:** `TTSService.synthesize()` returns non-empty bytes for valid text input.

**Verify:** Initialize TTSService with mocked Kokoro engine. Call `synthesize("Hello world")`. Assert result is non-empty bytes. Assert engine's synthesize was called with the text.

### AC-3: Binary frames pack and unpack correctly

**What:** `_pack_binary_frame()` produces a frame that can be unpacked to recover the JSON header and audio data.

**Verify:** Pack a frame with type VOICE_AUDIO, audio data `b"test_audio"`, and metadata `{"segment_id": "abc"}`. Unpack: read 4-byte header length, parse JSON header, read remaining bytes. Assert header contains type and segment_id. Assert audio data matches.

### AC-4: Voice segments dispatch audio to correct players

**What:** `dispatch_voice_segments()` sends VOICE_AUDIO binary frames alongside VOICE_TEXT JSON messages. Whisper segments go only to the target player. Broadcast segments go to all.

**Verify:** Set up 2 connected clients. Dispatch a broadcast segment and a whisper segment targeting player 1. Assert player 1 received 2 binary frames. Assert player 2 received 1 binary frame.

### AC-5: Graceful degradation without Kokoro

**What:** If Kokoro engine fails to initialize, TTS is disabled. Only VOICE_TEXT messages are sent. No errors propagate to narration.

**Verify:** Initialize TTSService with `enable=False`. Dispatch voice segments. Assert no binary frames sent. Assert VOICE_TEXT messages sent normally.
