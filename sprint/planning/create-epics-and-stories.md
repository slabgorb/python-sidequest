---
stepsCompleted: ["step-01-extract", "step-02-epics", "step-03-stories", "step-04-validation", "step-05-import"]
inputDocuments:
  - sprint/planning/prd.md
  - docs/adr-thematic-audio-variations.md
---

# Thematic Audio Variations - Epic Breakdown

## Overview

This document provides the complete epic and story breakdown for Thematic Audio Variations, decomposing the requirements from the PRD and ADR into implementable stories.

## Requirements Inventory

### Functional Requirements

- FR1: The audio system can select tracks without repeating the same track within a configurable cooldown window (default: 3 tracks)
- FR2: The audio system can weight track selection by scene intensity (0.0–1.0), favoring ambient/sparse at low intensity and full/overture at high intensity
- FR3: The audio system can reset cooldown history when detected mood changes
- FR4: The audio system can prefer `resolution` type variations on the first track after a mood transition from combat
- FR5: Genre pack authors can define named theme families in `audio.yaml` with base prompt, mood assignment, and typed variations
- FR6: Genre pack authors can assign variation types (`full`, `ambient`, `sparse`, `tension_build`, `resolution`, `overture`) to each variation
- FR7: The audio system can resolve tracks from theme families when available, falling back to `mood_tracks` when themes are not defined
- FR8: Genre pack authors can use existing `mood_tracks` format without defining themes, retaining full backward compatibility
- FR9: The generation script can normalize all output tracks to a target loudness (default: -16 LUFS, EBU R128)
- FR10: The generation script can accept a `--loudnorm` flag (default on) to control normalization
- FR11: The Discord voice adapter can apply runtime loudness normalization as a safety net
- FR12: Genre pack authors can configure loudness target via `loudnorm_target_lufs` in mixer settings
- FR13: The generation script can generate variation families using prompt suffixes appended to a base prompt
- FR14: The generation script can accept a `--variations` flag to enable variation family generation
- FR15: The generation script can seed each variation deterministically from `hash(theme_name + variation_type)`
- FR16: The generation script can generate for a single mood via `--mood <name>`
- FR17: Genre pack authors can define which variation types their pack uses via a `variation_types` list
- FR18: The genre pack loader can validate all variation file paths exist at load time
- FR19: Genre pack authors can add or remove tracks by editing `audio.yaml` and files — no Python changes required
- FR20: Players can adjust per-channel volume (music, sfx, voice) via Discord slash command
- FR21: The system can persist volume settings per guild in session state

### Non-Functional Requirements

- NFR1: ThemeRotator track selection < 1ms (weighted random from small list, hot path)
- NFR2: Genre pack audio loading < 500ms at startup (path validation for all theme variations)
- NFR3: Build-time loudnorm < 10s per track (two-pass FFmpeg on 60s OGG)
- NFR4: Backward compatible with existing `audio.yaml` — packs without `themes` key work identically to today
- NFR5: ThemeRotator works with both theme families and flat `mood_tracks`
- NFR6: Full theme family genre pack (16 themes x 4 variations) adds no more than 200 MB

### Additional Requirements (from ADR)

- ThemeRotator class in `sidequest/audio/rotator.py` with cooldown-based shuffle
- `ThemeFamily` and `Variation` Pydantic models in `sidequest/genre/models.py`
- Extend `LibraryBackend._resolve_music()` to check themes before falling back to `mood_tracks`
- Add loudnorm filter to `DiscordVoiceAdapter._encode_opus()` FFmpeg pipeline
- Extend `generate_sidequest_tracks.py` with `--variations` flag
- Add `themes` key to `_FILE_MAP` in `loader.py`
- Error handling: background tasks wrap in try/except, failed audio logged as warning
- Each `_bg_*` method is self-contained with own error handling

### FR Coverage Map

| FR | Epic | Story | Description |
|----|------|-------|-------------|
| FR1 | Epic 1 | 1.1 | Cooldown-based track selection |
| FR2 | Epic 1 | 1.1 | Intensity-weighted selection |
| FR3 | Epic 1 | 1.1 | Mood change resets cooldown |
| FR4 | Epic 1 | 1.1 | Resolution trigger on combat exit |
| FR5 | Epic 2 | 2.1 | Theme family definition in audio.yaml |
| FR6 | Epic 2 | 2.1 | Variation type assignment |
| FR7 | Epic 3 | 3.1 | Theme family resolution with fallback |
| FR8 | Epic 1 | 1.1 | Backward compatibility with mood_tracks |
| FR9 | Epic 1 | 1.2 | Build-time loudnorm |
| FR10 | Epic 1 | 1.2 | --loudnorm flag |
| FR11 | Epic 3 | 3.2 | Runtime loudnorm safety net |
| FR12 | Epic 3 | 3.2 | Configurable loudnorm target |
| FR13 | Epic 2 | 2.2 | Variation family generation |
| FR14 | Epic 2 | 2.2 | --variations flag |
| FR15 | Epic 2 | 2.2 | Deterministic seeding |
| FR16 | Epic 2 | 2.2 | Single mood generation |
| FR17 | Epic 2 | 2.1 | Variation types list |
| FR18 | Epic 2 | 2.1 | Path validation at load time |
| FR19 | Epic 2 | 2.1 | No-code track management |
| FR20 | Epic 4 | 4.1 | /volume Discord command |
| FR21 | Epic 4 | 4.1 | Per-guild volume persistence |

