---
stepsCompleted: ["step-01-init", "step-02-discovery", "step-03-success", "step-04-journeys", "step-05-domain", "step-06-innovation", "step-07-project-type", "step-08-scoping", "step-09-functional", "step-10-nonfunctional", "step-11-polish", "step-12-complete"]
inputDocuments:
  - docs/prd.md
  - docs/architecture.md
  - docs/genre-pack-audio.md
  - docs/adr-background-first-pipeline.md
  - docs/adr-thematic-audio-variations.md
  - docs/explorations/genre-alignment-axes.md
  - docs/prd-thematic-audio-variations.md
documentCounts:
  briefs: 0
  research: 0
  projectDocs: 7
workflowType: 'prd'
classification:
  projectType: cli_tool
  domain: gaming
  complexity: medium
  projectContext: brownfield
---

# Product Requirements Document — Thematic Audio Variations

**Author:** Keith Avery
**Date:** 2026-03-19
**Status:** Draft
**Project:** SideQuest (brownfield — audio subsystem enhancement)

## Executive Summary

SideQuest's audio pipeline works — mood detection, playback, crossfade, ducking — but the content it plays is too thin and too random. With 2-3 tracks per mood (`sorrow` has one), `random.choice()` with no memory, and no volume normalization, players hear the same track twice within minutes. The exploration mood — the most common — has 3 tracks for potentially 60+ minutes of play. Music repetition is the #2 immersion breaker after response latency. If not fixed, music gets turned off entirely for the Sunday playthrough.

**Differentiator:** Theme families — named musical identities with pre-generated variation types (full, ambient, sparse, tension_build, resolution, overture) — replace flat track lists. A ThemeRotator with cooldown shuffle and intensity weighting selects variations that match dramatic weight automatically. The audio system behaves like a soundtrack, not a jukebox.

**Target user:** Solo operator running a SideQuest session over Discord for friends. Passively, the Discord players who hear the audio. Separately, the genre pack author who generates and curates tracks.

## Success Criteria

### User Success

- No same-track repeats within a 20-minute window during a 2-hour session
- Music stays on for the full session — operator never reaches for mute
- No player comments about repetitive music
- Seamless volume between tracks — no jarring jumps on mood transitions

### Business Success

- Sunday playthrough completes with music on (binary pass/fail)
- Genre pack authors add themes without code changes — `audio.yaml` is the interface
- Generation pipeline is self-service: generate, listen, curate, drop into pack

### Technical Success

- Backward compatible — existing `mood_tracks` format works unchanged
- All tracks normalized to -16 LUFS (EBU R128), < 3 dB variance within a pack
- No runtime cost — all variation content pre-generated, only new runtime work is weighted shuffle

### Measurable Outcomes

| Metric | Target | Measurement |
|--------|--------|-------------|
| Same-track repeat window | >= 20 min | ThemeRotator cooldown guarantees; session observation |
| Volume consistency | < 3 dB variance | FFmpeg loudness analysis on pack tracks |
| Sunday session music uptime | 100% (never muted) | Operator observation |
| Genre pack audio-only change | 0 Python files touched | Schema validation test |
| Generation-to-pack time | < 2 hours for full pack | Manual timing |

## Product Scope

### MVP — Phase 1 (7 points, Sunday deadline)

| Story | Points | What It Does |
|-------|--------|--------------|
| ThemeRotator + anti-repetition | 5 | Cooldown shuffle with intensity weighting. Works with existing `mood_tracks`. No new schema. |
| Build-time loudnorm | 2 | FFmpeg EBU R128 normalization. Re-normalize existing low_fantasy tracks. |

MVP requires zero new audio tracks. The existing 16 tracks with cooldown shuffle are dramatically better than `random.choice()`.

### Growth — Phase 2 (17 points, post-Sunday)

| Story | Points | Depends On |
|-------|--------|------------|
| Theme family data model | 3 | — |
| Variation generation in ACE-Step | 3 | Data model |
| Low fantasy theme families | 5 | Data model, generation script |
| LibraryBackend theme resolution | 3 | Data model, ThemeRotator |
| Runtime loudnorm safety net | 1 | — |
| /volume Discord command | 2 | — |

### Vision — Future

- Genre alignment axes composing with audio themes (tone axis affects variation selection)
- Per-location theme overrides (the tavern always plays its own theme family)
- Dynamic intensity tracking across turns (rising action builds tension_build → overture → full)

### Dependency Chain

```
MVP:  [1: ThemeRotator] ──────────────────────────────┐
      [2: Build-time loudnorm]                         │
                                                       ▼
Growth: [3: Theme family model] → [4: ACE-Step gen] → [5: Low fantasy themes]
              │
              └──────────────────→ [6: Backend resolution]
        [7: Runtime loudnorm]  (independent)
        [8: /volume command]   (independent)
```

### Risk Mitigation

| Risk | Mitigation |
|------|------------|
| ACE-Step prompt suffixes don't produce coherent families | ThemeRotator works with flat `mood_tracks` — MVP value is independent |
| Not enough time to generate/curate before Sunday | MVP needs zero new tracks |
| Solo developer | MVP is 7 points, two stories, no external dependencies |

## User Journeys

### Journey 1: The Operator — Sunday Session (Success Path)

Keith launches SideQuest. The party enters a ruined keep — AudioInterpreter detects `tension` mood. A low, brooding track fades in. Ten minutes later, another tension cue triggers a *different* variation — same mood, different arrangement. Keith doesn't notice the transition consciously. That's success.

Combat erupts. Mood shifts to `combat`, intensity 0.8. The rotator picks a `full` arrangement — drums, brass, urgent tempo. When combat resolves, the rotator selects a `resolution` variation — triumphant wind-down before settling into exploration. Two hours later, the session ends. Keith never reached for the mute.

