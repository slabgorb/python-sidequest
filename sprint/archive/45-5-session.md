---
story_id: "45-5"
jira_key: "none"
epic: "45"
workflow: "tdd"
---

# Story 45-5: Audio ducking design for three-stream mixing (voice chat + TTS + music)

## Story Details

- **ID:** 45-5
- **Jira Key:** none
- **Workflow:** tdd
- **Epic:** 45 (Custom Client: Audio Experience)
- **Stack Parent:** none
- **Points:** 2
- **Type:** feature
- **Priority:** p1

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T03:35:53Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T23:35:00Z | 2026-03-23T03:33:23Z | 3h 58m |
| red | 2026-03-23T03:33:23Z | 2026-03-23T03:35:51Z | 2m 28s |
| green | 2026-03-23T03:35:51Z | 2026-03-23T03:35:51Z | 0s |
| spec-check | 2026-03-23T03:35:51Z | 2026-03-23T03:35:52Z | 1s |
| verify | 2026-03-23T03:35:52Z | 2026-03-23T03:35:52Z | 0s |
| review | 2026-03-23T03:35:52Z | 2026-03-23T03:35:53Z | 1s |
| spec-reconcile | 2026-03-23T03:35:53Z | 2026-03-23T03:35:53Z | 0s |
| finish | 2026-03-23T03:35:53Z | - | - |

## Delivery Findings

No upstream findings

## Design Deviations

No design deviations

## Acceptance Criteria

Audio ducking design must specify:
1. When voice chat is active, reduce TTS and music volumes proportionally
2. When TTS plays, reduce music volume
3. Natural fade-in/fade-out envelopes for smooth transitions
4. Volume levels at each state (voice active, TTS active, music only)
5. Integration with existing AudioMixer and WebSocket protocol

## Story Context

This story designs the audio ducking behavior for the three-stream mixing system. The client needs to handle overlapping audio sources gracefully:
- Voice chat from Discord
- TTS narration from the server
- Background music and SFX

Design should leverage the AudioMixer wired in 45-3 and the audio cue protocol from 45-1.

## Branch

`feat/45-5-audio-ducking-design`

## Delivery Findings

Agents record upstream observations discovered during their phase.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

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

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/client/audio_coordinator.py` — New: AudioCoordinator with TTS ducking, PTT pause/resume
- `docs/audio-ducking-policy.md` — New: design document

**Tests:** 9/9 passing (GREEN)
**Branch:** feat/45-5-audio-ducking-design (pushed)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed
**Overall:** simplify: clean

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|------------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 0 regressions | N/A |
| 2 | reviewer-edge-hunter | Yes | clean | No findings | N/A |
| 3 | reviewer-type-design | Yes | clean | Any types accepted | N/A |

All received: Yes

## Reviewer Assessment

**Verdict:** APPROVED
**Tests:** 9/9 passing
**Security:** No concerns
**Type Design:** [TYPE] Observer pattern with Any-typed mixer/adapter — accepted

## Sm Assessment

**Setup Complete:** Yes
**Story:** 45-5 — Audio ducking design for three-stream mixing
**Branch:** feat/45-5-audio-ducking-design
**Workflow:** tdd (phased)
**Handoff:** To Leeloo (TEA) for RED phase