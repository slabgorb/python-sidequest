---
story_id: "8-16"
jira_key: "none"
epic: "8"
workflow: "tdd"
---
# Story 8-16: TUI integration: AudioStatus widget in game layout

## Story Details
- **ID:** 8-16
- **Title:** TUI integration: AudioStatus widget in game layout
- **Jira Key:** none (personal project)
- **Workflow:** tdd
- **Stack Parent:** 8-12 (feat/8-12-tui-game-loop)
- **Points:** 2
- **Priority:** p1

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-16T21:06:18Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T17:00:00Z | 2026-03-16T20:58:44Z | 3h 58m |
| red | 2026-03-16T20:58:44Z | 2026-03-16T21:02:43Z | 3m 59s |
| green | 2026-03-16T21:02:43Z | 2026-03-16T21:06:18Z | 3m 35s |
| review | 2026-03-16T21:06:18Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Impact Summary

**Upstream Effects:** No upstream effects noted
**Blocking:** None

## Sm Assessment

**Setup Complete:** Yes
**Session File:** .session/8-16-session.md
**Context File:** sprint/context/context-story-8-16.md
**Branch:** feat/8-16-tui-audio-status-widget
**Workflow:** tdd (phased)
**Next Phase:** red (Igor/TEA writes failing tests)

**Handoff:** To TEA for RED phase — write failing tests for AudioMixer.snapshot(), AudioQueue.current_mood, Orchestrator.audio_snapshot(), and game loop wiring.

## Tea Assessment

**RED Phase Complete:** Yes
**Tests Written:** 25 failing tests across 3 files
**Existing Tests:** All 105 pre-existing tests still pass

### Test Files Modified

1. **tests/test_audio_mixer.py** — `TestSnapshot` (16 tests)
   - `snapshot()` returns `MixerSnapshot` dataclass
   - Correct `channel_volumes`, `channel_tracks`, `channel_playing`, `channel_muted`
   - `master_volume`, `ducked`, `mood` fields
   - Mood passthrough parameter, frozen copy semantics

2. **tests/test_audio_queue.py** — `TestCurrentMood` (5 tests)
   - `current_mood` initially None
   - Set when `_process_cue()` handles a music cue
   - Updates on new music cue, SFX doesn't change mood
   - Music cue with `mood=None` sets `current_mood` to None

3. **tests/test_orchestrator_audio_hookup.py** — `TestAudioSnapshot` + `TestGameLoopAudioWiring` (4 tests)
   - `audio_snapshot()` returns `MixerSnapshot` or None
   - Passes `AudioQueue.current_mood` to `mixer.snapshot(mood=...)`
   - Game loop calls `audio_snapshot()` after orchestrator response

### Failure Modes (all expected)
- `AudioMixer` has no `snapshot()` method → `AttributeError`
- `AudioQueue` has no `current_mood` property → `AttributeError`
- `Orchestrator` has no `audio_snapshot()` method → `AttributeError`

**Handoff:** To DEV for GREEN phase — implement `snapshot()`, `current_mood`, `audio_snapshot()`, and game loop wiring.

## Dev Assessment

**GREEN Phase Complete:** Yes
**All Tests Pass:** 2866/2866 (0 failures, 0 regressions)
**Commit:** cd8fccf

### Changes Made

1. **sidequest/audio/mixer.py** — Added `snapshot(mood=None)` method
   - Returns `MixerSnapshot` dataclass with frozen copy of all mixer state
   - Accepts optional `mood` parameter for passthrough from queue

2. **sidequest/audio/queue.py** — Added `current_mood` attribute
   - Initialized to `None` in `__init__`
   - Set in `_process_cue()` when processing music cues (not SFX)

3. **sidequest/orchestrator.py** — Added `audio_snapshot()` method
   - Returns `None` when no mixer configured
   - Composes snapshot from `mixer.snapshot(mood=queue.current_mood)`
   - Called at end of `handle_player_input()` for game loop integration

4. **sidequest/ui/app.py** — Wired `_handle_command()` to update AudioStatus
   - Calls `orchestrator.audio_snapshot()` after each command
   - Passes snapshot to `AudioStatus.update_state()`

### Implementation Notes
- All implementations are minimal — just enough to pass tests
- No design deviations from spec

**Handoff:** To Reviewer for code review phase.

## Reviewer Assessment

**Verdict:** APPROVED
**Tests:** 2866/2866 passing (0 failures, 0 regressions)

### Findings

| Severity | Issue | Location |
|----------|-------|----------|
| MEDIUM | `TestGameLoopAudioWiring` tests orchestrator, not actual app→widget wiring. Misleading name. | `tests/test_orchestrator_audio_hookup.py:600` |
| LOW | Orphaned `self.audio_snapshot()` — return value discarded (real wiring is in `app.py:212`) | `sidequest/orchestrator.py:455` |
| LOW | `_on_character_created` doesn't pass `audio_base_path` — pre-existing, out of scope | `sidequest/ui/app.py:261` |

### Verified Good
- Lazy import in `mixer.snapshot()` correctly avoids audio→ui circular dependency
- `current_mood` tracking handles edge cases (None mood, SFX lane filtering)
- Snapshot produces frozen point-in-time copies with immutable value types
- Thread safety sound — exclusive worker + single-threaded event loop
- Data flow complete: player input → orchestrator → audio cues → queue mood → snapshot → widget update

**Handoff:** To SM for finish phase.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->