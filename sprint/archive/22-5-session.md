---
story_id: "22-5"
jira_key: "none"
epic: "22"
workflow: "trivial"
---
# Story 22-5: Voice WebSocket connection cleanup

## Story Details
- **ID:** 22-5
- **Jira Key:** none
- **Workflow:** trivial
- **Type:** bug
- **Points:** 1
- **Priority:** p2
- **Stack Parent:** none

## Description

Voice WebSocket connections from Discord are not being properly cleaned up when the bot disconnects from the voice channel or a game session ends. During a 20-minute playtest, 10 unclosed connections were observed, which will accumulate in long sessions and degrade process resources.

## Investigation

The issue is in `DiscordVoiceAdapter.shutdown()` which calls `await self.disconnect()`, but the current implementation has gaps:

1. **VoiceClient cleanup incomplete**: When `nextcord.VoiceClient.disconnect()` is called, it may not fully close all underlying WebSocket connections. The media connection needs explicit cleanup.

2. **No explicit media session cleanup**: The Discord media session (separate from the main gateway connection) requires explicit closure via `vc.cleanup()`.

3. **Task/connection lingering**: Asyncio tasks spawned by the voice connection may continue running after disconnect. We need to ensure all background tasks are cancelled.

4. **Process termination race**: When shutting down FFmpeg processes, we kill them but may not wait long enough for cleanup.

## Acceptance Criteria

- AC1: `DiscordVoiceAdapter.shutdown()` calls `cleanup()` on the VoiceClient to release media connection resources
- AC2: All FFmpeg processes are properly terminated and reaped before returning from shutdown
- AC3: No orphaned asyncio tasks remain after shutdown
- AC4: Unit tests verify cleanup is called in the right order
- AC5: No warnings or errors logged during shutdown of a clean session

## Workflow Tracking
**Workflow:** trivial
**Phase:** implement
**Phase Started:** 2026-03-20T04:03:49Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T00:10:00Z | 2026-03-20T04:03:49Z | 3h 53m |
| implement | 2026-03-20T04:03:49Z | - | - |

## Sm Assessment

Voice WebSocket connection cleanup. 1-point trivial. Fix resource leaks during voice disconnect — proper VoiceClient cleanup, FFmpeg process reaping, task cancellation. Last story in epic 22.

## Delivery Findings

No upstream findings.

## Design Deviations

### Dev (implementation)
- No deviations from spec.

## Implementation Notes

**Files to modify:**
- `sidequest/discord/voice_adapter.py` — enhance `shutdown()` and `disconnect()` methods
- `sidequest/discord/bot.py` — ensure proper shutdown sequencing
- `tests/test_bot_voice_wiring.py` — add cleanup verification tests

**Key changes:**
1. Call `vc.cleanup()` after `vc.disconnect()` to release media resources
2. Extend wait time for FFmpeg processes to ensure proper termination
3. Add task cancellation check before returning from shutdown
4. Log cleanup steps for observability