## Epic List

### Epic 1: Anti-Repetition & Volume Consistency
After this epic, the operator can run a full session without hearing the same track twice or experiencing volume jumps. Music stays on. Works with existing mood_tracks — no new schema needed.
**FRs covered:** FR1, FR2, FR3, FR4, FR8, FR9, FR10
**NFRs covered:** NFR1, NFR3, NFR4, NFR5
**Priority:** P1 — Sunday deadline

### Epic 2: Theme Family Authoring
After this epic, genre pack authors can define named theme families with typed variations in audio.yaml and generate variation audio using prompt engineering. The generation-to-pack workflow is self-service.
**FRs covered:** FR5, FR6, FR13, FR14, FR15, FR16, FR17, FR18, FR19
**NFRs covered:** NFR2, NFR6
**Priority:** P2 — post-Sunday

### Epic 3: Theme-Aware Playback
After this epic, the audio system resolves tracks from theme families with intensity-weighted rotation. Full soundtrack experience — ambient in quiet scenes, full orchestral in combat, resolution after victory.
**FRs covered:** FR7, FR11, FR12
**NFRs covered:** NFR4
**Priority:** P2 — post-Sunday

### Epic 4: Player Audio Controls
After this epic, Discord players can adjust volume per channel without operator intervention.
**FRs covered:** FR20, FR21
**Priority:** P3 — future

## Epic 1: Anti-Repetition & Volume Consistency

After this epic, the operator can run a full session without hearing the same track twice or experiencing volume jumps. Music stays on. Works with existing mood_tracks — no new schema needed.

### Story 1.1: ThemeRotator with cooldown shuffle and intensity weighting

As an **operator**,
I want the audio system to never play the same track twice in a row and to match track energy to scene intensity,
So that music enhances immersion instead of breaking it.

**Acceptance Criteria:**

**Given** a mood with 3 available tracks and cooldown window of 3
**When** the system selects tracks consecutively for the same mood
**Then** no track repeats until all 3 have played

**Given** a scene with intensity 0.2 and tracks with types `ambient`, `sparse`, `full`
**When** the rotator selects a track
**Then** `ambient` and `sparse` types are weighted higher than `full`

**Given** a scene with intensity 0.9
**When** the rotator selects a track
**Then** `full`, `tension_build`, and `overture` types are weighted higher

**Given** mood changes from `combat` to `exploration`
**When** the rotator receives the new mood
**Then** cooldown history resets for the new mood

**Given** mood transitions from `combat` to any other mood
**When** the rotator selects the first post-combat track
**Then** `resolution` type is preferred if available

**Given** a genre pack with only flat `mood_tracks` (no `themes` key)
**When** the rotator processes track selection
**Then** it works with the flat track list, applying cooldown without requiring theme families

*FRs: FR1, FR2, FR3, FR4, FR8 | NFRs: NFR1, NFR4, NFR5*

### Story 1.2: Build-time volume normalization

As a **genre pack author**,
I want all generated tracks normalized to the same loudness level,
So that mood transitions don't cause jarring volume jumps.

**Acceptance Criteria:**

**Given** the generation script is run with `--loudnorm` (default on)
**When** track generation completes
**Then** each output track is normalized to -16 LUFS using two-pass EBU R128

**Given** the generation script is run with `--loudnorm false`
**When** track generation completes
**Then** no normalization is applied

**Given** the existing 16 low_fantasy tracks
**When** a standalone normalization pass is run
**Then** all tracks are re-normalized to -16 LUFS and volume variance is < 3 dB across the pack

**Given** a 60-second OGG track on M3 Max
**When** loudnorm is applied
**Then** processing completes in < 10 seconds

*FRs: FR9, FR10 | NFRs: NFR3*

## Epic 2: Theme Family Authoring

After this epic, genre pack authors can define named theme families with typed variations in audio.yaml and generate variation audio using prompt engineering. The generation-to-pack workflow is self-service.

### Story 2.1: Theme family data model and loader

As a **genre pack author**,
I want to define named theme families with typed variations in `audio.yaml`,
So that I can organize related tracks under a single musical identity.

**Acceptance Criteria:**

