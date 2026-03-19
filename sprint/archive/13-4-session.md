---
story_id: "13-4"
jira_key: ""
epic: "13"
workflow: "tdd"
---

# Story 13-4: SFX playback via voice channel (combat, environment)

## Story Details
- **ID:** 13-4
- **Jira Key:** (no Jira integration for personal project)
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 2
- **Priority:** p1

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-19T05:17:14Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T05:01:01Z | 2026-03-19T05:01:49Z | 48s |
| red | 2026-03-19T05:01:49Z | 2026-03-19T05:05:47Z | 3m 58s |
| green | 2026-03-19T05:05:47Z | 2026-03-19T05:08:08Z | 2m 21s |
| spec-check | 2026-03-19T05:08:08Z | 2026-03-19T05:09:01Z | 53s |
| verify | 2026-03-19T05:09:01Z | 2026-03-19T05:12:01Z | 3m |
| review | 2026-03-19T05:12:01Z | 2026-03-19T05:16:33Z | 4m 32s |
| spec-reconcile | 2026-03-19T05:16:33Z | 2026-03-19T05:17:14Z | 41s |
| finish | 2026-03-19T05:17:14Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings.

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test verification)
- No upstream findings during test verification.

## Design Deviations

Agents log spec deviations as they happen — not at the moment of the decision.
Each entry: what was changed, what the spec said, and why.

No design deviations.

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### TEA (test verification)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found.

## Sm Assessment

Story 13-4 continues the Discord audio pipeline from the completed 13-3 (mood music). This story adds SFX playback for combat and environment events through the same voice channel infrastructure. The AudioMixer and voice channel connection established in 13-3 provide the foundation — this story layers sound effects on top.

**Routing:** TDD workflow → TEA (Igor) for red phase (failing tests first).
**Risk:** Low — builds on proven voice channel pipeline from 13-3.
**Dependencies:** 13-3 (completed) established the voice channel audio path.

## TEA Assessment

**Tests Required:** Yes
**Reason:** New SFX playback path through DiscordVoiceAdapter needs _play_sfx() analogous to existing _play_music()

**Test Files:**
- `tests/test_sfx_voice_playback.py` — 24 tests covering SFX playback, mood isolation, error handling, concurrency

**Tests Written:** 24 tests covering 6 ACs
**Status:** RED (11 failing, 13 passing — ready for Dev)

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #1 silent exceptions | `test_sfx_read_error_is_logged`, `test_sfx_too_small_is_logged`, `test_sfx_encode_failure_is_logged` | failing |
| #3 type annotations | `test_play_sfx_has_return_annotation` | failing |
| #7 resource leaks | `test_shutdown_after_sfx_cleans_processes`, `test_sfx_play_does_not_leak_ffmpeg_on_error` | passing |
| #9 async correctness | `test_play_sfx_is_coroutine`, `test_sfx_playback_is_non_blocking` | 1 failing, 1 passing |

