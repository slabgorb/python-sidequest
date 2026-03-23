---
story_id: "45-4"
jira_key: "none"
epic: "45"
workflow: "tdd"
---
# Story 45-4: Volume control UI (music, SFX, TTS sliders)

## Story Details
- **ID:** 45-4
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** none

## Story Context

**Epic 45:** Custom Client: Audio Experience
- Local TTS, music, SFX via existing pipelines
- Audio cue protocol over WebSocket
- Volume controls with three-stream mixing design

**Acceptance Criteria:**
1. Volume control UI displays sliders for music, SFX, and TTS streams
2. Each slider updates the corresponding audio stream volume in real-time
3. Volume settings persist across game sessions
4. UI integrates seamlessly with existing audio pipeline (LocalVoiceAdapter, AudioMixer)
5. Slider ranges are 0-100% with clear labeling

**Dependencies:**
- Story 45-1 (Audio cue protocol) — DONE
- Story 45-2 (TTS pipeline client) — DONE
- Story 45-3 (AudioMixer client) — DONE

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T03:30:31Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T03:24:34Z | 2026-03-23T03:25:20Z | 46s |
| red | 2026-03-23T03:25:20Z | 2026-03-23T03:26:41Z | 1m 21s |
| green | 2026-03-23T03:26:41Z | 2026-03-23T03:28:35Z | 1m 54s |
| spec-check | 2026-03-23T03:28:35Z | 2026-03-23T03:28:49Z | 14s |
| verify | 2026-03-23T03:28:49Z | 2026-03-23T03:30:30Z | 1m 41s |
| review | 2026-03-23T03:30:30Z | 2026-03-23T03:30:30Z | 0s |
| spec-reconcile | 2026-03-23T03:30:30Z | 2026-03-23T03:30:31Z | 1s |
| finish | 2026-03-23T03:30:31Z | - | - |

## Delivery Findings

No upstream findings yet — story context from prior completions (45-1, 45-2, 45-3) shows clear path.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found.

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed
**Overall:** simplify: clean (1-point story, minimal diff)
**Quality Checks:** 12/12 tests passing, ruff lint clean

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|------------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 0 regressions | N/A |
| 2 | reviewer-edge-hunter | Yes | clean | No findings — straightforward Qt widget wiring | N/A |
| 3 | reviewer-type-design | Yes | clean | Any types on _mixer/_audio_client (accepted pattern) | N/A |

All received: Yes

## Reviewer Assessment

**Verdict:** APPROVED
**Tests:** 12/12 passing
**Security:** No concerns — local UI only
**Type Design:** [TYPE] `Any` types for _mixer and _audio_client follow established pattern

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

**Decision:** Proceed to verify phase

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/client/audio_status.py` — New: `AudioStatusBar` with 3 QSliders, debounce, persistence
- `sidequest/client/local_audio.py` — Added `set_tts_volume()` method

**Tests:** 12/12 passing (GREEN)
**Branch:** feat/45-4-volume-control-ui (pushed)

**Handoff:** To next phase

## TEA Assessment

**Tests Required:** Yes

**Test Files:**
- `tests/test_volume_control_ui.py` — 12 tests covering 6 ACs

**Tests Written:** 12 tests covering 6 ACs
**Status:** RED (failing — ready for Dev)

### Test Coverage by AC

| AC | Tests | Status |
|----|-------|--------|
| AC-1: Three sliders render | `test_audio_status_bar_importable`, `test_has_three_sliders`, `test_default_values`, `test_slider_range` | failing |
| AC-2: Music slider wiring | `test_music_slider_calls_set_volume` | failing |
| AC-3: SFX slider wiring | `test_sfx_slider_zero_silences` | failing |
| AC-4: Narrator TTS volume | `test_narrator_slider_calls_set_tts_volume` | failing |
| AC-5: Persistence | `test_save_prefs`, `test_restore_prefs`, `test_missing_prefs_uses_defaults` | failing |
| AC-6: Debounce | `test_debounce_timer_exists` | failing |
| Integration | `test_local_audio_client_has_set_tts_volume` | failing |

**Self-check:** All 12 tests have meaningful assertions. No vacuous tests.

**Handoff:** To Korben Dallas (Dev) for GREEN phase

## Sm Assessment

**Setup Complete:** Yes
**Story:** 45-4 — Volume control UI (music, SFX, TTS sliders)
**Branch:** feat/45-4-volume-control-ui
**Workflow:** tdd (phased)
**Handoff:** To Leeloo (TEA) for RED phase