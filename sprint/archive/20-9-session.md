# Story 20-9: Music crossfade and fade-in/out between tracks

---
story_id: "20-9"
jira_key: "none"
epic: "20"
workflow: "tdd"
---

## Story Details

- **ID:** 20-9
- **Title:** Music crossfade and fade-in/out between tracks
- **Points:** 3
- **Workflow:** tdd
- **Repos:** sidequest
- **Epic:** 20 — Thematic Audio Variations
- **Type:** enhancement
- **Priority:** p2

## Problem Statement

Track transitions are hard cuts. AudioMixer has a `crossfade()` method with `crossfade_duration_ms` setting (default 3000ms), but it may not work in Discord mode because DiscordVoiceAdapter streams audio directly without using the local mixer. The full playback chain must be audited to ensure crossfades work for both local playback (pygame.mixer) and Discord voice channels.

Additionally, there's no support for:
1. Gradual fade-out on mood transitions (currently plays to completion)
2. Fade-in of new tracks when playing starts
3. Partial track playback with proper volume envelope

## Technical Context

### Current Architecture

1. **AudioMixer** (sidequest/audio/mixer.py):
   - Three-channel pygame.mixer with crossfade() method
   - Sets `crossfade_duration_ms` but doesn't implement the actual fade envelope
   - Has volume control via `set_volume(channel, volume)` per channel
   - Simple play/stop/is_playing state

2. **AudioQueue** (sidequest/audio/queue.py):
   - Routes cues from interpreter to mixer or Discord voice adapter
   - When music is playing and a new music cue arrives, calls `mixer.crossfade()`
   - Sets resolved_path in cue metadata for voice adapter

3. **DiscordVoiceAdapter** (sidequest/discord/voice_adapter.py):
   - Streams Opus-encoded audio via FFmpeg to Discord voice channels
   - Has ducking support but no crossfade
   - `_play_music()` encodes and streams files directly
   - No volume envelope or fade envelope

4. **MusicDirectorDecision** (sidequest/audio/protocol.py):
   - Has `transition: str = "crossfade"` field but it's never used
   - Could be extended to specify fade_in_ms, fade_out_ms, etc.

### Acceptance Criteria

1. **Local Mixer (pygame.mixer)**:
   - Crossfade from current track to next track over configurable duration
   - Fade-out of current track while fade-in of next track occurs
   - Must use volume envelopes (not stop/play)
   - Should work with looping music and non-looping SFX

2. **Discord Voice Adapter**:
   - Implement crossfade for Discord voice streaming
   - Apply fade-out to current Opus stream before stopping
   - Apply fade-in envelope to new Opus stream
   - Must not introduce lag or skips in streaming

3. **API and Protocol**:
   - AudioCue should support `fade_in_ms` and `fade_out_ms` metadata
   - MusicDirectorDecision.transition can remain "crossfade" (default)
   - AudioMixer.crossfade() should implement actual fade envelope logic
   - AudioQueue should pass fade settings through the chain

4. **Integration Points**:
   - Mood transitions trigger crossfade (already routed via AudioQueue)
   - Intensity changes within same mood might use shorter crossfade
   - Resolution/tension_build variations use standard 3000ms crossfade
   - SFX should not be crossfaded (immediate)

### Implementation Strategy

1. **Phase: RED (test-driven)**
   - Write tests for crossfade envelope logic in AudioMixer
   - Test that fade-in + fade-out creates smooth transition
   - Test Discord path with mocked Opus encoding
   - Verify timing and volume curves

2. **Phase: GREEN (implementation)**
   - Implement crossfade envelope in AudioMixer using volume interpolation
   - Track fade state (active fade start time, duration, direction)
   - Update volume on each mixer frame update (if pygame allows)
   - For Discord, implement volume modulation in Opus encoding pipeline

3. **Phase: REFACTOR (cleanup)**
   - Consider abstracting fade envelope into separate FadeEnvelope class
   - Add MixerSnapshot support for fade state visualization
   - Document fade behavior in docstrings
   - Benchmark: ensure crossfade doesn't cause audio glitches

4. **Phase: DELIVER (testing)**
   - Run full test suite (pytest)
   - Manual test in Discord: play music, trigger mood change, listen for smooth transition
   - Test with different crossfade durations (1000ms, 3000ms, 5000ms)
   - Verify SFX ducking still works during music crossfade

## Workflow Tracking

**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-19T22:01:45Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 | 2026-03-19T22:01:45Z | 22h 1m |
| red | 2026-03-19T22:01:45Z | - | - |

## Branch Setup

- **Branch:** feat/20-9-music-crossfade
- **Base:** develop
- **Status:** Not yet created

## Sm Assessment

Story 20-9 adds crossfade and fade-in/out to the music pipeline. AudioMixer already has a crossfade stub, MusicDirectorDecision has an unused transition field — the plumbing is partially there. Core work is implementing volume envelopes in the mixer and wiring fade support through the Discord voice adapter. Straightforward TDD story. Ready for RED phase.

## Delivery Findings

Agents record upstream observations discovered during their phase.

No upstream findings at setup.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.

No deviations recorded yet.