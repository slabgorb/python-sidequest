---
story_id: "5-4"
jira_key: null
epic: "5"
workflow: "tdd"
---

# Story 5-4: LibraryBackend — curated audio playback from genre packs

## Story Details
- **ID:** 5-4
- **Jira Key:** (none — personal project)
- **Workflow:** tdd
- **Stack Parent:** 5-3 (feat/5-3-audiomixer-pygame-3ch-crossfade-ducking)

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16 | - | - |

## Story Context

**Title:** LibraryBackend — curated audio playback from genre packs

**Description:** Build a backend system for curated audio playback that integrates with genre pack AudioConfig definitions. This story receives AudioCue objects from the AudioInterpreter and plays them through the AudioMixer with proper ducking and crossfading. Supports playing background tracks, ambient loops, and SFX cues from the genre pack audio library.

**Points:** 2
**Priority:** p1

**Dependencies:** 5-3 (AudioMixer completed)

**Acceptance Criteria:**
- LibraryBackend class accepts genre pack AudioConfig and resolves audio file paths
- Implements audio cue lookup from genre pack library (background tracks, ambient loops, SFX)
- Integrates with AudioMixer for playback (sends AudioCue → receives playback handle)
- Handles missing audio files gracefully (fallback or error handling)
- Full test coverage for cue resolution and mixer integration
- Code passes project quality gates (ruff check, format validation)

## Delivery Findings

No upstream findings.

## Design Deviations

None yet.
