---
parent: 44-context.md
workflow: tdd
---
# Story 44-2: NarrationSegment structured output model with audience tags

## Business Context

Plain `str` narration per player enables perception rewrites, but it cannot express finer-grained structure: a passage that only one player sees (a whisper), versus text that is shared but perception-filtered, versus fully public narration. Without a structured model, the client cannot know which CSS class to apply, and whisper TTS routing is not possible. `NarrationSegment` is the typed envelope that carries narration through the system with authorship and audience attached.

## Technical Guardrails

- **Create:** `sidequest/server/narration.py` — define `NarrationSegment` as a Pydantic `BaseModel` and `NarrationParser` as a plain class. These are server-side concerns; the client receives the serialized form.
- **`NarrationSegment` fields:**
  - `text: str` — the rendered text for this segment
  - `audience: list[str] | None` — `None` means all connected players; `["player_id"]` means whisper to one player only
  - `segment_type: Literal["shared", "whisper", "perception_altered"]` — drives client CSS class selection
- **`NarrationParser`:** Parses raw narration text for `[WHISPER:player_id]...[/WHISPER]` markup. Strips markup tags from output text. Untagged text becomes `segment_type="shared"`, `audience=None`. Tagged text becomes `segment_type="whisper"`, `audience=["player_id"]`.
- **Modify:** `sidequest/server/app.py` — `deliver_turn_result()` now wraps each player's narration string through `NarrationParser.parse()` and attaches the resulting `list[NarrationSegment]` to the `NARRATION` message payload under the `"segments"` key. The `"text"` key remains for backwards compatibility (plain text join of all segments the player can see).
- **Do not modify:** `PerceptionRewriter`, `PartyResponse`, `MultiplayerSession`. The parser is a post-processing step in the server delivery layer only.
- **Pattern:** Follow existing Pydantic model style in `sidequest/voice/protocol.py` — `BaseModel` with typed fields, no `extra="allow"` unless needed.

## Scope Boundaries

**In scope:**
- `NarrationSegment` Pydantic model
- `NarrationParser` class with `[WHISPER:player_id]...[/WHISPER]` markup parsing
- Server integration: `deliver_turn_result()` attaches `segments` to `NARRATION` payload
- Unit tests for the parser (tagged, untagged, mixed, malformed markup)

**Out of scope:**
- Client rendering of whisper segments (Story 44-3)
- Whisper TTS routing (Story 44-4)
- Changing the Narrator agent's system prompt to produce whisper markup
- `perception_altered` segment type detection (future — requires Narrator agent changes to flag which segments were altered)

## AC Context

1. **Pydantic model valid:** `NarrationSegment(text="You notice the knife.", audience=["kael"], segment_type="whisper")` instantiates without error. `NarrationSegment(text="The merchant smiles.", audience=None, segment_type="shared")` instantiates without error.

2. **Parser: untagged text:** `NarrationParser().parse("The merchant greets you warmly.")` returns `[NarrationSegment(text="The merchant greets you warmly.", audience=None, segment_type="shared")]`.

3. **Parser: whisper markup:** `NarrationParser().parse("The party enters.\n[WHISPER:kael]You notice her hand trembling.[/WHISPER]\nTheron takes a seat.")` returns three segments: `shared` "The party enters.", `whisper` audience=`["kael"]` "You notice her hand trembling.", `shared` "Theron takes a seat."

4. **Parser: malformed markup fallback:** If `[WHISPER:...]` is opened but not closed, the entire text is treated as a single `shared` segment. No exception raised.

5. **Server payload includes segments:** After `deliver_turn_result()`, the `NARRATION` message sent to each player contains both `"text"` (the plain text for that player) and `"segments"` (list of serialized `NarrationSegment` dicts). Whisper segments with `audience` not including this player are excluded from that player's `segments` list.

## Assumptions

- Story 44-1 is complete: `deliver_turn_result()` already routes per-player text
- The Narrator agent may or may not emit `[WHISPER:]` markup in practice — the parser is defensive and handles absence of markup gracefully
- `segment_type="perception_altered"` is defined in the model but not yet populated by the parser (reserved for future Narrator agent changes)
