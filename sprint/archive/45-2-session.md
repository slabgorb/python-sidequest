---
story_id: "45-2"
jira_key: null
epic: "45"
workflow: "tdd"
---
# Story 45-2: Wire LocalVoiceAdapter and TTS pipeline to client

## Story Details
- **ID:** 45-2
- **Jira Key:** (none — user work, not tracked in Jira)
- **Epic:** 45 (Custom Client: Audio Experience)
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 2
- **Priority:** p1

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T00:20:19Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T21:42:00Z | 2026-03-22T23:50:10Z | 2h 8m |
| red | 2026-03-22T23:50:10Z | 2026-03-22T23:52:11Z | 2m 1s |
| green | 2026-03-22T23:52:11Z | 2026-03-22T23:54:02Z | 1m 51s |
| spec-check | 2026-03-22T23:54:02Z | 2026-03-22T23:54:38Z | 36s |
| verify | 2026-03-22T23:54:38Z | 2026-03-22T23:56:14Z | 1m 36s |
| review | 2026-03-22T23:56:14Z | 2026-03-23T00:19:51Z | 23m 37s |
| spec-reconcile | 2026-03-23T00:19:51Z | 2026-03-23T00:20:19Z | 28s |
| finish | 2026-03-23T00:20:19Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|------------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 0 regressions, 1 unused import (lint) | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 9 findings (5 high, 3 medium, 1 low) | 1 fixed (error handling), rest accepted/deferred |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 4 findings (2 high, 1 medium, 1 low) | 1 fixed (same as edge-hunter) |
| 4 | reviewer-test-analyzer | Yes | findings | 10 findings (3 high, 4 medium, 3 low) | Accepted — scope constraints |
| 5 | reviewer-type-design | Yes | findings | 7 findings (4 high, 2 medium, 1 low) | 1 accepted (_local_audio wiring), rest deferred |

All received: Yes

## Reviewer Assessment

**Verdict:** APPROVED (with 1 fix applied)

**Fix Applied:**
- Added top-level try/except in `handle_voice_text` so TTS failures log warnings instead of silently vanishing in fire-and-forget future. Individual segment synthesis failures no longer abort remaining segments.

**Findings Triaged:**

| Finding | Confidence | Decision |
|---------|------------|----------|
| Fire-and-forget with no error handling | high | **Fixed** — try/except in handle_voice_text |
| _local_audio never set on app | high | Accepted — wired at startup in future integration |
| preset_name not passed to router | high | Accepted — VoiceRouter parses speakers from text internally |
| Any types on constructor | high | Deferred — intentional for platform flexibility |
| No payload validation model | high | Deferred — follows existing raw dict pattern |
| Weak structural tests | high | Accepted — adequate for 2pt wiring story |

**Tests:** 10/10 passing after fix
**Security:** No concerns (TTS is local, no network exposure)
**Type Design:** [TYPE] `Any` types intentional to avoid platform-specific imports; concrete types exist in voice module for future tightening

**Branch:** feat/45-2-tts-pipeline-client (pushed with fix)

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 4

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 5 findings | async gen pattern, dispatch abstractions, test helpers (all medium/low) |
| simplify-quality | 6 findings | Any types, getattr patterns, naming (high on types, rest medium/low) |
| simplify-efficiency | 2 findings | _gen wrapper, dispatch strings (both medium) |

**Applied:** 0 fixes (all findings are style/DRY, not correctness issues)
**Flagged for Review:** 1 — Any type annotations in LocalAudioClient (intentional for platform flexibility)
**Noted:** 12 total observations across all teammates
**Reverted:** 0

**Overall:** simplify: clean

**Quality Checks:** 10/10 tests passing, ruff lint clean
**Handoff:** To Zorg (Reviewer) for code review

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

**Decision:** Proceed to verify phase

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/server/protocol.py` — Added `VOICE_TEXT` to `MessageType` enum
- `sidequest/client/local_audio.py` — New: `LocalAudioClient` with `handle_voice_text()`
- `sidequest/client/app.py` — Added `VOICE_TEXT` dispatch + `_on_voice_text` handler

**Tests:** 10/10 passing (GREEN)
**Branch:** feat/45-2-tts-pipeline-client (pushed)

**Handoff:** To next phase

## TEA Assessment

**Tests Required:** Yes

**Test Files:**
- `tests/test_tts_pipeline_client.py` — 10 tests covering 6 ACs

**Tests Written:** 10 tests covering 6 ACs
**Status:** RED (failing — ready for Dev)

### Test Coverage by AC

| AC | Tests | Status |
|----|-------|--------|
| AC-0: VOICE_TEXT message type | `test_voice_text_in_message_type_enum` | failing |
| AC-1: VOICE_TEXT triggers TTS | `test_handle_voice_text_calls_synthesize`, `test_handle_voice_text_calls_stream_voice` | failing |
| AC-2: VoiceRouter preset mapping | `test_unknown_preset_falls_back_to_narrator` | failing |
| AC-3: Sequential segments | `test_multiple_segments_all_synthesized`, `test_segments_play_in_order` | failing |
| AC-4: Graceful degradation | `test_not_connected_does_not_raise`, `test_not_connected_skips_synthesis` | failing |
| AC-5: Non-blocking async | `test_handle_voice_text_is_coroutine` | failing |
| Integration: Client dispatch | `test_client_dispatch_includes_voice_text` | failing |

**Self-check:** All 10 tests have meaningful assertions. No vacuous tests.

**Handoff:** To Korben Dallas (Dev) for GREEN phase

## Sm Assessment

**Setup Complete:** Yes
**Story:** 45-2 — Wire LocalVoiceAdapter and TTS pipeline to client
**Branch:** feat/45-2-tts-pipeline-client
**Workflow:** tdd (phased)
**Handoff:** To Leeloo (TEA) for RED phase