---
story_id: "50-1"
jira_key: ""
epic: "50"
workflow: "tdd"
---

# Story 50-1: Define WebSocket message protocol (MessageType enum, GameMessage dataclass)

## Story Details

- **ID:** 50-1
- **Title:** Define WebSocket message protocol (MessageType enum, GameMessage dataclass)
- **Jira Key:** (pending)
- **Epic:** 50 - Custom Client: Game Server & Protocol
- **Workflow:** tdd
- **Points:** 2
- **Type:** feature
- **Stack Parent:** none

## Context

This story defines the **typed message protocol for WebSocket communication** between the custom game client and the sidequest server. It establishes the contract for all client-server messages.

**References:**
- PRD: `sprint/planning/prd-custom-game-client.md` — Full custom client product requirements
- ADR: `docs/adr-custom-game-client.md` — Architecture decision and design patterns
- Section: ADR §1 "WebSocket Message Protocol"

## Acceptance Criteria

### AC1: MessageType Enum
A `MessageType` enum in `sidequest/server/protocol.py` defines all valid message types with three categories:

**Client → Server:**
- `PLAYER_ACTION` — player submits action + optional aside/note
- `SESSION_CONTROL` — join/leave/save/load commands
- `VOICE_SIGNAL` — WebRTC signaling (offer/answer/ICE)

**Server → Client:**
- `NARRATION` — text narration + optional segments
- `COMBAT_EVENT` — combat action data
- `MAP_UPDATE` — map/fog-of-war changes
- `AUDIO_CUE` — mood changes, SFX triggers, music track
- `IMAGE` — scene illustration + alt text
- `VOICE_TEXT` — TTS voice segments
- `TURN_STATUS` — turn coordination (waiting/resolved, pending players)
- `PARTY_STATUS` — character summaries
- `SESSION_EVENT` — join/leave/disconnect
- `CHARACTER_CREATION` — character creation scene data

All enum values use snake_case strings for JSON serialization.

### AC2: GameMessage Dataclass
A `GameMessage` dataclass in `sidequest/server/protocol.py` provides the wrapper for all typed messages:

```python
@dataclass
class GameMessage:
    type: MessageType
    payload: dict
    player_id: str | None = None
    timestamp: float = field(default_factory=time.time)
```

- `type` is a MessageType enum value (not string)
- `payload` is an untyped dict (allows flexible per-message data)
- `player_id` is optional, defaults to None (used for routing)
- `timestamp` is auto-set to current UNIX time on construction
- `to_json()` serializes to `{"type": str(type), "payload": dict, "player_id": str|null, "timestamp": float}`
- `from_json(dict)` deserializes from JSON, converting type string back to enum

### AC3: Serialization Round-Trip
`GameMessage` serializes to JSON and deserializes back with type safety:

```python
msg = GameMessage(
    type=MessageType.NARRATION,
    payload={"text": "You enter a tavern."},
    player_id="alice"
)
json_str = msg.to_json()
# {"type": "narration", "payload": {"text": "You enter a tavern."}, "player_id": "alice", "timestamp": 1234567890.0}

restored = GameMessage.from_json(json.loads(json_str))
assert restored.type == MessageType.NARRATION
assert restored.payload == {"text": "You enter a tavern."}
```

### AC4: Type Safety
The module supports type checking for both enum values and payloads:
- `MessageType` is a proper Enum (not typing.Literal)
- Deserialize validates enum membership (raises ValueError if invalid type string)
- No `# type: ignore` comments needed for enum usage
- Tests verify type checking works with `mypy --strict`

### AC5: Documentation
Module docstring explains:
- What messages are client→server vs server→client
- High-level purpose of each message type
- Example use cases for key types (NARRATION, VOICE_SIGNAL, PLAYER_ACTION)
- Payload structure expectations (left to per-message design)

## Dependencies

- **No direct dependencies** — this is pure protocol definition (dataclass + enum)
- Sits at the boundary between server app and client app
- Used by `sidequest/server/app.py` (story 50-2) for dispatch
- Used by `sidequest/client/` (story 42-3+) for message handling

## Non-Dependencies

- Does NOT change the Orchestrator (stays transport-agnostic)
- Does NOT change MultiplayerSession
- Does NOT change genre pack system
- Does NOT require Jira key for this story (just epic context)

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T17:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22 | - | - |

## Delivery Findings

No upstream findings.

## Design Deviations

No design deviations yet.
