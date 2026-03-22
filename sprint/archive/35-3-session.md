---
story_id: "35-3"
jira_key: "no-jira"
epic: "35"
workflow: "trivial"
---
# Story 35-3: Consolidate voice_presets — remove redundant top-level field

## Story Details
- **ID:** 35-3
- **Jira Key:** no-jira
- **Workflow:** trivial
- **Type:** chore
- **Points:** 1
- **Priority:** p2
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** trivial
**Phase:** review
**Phase Started:** 2026-03-22T03:29:33Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T23:30:00Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->
### Dev (implementation)
- No upstream findings during implementation.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/genre/models.py` - Removed `VoicePresets` class, `GenrePack.voice_presets` field, `AudioConfig.get_voice_preset()` method
- `sidequest/genre/loader.py` - Removed `VoicePresets` import and `voice_presets.yaml` from `_FILE_MAP`
- `sidequest/genre/resolve.py` - Removed `voice_presets=` from resolve() call
- `tests/test_genre_pack.py` - Removed `TestVoicePresetsModel` class and voice_presets references
- `tests/test_creature_voice_presets.py` - Removed `TestAudioConfigVoicePresetLookup` class, updated integration tests
- `tests/test_low_fantasy_pack.py` - Removed voice_presets stub test and file list entry
- `tests/test_piper_model_manager.py` - Removed `test_voice_presets_yaml_extracts_models`

**Tests:** 676 passing, 0 regressions (1 pre-existing TTS failure unrelated)
**Branch:** feat/35-3-consolidate-voice-presets (pushed)
**Net:** 7 files, 6 insertions, 145 deletions

**Handoff:** To next phase (review)

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
### Dev (implementation)
- No deviations from spec.