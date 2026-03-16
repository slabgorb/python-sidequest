# Story 8-16: TUI integration: AudioStatus widget in game layout

## Epic Context: Interactive Playtesting & UX Review (Epic 8)

Epic 8 is an end-to-end playtesting and UX review system. The epic uses ReAct loop agents to play through the sidequest game and evaluate functional and visual quality.

Story 8-16 is part of the TUI integration phase — wiring game agents and components together in the Textual TUI application.

## Story Goal

Wire the AudioStatus widget into the game layout so it displays real-time audio playback state during gameplay.

**Dependency:** Story 8-12 (TUI game loop in SidequestApp) must be completed first.

## Implementation Context

### Audio Pipeline (Epic 5 - Completed)

Epic 5 built the complete audio pipeline:

- **AudioInterpreter** (sidequest/audio/interpreter.py) — Analyzes narrative for tone/mood, requests music generation
- **AudioQueue** (sidequest/audio/queue.py) — Tracks queued audio and current track
- **LibraryBackend** (sidequest/audio/library.py) — Loads and caches audio files
- **AudioMixer** (sidequest/audio/mixer.py) — Plays audio, manages volume, mood-based control
- **AudioStatus** widget (sidequest/ui/widgets/audio_status.py) — TUI display component

### Current Gaps

Three specific gaps prevent end-to-end audio functionality:

1. **AudioMixer snapshot() missing** — The widget needs to read mixer state (currently playing track, volume, mood) but AudioMixer has no `snapshot()` method. The widget calls `audio_snapshot()` on the orchestrator, which should return a MixerSnapshot.

2. **Game loop never updates AudioStatus** — The game loop (`_handle_command()` in sidequest/ui/app.py) calls the orchestrator but never tells the AudioStatus widget about new state. The widget needs to be updated whenever the orchestrator processes a turn.

3. **Audio files are 0-byte placeholders** — The genre pack audio files (genre_packs/low_fantasy/audio/**/*.ogg) are empty placeholders. pygame.mixer will fail when trying to play them. They need to be replaced with real CC0 licensed samples.

## Files to Modify

1. **sidequest/audio/mixer.py** — Add `snapshot()` method to AudioMixer class
2. **sidequest/audio/queue.py** — Track `current_mood` in AudioQueue so orchestrator can access it
3. **sidequest/orchestrator.py** — Add `audio_snapshot()` method to export mixer state
4. **sidequest/ui/app.py** — Wire game loop to call `update_audio_status()` on the widget after each turn
5. **genre_packs/low_fantasy/audio/**/*.ogg** — Replace 0-byte placeholders with real CC0 samples
6. **tests/test_audio_mixer.py** — Add test for `snapshot()` method
7. **tests/test_audio_queue.py** — Add test for `current_mood` tracking
8. **tests/test_orchestrator_audio_hookup.py** — Add test for full audio pipeline hookup

## Implementation Plan

### Phase 1: TDD Test-First Development

1. Write test for AudioMixer.snapshot() in tests/test_audio_mixer.py
2. Write test for AudioQueue.current_mood tracking in tests/test_audio_queue.py
3. Write test for full orchestrator audio hookup in tests/test_orchestrator_audio_hookup.py
4. Run tests to confirm they fail (red phase)

### Phase 2: Implementation

1. Implement AudioMixer.snapshot() — Return MixerSnapshot with current track, volume, mood
2. Track current_mood in AudioQueue — Update when queue processes mood changes
3. Implement Orchestrator.audio_snapshot() — Call mixer.snapshot() and return to caller
4. Wire game loop — Update AudioStatus widget in _handle_command() after orchestrator call
5. Replace audio files — Download CC0 samples and place in genre_packs/low_fantasy/audio/

### Phase 3: Integration Testing

1. Run full test suite to verify all changes work together
2. Manual playtest — Start game, verify AudioStatus widget displays correctly
3. Verify audio plays when mood changes occur

## Reference: AudioStatus Widget

The AudioStatus widget is already implemented (5-12) and expects:

```python
audio_snapshot: MixerSnapshot = orchestrator.audio_snapshot()

# MixerSnapshot structure:
class MixerSnapshot(BaseModel):
    is_playing: bool
    current_track: str | None
    volume: float  # 0.0-1.0
    mood: str | None
    position_seconds: float
    duration_seconds: float | None
```

The widget calls this method and renders the state in a compact panel.

## Workflow: TDD

This story uses TDD workflow:
- Write tests first (red)
- Implement to pass tests (green)
- Refactor if needed (refactor)
- Code review before merge

## Success Criteria

- All tests pass (existing + new)
- AudioStatus widget displays real-time state during gameplay
- Audio files play without errors
- Game loop correctly updates widget after each turn
- No regressions in existing functionality