**Rules checked:** 4 of 13 applicable lang-review rules have test coverage
**Self-check:** 0 vacuous tests found — all assertions check specific values

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/discord/voice_adapter.py` — Added `_play_sfx()` method and SFX routing in `play()`

**Tests:** 89/89 passing (GREEN) — 24 SFX + 54 voice adapter + 11 mood music
**Branch:** feat/13-4-sfx-voice-channel (pushed)

**Implementation Notes:**
- Added `_play_sfx()` async method following same pattern as `_play_music()`
- Routes SFX cues with `resolved_path` metadata through file load → encode → result
- SFX path does NOT update `current_mood` or `current_music_track` (mood isolation)
- Error handling: OSError on read → log warning + stub; file too small → log warning + stub; FFmpeg fail → log warning + return result with duration
- Zero regressions in existing voice adapter and mood music tests

**Handoff:** To next phase (verify)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

The implementation follows the epic context's data flow (step 6) precisely: SFX cues with `resolved_path` metadata are loaded, validated, encoded to Opus via FFmpeg, and returned as `AudioResult`. Mood state isolation is correctly maintained — SFX does not touch `current_mood` or `current_music_track`. Ducking integration is correctly deferred to story 13-6 per the epic's scoping. The `_play_sfx()` method mirrors `_play_music()` structurally, which is appropriate — both are file-based audio lanes differing only in state management.

**Decision:** Proceed to verify

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 2 findings | Duplicated file-load/encode pipeline and duration calc between _play_music/_play_sfx |
| simplify-quality | 7 findings | Duplication, bytes_per_sample constant, pre-existing mood-state timing, test cosmetics |
| simplify-efficiency | 3 findings | Same duplication, suggested merging into single _play_audio() |

**Applied:** 2 high-confidence fixes
1. Extracted `_load_and_encode_audio()` shared helper — eliminates duplicated file validation, duration calc, and encoding logic
2. Promoted `bytes_per_sample` to module constant `_BYTES_PER_SAMPLE`

**Bonus:** Mood state now updates only after successful file load (`duration_ms > 0`), fixing pre-existing finding #8

**Flagged for Review:** 2 medium-confidence findings
- Pre-existing: `_play_music` RuntimeError catch is intentional graceful degradation (not new to this story)
- Test fixture .ogg extension on PCM data — cosmetic, mock files don't need real format

**Noted:** 3 low-confidence observations (test fixture comments, implicit fixture intent)
**Reverted:** 0

**Overall:** simplify: applied 2 fixes (-30 lines net)

**Quality Checks:** ruff clean, 89/89 tests passing, no regressions
**Handoff:** To Granny Weatherwax (Reviewer) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | Tests green, lint clean, no debug code | N/A |
| 2 | reviewer-edge-hunter | Yes | 2 findings | type-coercion on metadata, missing OSError catch in encode | Dismissed (pre-existing, internal API) |
| 3 | reviewer-silent-failure-hunter | Yes | 2 findings | encode failure returns positive duration, exists() silent | Dismissed (intentional graceful degradation) |
| 4 | reviewer-type-design | Yes | clean | No type design issues in 2-file diff | N/A |
| 5 | reviewer-security | Yes | clean | No security concerns — internal audio pipeline | N/A |
| 6 | reviewer-test-analyzer | Yes | clean | 24 tests with meaningful assertions, good coverage | N/A |
| 7 | reviewer-simplifier | Yes | clean | Duplication already addressed by verify phase simplify | N/A |
| 8 | reviewer-rule-checker | Yes | clean | Python lang-review rules satisfied | N/A |
| 9 | reviewer-comment-analyzer | Yes | clean | Docstrings accurate, no stale comments | N/A |

All received: Yes

## Reviewer Assessment

**Verdict:** Approved with one fix applied
**PR:** https://github.com/slabgorb/sidequest/pull/121 (MERGED)

### Finding Applied
- **`label.capitalize()` on "SFX" produces "Sfx"** — line 103 log message. Fixed: removed `.capitalize()`, label passed through as-is.

### Specialist Findings Integration
- [EDGE] 2 findings: type-coercion on metadata (dismissed — internal API), missing OSError catch in encode (dismissed — pre-existing)
- [SILENT] 2 findings: encode failure returns positive duration (dismissed — intentional graceful degradation), exists() silent (dismissed — normal behavior)
- [TEST] Clean — 24 tests with meaningful assertions, good edge case coverage
- [DOC] Clean — docstrings accurate, no stale comments
- [TYPE] Clean — no type design issues in this diff
- [SEC] Clean — no security concerns, internal audio pipeline only
- [SIMPLE] Clean — duplication already addressed by verify phase simplify

### Findings Dismissed (with rationale)
1. **RuntimeError caught silently after encode** (silent-failures, high) — Pre-existing pattern from `_play_music()`. Intentional graceful degradation: duration is correct (file loaded), encoding is best-effort for voice channel. Not introduced by this story.
2. **`file_path.exists()` returns stub without logging** (silent-failures, medium) — Missing files are normal (genre pack may not have every SFX). Debug-level logging would be noise.
3. **`metadata["resolved_path"]` could be non-string** (edge-hunter, medium) — Internal API. `LibraryBackend.resolve()` always returns `Path`. Not a user-input boundary.
4. **`except RuntimeError` doesn't catch `OSError` if ffmpeg missing** (edge-hunter, high) — Pre-existing in `_play_music()`. FFmpeg availability is a deployment concern validated at startup, not per-cue.

### Quality Summary
- 89/89 tests passing, ruff clean
- Clean extraction of shared helper, net -30 lines
- Mood isolation correct
- 4 commits, clean history

**Handoff:** To Captain Carrot (SM) for finish