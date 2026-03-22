# ADR: LibraryBackend — Selection/Playback Separation

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)

## Context

The audio pipeline has two distinct responsibilities: choosing which track to play (selection) and actually playing it (playback). These have different concerns — selection needs narrative context, mood analysis, and anti-repetition logic; playback needs audio format handling, crossfading, and volume management.

Early implementations mixed these concerns in a single AudioMixer class. This made it impossible to test track selection without playing audio, and impossible to swap playback targets (local speakers vs Discord voice) without reimplementing selection logic.

## Decision

**`LibraryBackend` handles selection only — it resolves `AudioCue` objects to file paths via `AudioResult`. It is "the DJ, not the radio." `AudioMixer` handles playback only — it receives paths and plays them.**

### Architecture

```
MusicDirector (LLM mood analysis)
  → AudioCue { mood, intensity }
    → LibraryBackend (track selection)
      → ThemeRotator (cooldown, intensity weighting, mood transitions)
      → AudioResult { path, metadata }
        → AudioMixer (playback: crossfade, ducking, volume)
```

### Theme Families

LibraryBackend supports genre-pack-configurable theme families — a mood can map to multiple thematic variations:

```yaml
theme_families:
  combat:
    - combat_drums
    - combat_strings
    - combat_choir
```

ThemeRotator selects among family members with cooldown tracking and intensity weighting, preventing the same combat track from playing twice in a row.

### SFX vs Music Selection

| Type | Selection Strategy | Why Different |
|------|-------------------|--------------|
| Music | ThemeRotator (weighted, cooldown-tracked) | Repetition is noticeable over long scenes |
| SFX | `random.choice()` | Short, one-shot — repetition less noticeable |

This inconsistency is intentional. SFX plays for <2s and are rarely repeated back-to-back. Music loops for minutes. The complexity of ThemeRotator is warranted for music but over-engineering for SFX.

## Implementation

- `sidequest/audio/library_backend.py` — `LibraryBackend` class
- `sidequest/audio/rotator.py` — `ThemeRotator` class
