---
story_id: "25-6"
jira_key: ""
epic: "25"
workflow: "tdd"
---
# Story 25-6: Voice/TTS integration in TUI via Piper pipeline

## Story Details
- **ID:** 25-6
- **Jira Key:** (to be created)
- **Epic:** 25 - TUI as Primary Local Play Experience
- **Workflow:** tdd
- **Stack Parent:** 25-5 (Audio status real-time updates)

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-20T15:54:04Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T15:54:04Z | - | - |

## Story Context

**Title:** Voice/TTS integration in TUI via Piper pipeline

**Description:** Integrate Piper-based text-to-speech (TTS) into the TUI, enabling narrated dialogue and descriptions. Wire Piper pipeline into the audio subsystem so narration streams in real-time alongside game events.

**Acceptance Criteria:**
1. Piper TTS pipeline integrated into audio subsystem
2. Narrator agent can trigger TTS rendering via audio channel
3. TUI audio panel displays TTS status (buffering, streaming, idle)
4. Real-time narration playback with text synchronization
5. Tests cover TTS initialization, rendering, and status updates

**Points:** 3
**Priority:** p3
**Status:** backlog → in_progress

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story requires new module (LocalVoiceAdapter), new UI state (TTSState), and wiring changes

**Test Files:**
- `tests/test_voice_tts_tui_piper.py` - 46 tests covering all 5 ACs

**Tests Written:** 46 tests covering 5 ACs
**Status:** RED (38 failing, 8 passing — passing tests verify existing pipeline works)

**Handoff:** To Dev for implementation

## Delivery Findings

### TEA (test design)
- **Gap** (non-blocking): `MixerSnapshot` is a `@dataclass` not a Pydantic model, so adding `tts_state` field requires updating the dataclass definition and all callers that construct it. Affects `sidequest/ui/audio_status.py` (add `tts_state` field with default). *Found by TEA during test design.*
- **Gap** (non-blocking): `orchestrator.audio_snapshot()` returns `None` when no audio pipeline is configured. The TTS state should still be reportable even without music/SFX. Affects `sidequest/orchestrator.py` (`audio_snapshot` should return a minimal snapshot with TTS state when voice_adapter is set). *Found by TEA during test design.*

## Design Deviations

### TEA (test design)
- **LocalVoiceAdapter location:** Tests expect `sidequest.voice.local_adapter.LocalVoiceAdapter`. Dev may choose a different module path; update imports accordingly.
- **TTSTextSync message:** Tests expect a `TTSTextSync` message class on `sidequest.ui.app` for text synchronization. Dev may implement this differently (e.g., Textual reactive or custom event). Tests should be adapted if the mechanism changes but the behavior is preserved.
- **on_segment callback:** Tests expect `LocalVoiceAdapter(on_segment=callback)` constructor pattern for segment-level callbacks. Dev may use an event/observer pattern instead.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/voice/local_adapter.py` - New LocalVoiceAdapter class for TUI-based TTS playback
- `sidequest/ui/audio_status.py` - Added TTSState enum, tts_state property on AudioStatus, tts_state field on MixerSnapshot
- `sidequest/ui/app.py` - Added TTSTextSync message, _create_voice_adapter, _warm_up_voice, wired voice adapter into TUI lifecycle
- `sidequest/orchestrator.py` - Auto-create LocalVoiceAdapter when none provided, skip empty narration, inject tts_state into audio_snapshot
- `tests/test_tts_voice_wiring.py` - Updated 2 tests for new default LocalVoiceAdapter behavior
- `tests/test_voice_pipeline_activation.py` - Updated 3 tests for new default LocalVoiceAdapter behavior

**Tests:** 46/46 passing (GREEN) — 6126/6127 full suite (1 pre-existing failure unrelated)
**Branch:** feat/25-6-voice-tts-tui-piper (pushed)

**Handoff:** To next phase
