---
parent: context-epic-52.md
workflow: tdd
---

# Story 52-1: Streaming narrator response — token-level text delivery to client

## Business Context

Every player input currently freezes the entire game until the narrator finishes generating its full response — often 8-15 seconds of silence. During a real session this feels like the engine has crashed. Players lose immersion and table energy collapses.

Streaming fixes this by sending narration to the client word-by-word (or chunk-by-chunk) as Claude produces it. Players see text appearing within 1-2 seconds of submission, and the table stays alive while the narrator finishes. This is the single highest-leverage latency improvement in Epic 52: it does not make Claude faster, but it makes the wait feel dramatically shorter.

TTS via `SynthesisStream` already operates sentence-by-sentence — streaming text delivery must match that cadence so that audio and visual narration stay synchronized.

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/orchestrator.py` — `handle_player_input` must gain a streaming variant that yields chunks as they arrive from the Claude subprocess instead of accumulating them
  - `sidequest/server/app.py` — `_handle_action` must consume the streaming response and call `broadcast` (or `_send_ws`) once per chunk rather than once at the end
  - `sidequest/server/protocol.py` — add `NARRATION_CHUNK` and `NARRATION_END` to `MessageType` enum so the client can distinguish incremental chunks from the final terminator
  - `sidequest/client/narrative_view.py` — `appendMarkdown` JS function must handle partial text (append to an in-progress block instead of creating a new block per chunk); a new `appendMarkdownChunk` / `finalizeNarrationBlock` JS API pair is the correct pattern

- **Claude CLI streaming:** `claude -p ... --output-format stream-json` (or `stream-text`) emits newline-delimited JSON events. Each event has `type: "content_block_delta"` with a `delta.text` field. The subprocess stdout must be read line-by-line with `asyncio.create_subprocess_exec` and `stdout=asyncio.subprocess.PIPE`, iterating `proc.stdout` as an async line iterator. See `_send_headless` in `orchestrator.py` for the existing subprocess pattern.

- **New method signature:** Add `handle_player_input_streaming(player_input, player_id) -> AsyncIterator[str]` on `Orchestrator`. The existing `handle_player_input` must remain unchanged (returns `str`) to avoid breaking the TUI and Discord paths. The server calls the streaming variant; TUI/Discord call the bulk variant.

- **Do NOT touch:**
  - `AgentSession._send_headless` — that method is used by non-narrator agents; only add a parallel streaming path, do not modify the existing one
  - TUI code under `sidequest/` (non-server paths)
  - Discord path in `orchestrator.py`

- **Background pipelines:** The streaming variant must still fire `_bg_state_update`, `_bg_render`, `_bg_audio`, `_bg_voice`, `_bg_document` after the stream is complete (same as the bulk path). These pipelines need the full response text, so buffer it during streaming.

- **Markdown partial safety:** The client must not attempt to parse incomplete markdown mid-stream (e.g., a half-written `**bold**`). Buffer chunks into an in-progress `<div>` and finalize (re-render as markdown) on `NARRATION_END`.

- **Pattern reference:** `SynthesisStream.synthesize()` in `sidequest/voice/stream.py` is the existing async-iterator TTS pattern. Follow the same structure for the text streaming iterator.

## Scope Boundaries

**In scope:**
- `NARRATION_CHUNK` and `NARRATION_END` message types in `protocol.py`
- `handle_player_input_streaming()` async generator on `Orchestrator`
- Server `_handle_action` consuming the streaming path and broadcasting per-chunk
- Client `NarrativeView` receiving chunks, accumulating into an in-progress block, finalizing on `NARRATION_END`
- Tests: chunk delivery order, `NARRATION_END` always sent even on exception, partial markdown buffering

**Out of scope:**
- TUI streaming (TUI still uses bulk `handle_player_input`)
- Discord streaming (Discord path is unaffected)
- Token-level streaming (sentence or paragraph granularity is acceptable for the initial implementation)
- TTS synchronization tuning — TTS still operates on the complete narration after streaming finishes (a future story can pipeline text→TTS per sentence)
- Per-player selective streaming (all connected clients receive the same stream)

## AC Context

1. **First chunk arrives quickly:** From the moment the server sends `PLAYER_ACTION`, the client receives the first `NARRATION_CHUNK` within 2 seconds on a local network connection. Test: mock a streaming orchestrator that yields immediately; assert that `NARRATION_CHUNK` is sent before the full response would complete.

2. **`NARRATION_END` always fires:** Even if the Claude subprocess exits with a non-zero code or raises mid-stream, the server sends `NARRATION_END` before it sends `ERROR`. Test: simulate subprocess failure after 2 chunks; assert `NARRATION_END` appears in the message sequence.

3. **Chunks arrive in order:** Concatenating all `NARRATION_CHUNK` payloads (in receive order) plus any final `NARRATION_END` text yields the complete narrator response, byte-for-byte. Test: compare concatenated stream vs. bulk response for the same prompt.

4. **Bulk path unchanged:** `handle_player_input()` (non-streaming) still returns a complete `str` and passes all existing tests. No existing tests should be modified.

5. **Client accumulates into one block:** All chunks for a single narrator response appear inside one `<div class="narration-block">`. A second player action does not start appending into the previous block. Test via JS DOM inspection or by inspecting the `runJavaScript` call sequence.

6. **Background pipelines receive full text:** `_bg_state_update`, `_bg_render`, and `_bg_audio` are each called exactly once with the complete concatenated response, not with individual chunks. Test with mocked pipeline methods.

## Assumptions

- `claude --output-format stream-json` (or `stream-text`) is available in the installed `claude` CLI version; if not, the story needs a fallback to bulk mode with a feature flag
- The aiohttp WebSocket does not impose per-message framing overhead that would make many small sends worse than one large send — WebSocket frames are cheap
- A single narrator response is short enough (3-5 sentences per BREVITY prompt) that buffering the full text in memory before firing background pipelines is safe
- The `NARRATION_CHUNK` payload shape is `{"text": "<chunk>", "seq": <int>}` and `NARRATION_END` is `{"player_id": "<id>"}` — seq is monotonically increasing from 0

## Interaction Patterns

**Wire format — streaming narration:**
```
client → server:  PLAYER_ACTION { action: "I search the room" }
server → client:  NARRATION_CHUNK { text: "You scan the dusty shelves,", seq: 0 }
server → client:  NARRATION_CHUNK { text: " fingers trailing over cracked spines.", seq: 1 }
server → client:  NARRATION_CHUNK { text: " Behind the third tome you find a brass key.", seq: 2 }
server → client:  NARRATION_END { player_id: "player-1" }
```

The client keeps an open `<div class="narration-block narration-streaming">` while chunks arrive and removes the `narration-streaming` class on `NARRATION_END`.
