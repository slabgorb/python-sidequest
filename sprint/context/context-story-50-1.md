---
parent: 50-context.md
workflow: tdd
---
# Story 50-1: Define WebSocket message protocol

## Business Context

Every client-server message in the custom game client flows through a typed protocol. This story defines that protocol: the `MessageType` enum (all message kinds for both directions), the `GameMessage` dataclass (the envelope every message is wrapped in), and the payload shape documentation for each type.

Getting the protocol right before writing server or client code prevents fragile string comparisons and enables exhaustive `match` dispatch. All subsequent E41 and E42 stories depend on this foundation.

## Technical Guardrails

- **Create:** `sidequest/server/__init__.py` — package init (empty)
- **Create:** `sidequest/server/protocol.py` — `MessageType` enum, `GameMessage` dataclass, payload field constants
- **Pattern:** `MessageType` extends `str, Enum` — same pattern as `TurnStatus` in `sidequest/game/multiplayer_session.py`
- **Pattern:** `GameMessage` is a `@dataclass` with `type: MessageType`, `payload: dict`, `player_id: str | None = None`, `timestamp: float = field(default_factory=time.time)`
- **Serialization:** `GameMessage.to_json()` → `str` and `GameMessage.from_json(str)` class method. Use `dataclasses.asdict` + `json.dumps`/`json.loads`.
- **Do not** use Pydantic for the protocol — keep it a plain dataclass. The wire format is JSON; Pydantic overhead is unnecessary here.
- **Reference:** Full `MessageType` enum values are defined in `docs/adr-custom-game-client.md` Section 1 (Component Design). Use exactly those names.

## Scope Boundaries

**In scope:**
- `sidequest/server/` package skeleton (`__init__.py`)
- `MessageType` enum with all message types from the ADR (both client→server and server→client directions)
- `GameMessage` dataclass with serialization methods
- Docstring payload documentation for each `MessageType` (what fields to expect in `payload`)
- Tests for round-trip serialization

**Out of scope:**
- The actual server that sends/receives these messages (41-2)
- Any client-side code
- `NarrationSegment` or `VoiceSegment` structured types (post-MVP)

## AC Context

1. **Package exists:** `from sidequest.server.protocol import MessageType, GameMessage` does not raise `ImportError`.

2. **All message types present:** `MessageType` contains exactly the types from the ADR: `PLAYER_ACTION`, `SESSION_CONTROL`, `VOICE_SIGNAL` (client→server) and `NARRATION`, `COMBAT_EVENT`, `MAP_UPDATE`, `AUDIO_CUE`, `IMAGE`, `VOICE_TEXT`, `TURN_STATUS`, `PARTY_STATUS`, `SESSION_EVENT`, `CHARACTER_CREATION` (server→client).

3. **Round-trip serialization:** `GameMessage.from_json(msg.to_json()) == msg` for all field combinations including `None` values.

4. **Timestamp auto-populated:** `GameMessage(type=MessageType.NARRATION, payload={})` has a non-zero `timestamp` without explicit assignment.

5. **player_id is optional:** `GameMessage(type=MessageType.SESSION_CONTROL, payload={"command": "save"})` serializes and deserializes with `player_id=None`.

## Assumptions

- The ADR is the canonical source for message type names — do not invent new ones
- `time.time()` is sufficient for timestamps (no monotonic clock needed)
- The `payload` field is an untyped `dict`; per-type payload schemas are documented in docstrings only, not enforced at runtime
