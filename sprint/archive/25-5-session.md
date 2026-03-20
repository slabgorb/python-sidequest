---
story_id: "25-5"
jira_key: null
epic: "25"
workflow: "tdd"
---

# Story 25-5: Audio status real-time updates via periodic poll or event push

## Story Details

- **ID:** 25-5
- **Jira Key:** (not set)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p2
- **Epic:** 25 - TUI as Primary Local Play Experience
- **Stack Parent:** none

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-20T14:32:13Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T14:32:13Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story adds periodic polling behavior to AudioStatus — new feature requiring test coverage

**Test Files:**
- `tests/test_audio_status_realtime.py` - 18 failing tests covering all ACs for real-time audio polling

**Tests Written:** 18 tests covering 7 ACs
**Status:** RED (failing - ready for Dev)

**AC Coverage:**
- AC1 (3 tests): Timer exists, calls audio_snapshot, updates widget
- AC2 (2 tests): Timer lifecycle — active after mount, pausable
- AC3 (2 tests): Poll interval constant exists, value 1-5s
- AC4 (2 tests): No orchestrator → no crash, widget unchanged
- AC5 (2 tests): Null snapshot handled, exception caught
- AC6 (3 tests): Mood change, track change, ducking change reflected without commands
- AC7 (2 tests): _poll_audio_status is synchronous, app remains responsive
- Edge cases (2 tests): Rapid polls, orchestrator removal mid-session

**Handoff:** To Dev for implementation

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No design deviations

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/ui/app.py` - Added AUDIO_POLL_INTERVAL constant (2s), _poll_audio_status() method, and set_interval timer in on_mount

**Tests:** 18/18 passing (GREEN)
**Branch:** feat/25-5-audio-status-realtime-updates (pushed)

**Handoff:** To review phase