**Given** a `themes` block in `audio.yaml` with a theme named `wanderers_path`
**When** the genre pack loader reads the file
**Then** it creates a `ThemeFamily` object with name, base_prompt, mood, and list of `Variation` objects

**Given** a variation with type `ambient` and a valid path
**When** the loader validates the theme
**Then** it confirms the file exists at the specified path

**Given** a variation with a path that doesn't exist on disk
**When** the loader validates the theme
**Then** it raises a validation error at load time

**Given** an `audio.yaml` with no `themes` key
**When** the loader reads the file
**Then** it loads successfully using only `mood_tracks` (backward compatible)

**Given** a `variation_types` list in `audio.yaml`
**When** the loader reads the file
**Then** the available variation types are stored on the AudioConfig

*FRs: FR5, FR6, FR17, FR18, FR19 | NFRs: NFR2, NFR4*

### Story 2.2: Variation generation in ACE-Step

As a **genre pack author**,
I want to generate variation families from a single base prompt using the generation script,
So that I can create themed audio content efficiently.

**Acceptance Criteria:**

**Given** a mood prompt "medieval fantasy, orchestral, ambient, lute, flute, gentle"
**When** the script is run with `--variations --mood exploration`
**Then** it generates tracks for each variation type using the base prompt + type-specific suffix

**Given** the `--variations` flag is set
**When** generating an `ambient` variation
**Then** the prompt suffix includes "ambient, reverb, pads, stripped, minimal, atmospheric, slow"

**Given** a theme name `wanderers_path` and variation type `ambient`
**When** the script seeds the generation
**Then** the seed is deterministic from `hash("wanderers_path" + "ambient")` and reproducible across runs

**Given** the `--variations` flag is NOT set
**When** the script runs
**Then** it generates tracks using the existing single-track-per-mood behavior

**Given** `--loudnorm` is on (default) and `--variations` is set
**When** generation completes
**Then** all variation files are loudnorm-normalized before output

*FRs: FR13, FR14, FR15, FR16 | NFRs: NFR3, NFR6*

## Epic 3: Theme-Aware Playback

After this epic, the audio system resolves tracks from theme families with intensity-weighted rotation. Full soundtrack experience — ambient in quiet scenes, full orchestral in combat, resolution after victory.

### Story 3.1: LibraryBackend theme resolution

As an **operator**,
I want the audio system to play from theme families when available, falling back to flat track lists when not,
So that the richer soundtrack plays automatically without configuration changes.

**Acceptance Criteria:**

**Given** a mood with themes defined and `mood_tracks` also defined
**When** LibraryBackend resolves a music cue
**Then** it checks themes first and delegates to ThemeRotator for selection

**Given** a mood with no themes defined but `mood_tracks` present
**When** LibraryBackend resolves a music cue
**Then** it falls back to `mood_tracks` and still uses ThemeRotator for anti-repetition

**Given** a mood with neither themes nor mood_tracks
**When** LibraryBackend resolves a music cue
**Then** it returns None (graceful degradation)

*FRs: FR7 | NFRs: NFR4, NFR5*

### Story 3.2: Runtime loudnorm and configurable target

As an **operator**,
I want a runtime loudness safety net in Discord voice output and a configurable normalization target per genre pack,
So that even un-normalized tracks play at consistent volume.

**Acceptance Criteria:**

**Given** the Discord voice adapter encoding audio to Opus
**When** `_encode_opus()` runs
**Then** the FFmpeg pipeline includes `-af loudnorm=I=-16:TP=-1.5`

**Given** a genre pack with `loudnorm_target_lufs: -14` in mixer settings
**When** the runtime loudnorm filter is applied
**Then** it uses -14 LUFS instead of the default -16

**Given** a genre pack with no `loudnorm_target_lufs` configured
**When** the runtime loudnorm filter is applied
**Then** it uses the default -16 LUFS

*FRs: FR11, FR12*

## Epic 4: Player Audio Controls

After this epic, Discord players can adjust volume per channel without operator intervention.

### Story 4.1: Discord /volume command with guild persistence

As a **Discord player**,
I want to adjust music, sfx, and voice volume with a slash command,
So that audio levels are comfortable without bothering the operator.

**Acceptance Criteria:**

**Given** a player in a Discord guild
**When** they run `/volume music 50`
**Then** the music channel volume is set to 0.5 on the AudioMixer

**Given** a player runs `/volume` with no arguments
**When** the command executes
**Then** it displays current volume levels for all channels (music, sfx, voice)

**Given** a player sets `/volume sfx 30` in guild A
**When** a new session starts in guild A
**Then** the sfx volume is restored to 0.3 from persisted session state

**Given** a player provides an invalid value (e.g., `/volume music 200`)
**When** the command executes
**Then** it returns an error message indicating the valid range (0-100)

*FRs: FR20, FR21*