**Pain points solved:** Repetitive tracks breaking immersion. Volume jumps on mood transitions. The "should I just turn this off?" moment.

### Journey 2: The Operator — Bad Track (Edge Case)

Mid-session, a generated track plays that doesn't land. With ThemeRotator's cooldown, it won't repeat for at least 3 more tracks. Post-session, Keith deletes the offending OGG. Next session, it's gone — no code changes, no config edits.

**Pain points solved:** Bad tracks recurring. Requiring code changes to fix audio issues.

### Journey 3: The Genre Pack Author — Build Night

Keith runs `generate_sidequest_tracks.py --variations --mood exploration`. ACE-Step produces 15 files in ~12 minutes. Loudnorm runs automatically. He previews each OGG in QuickTime, keeps 3, deletes 12. Drops survivors into the genre pack, edits `audio.yaml`, runs a test session. Done.

**Pain points solved:** Volume mismatches from different generation runs. Needing developer involvement for audio changes.

### Journey → Capability Traceability

| Journey | Capabilities Required |
|---------|----------------------|
| Sunday Session | FR1-4 (rotation), FR9 (loudnorm) |
| Bad Track | FR1 (cooldown), FR3 (mood reset), FR19 (no-code removal) |
| Build Night | FR5-6 (theme schema), FR9-10 (loudnorm), FR13-16 (generation), FR17-19 (config) |

## Innovation & Novel Patterns

1. **Prompt-engineered variation families.** Same ACE-Step base prompt with style suffixes produces genuinely different arrangements sharing a musical identity — not DSP-mangled copies of the same audio.

2. **Intensity-weighted rotation.** ThemeRotator uses AudioInterpreter's existing `intensity` field to match variation type to dramatic weight. SOUL.md's "Cost Scales with Drama" expressed as an algorithm.

3. **Resolution triggers on mood transitions.** Detecting combat end and selecting a `resolution` variation creates emergent narrative pacing — the music tells the story of "we won" without scripting.

**Validation:** Sunday playthrough. If music feels like it's responding to the story, the innovation works.

**Fallback:** If variation families don't cohere, flat `mood_tracks` with more tracks and cooldown shuffle. ThemeRotator works either way.

## Functional Requirements

### Track Selection & Anti-Repetition

- **FR1:** The audio system can select tracks without repeating the same track within a configurable cooldown window (default: 3 tracks)
- **FR2:** The audio system can weight track selection by scene intensity (0.0–1.0), favoring ambient/sparse at low intensity and full/overture at high intensity
- **FR3:** The audio system can reset cooldown history when detected mood changes
- **FR4:** The audio system can prefer `resolution` type variations on the first track after a mood transition from combat

### Theme Families

- **FR5:** Genre pack authors can define named theme families in `audio.yaml` with base prompt, mood assignment, and typed variations
- **FR6:** Genre pack authors can assign variation types (`full`, `ambient`, `sparse`, `tension_build`, `resolution`, `overture`) to each variation
- **FR7:** The audio system can resolve tracks from theme families when available, falling back to `mood_tracks` when themes are not defined
- **FR8:** Genre pack authors can use existing `mood_tracks` format without defining themes, retaining full backward compatibility

### Volume Normalization

- **FR9:** The generation script can normalize all output tracks to a target loudness (default: -16 LUFS, EBU R128)
- **FR10:** The generation script can accept a `--loudnorm` flag (default on) to control normalization
- **FR11:** The Discord voice adapter can apply runtime loudness normalization as a safety net
- **FR12:** Genre pack authors can configure loudness target via `loudnorm_target_lufs` in mixer settings

### Audio Generation

- **FR13:** The generation script can generate variation families using prompt suffixes appended to a base prompt
- **FR14:** The generation script can accept a `--variations` flag to enable variation family generation
- **FR15:** The generation script can seed each variation deterministically from `hash(theme_name + variation_type)`
- **FR16:** The generation script can generate for a single mood via `--mood <name>`

### Genre Pack Configuration

- **FR17:** Genre pack authors can define which variation types their pack uses via a `variation_types` list
- **FR18:** The genre pack loader can validate all variation file paths exist at load time
- **FR19:** Genre pack authors can add or remove tracks by editing `audio.yaml` and files — no Python changes required

### Player Controls

- **FR20:** Players can adjust per-channel volume (music, sfx, voice) via Discord slash command
- **FR21:** The system can persist volume settings per guild in session state

## Non-Functional Requirements

### Performance

- **NFR1:** ThemeRotator track selection < 1ms (weighted random from small list, hot path)
- **NFR2:** Genre pack audio loading < 500ms at startup (path validation for all theme variations)
- **NFR3:** Build-time loudnorm < 10s per track (two-pass FFmpeg on 60s OGG)

### Compatibility

- **NFR4:** Backward compatible with existing `audio.yaml` — packs without `themes` key work identically to today
- **NFR5:** ThemeRotator works with both theme families and flat `mood_tracks`

### Storage

- **NFR6:** Full theme family genre pack (16 themes x 4 variations) adds no more than 200 MB (OGG quality 4, 60s tracks, ~1-3 MB each)

## Generation Script Interface

The generation script (`generate_sidequest_tracks.py`) gains:
- `--variations` — generate all variation types per mood using prompt suffix table
- `--loudnorm` (default on) — two-pass EBU R128 normalization post-processing
- `--mood <name>` — generate for a single mood (already exists)

Generation-to-pack pipeline (fully scriptable, no interactive steps):
1. Run `generate_sidequest_tracks.py` with flags
2. Curate output in Finder / media player (manual, human judgment)
3. Move survivors into genre pack `audio/music/` directory
4. Edit `audio.yaml` to reference new files
5. Run game to verify
