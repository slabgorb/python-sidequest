# Epic 35: Genre Pack Config Wiring

## Overview

Epic 35 wires genre pack configuration fields that are loaded from YAML but never consulted by the game systems they're meant to configure. An Architect audit (2026-03-21) identified 7 fields in `genre/models.py` that are parsed into memory on startup and silently ignored. This epic connects them to their intended consumers.

**Priority:** P1
**Repo:** sidequest
**Stories:** 5 (9 points)

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **Wiring Gaps Audit** (`docs/wiring-gaps.md`) | "Genre Pack Config — Loaded But Never Consulted" table — all 7 fields with impact assessment and wiring targets |
| **ADR: Genre Pack Architecture** (`docs/adr-genre-pack-architecture.md`) | How genre packs are structured, loaded, and consumed — the intended design these fields should follow |
| **ADR: Dual-Track Tension Model** (`docs/adr-dual-track-tension-model.md`) | TensionTracker design — consumer for `encounter_base_tension` (story 35-1) |
| **ADR: Voice Pipeline Multi-Engine** (`docs/adr-voice-pipeline-dual-engine.md`) | Voice preset architecture — context for voice preset consolidation (story 35-3) |
| **PRD: Game Prompt Composer** (`docs/prd-game-prompt-composer.md`) | Prompt assembly pipeline — consumer for `custom_rules` (story 35-5) |

## Background

### Why This Epic Exists

Genre packs are SideQuest's primary configuration mechanism — swappable YAML directories that configure tone, rules, NPCs, character creation, audio, and voice for each game genre. The `GenrePackLoader` reads these YAML files into Pydantic models at session start.

However, several fields defined in these models were never connected to the systems they're meant to configure. The config is loaded, validated, and sits in memory — but the game systems that should read it use hardcoded values instead. This means:

1. **Genre pack authors set values that have no effect** — `encounter_base_tension` weights are ignored by the tension tracker, `hp_formula` is ignored by stat generation
2. **Genre packs are less customizable than intended** — combat feel, character power curves, and rule injection can't be tuned per-genre
3. **The code and config disagree** — the models imply these fields matter, but the game doesn't read them

### Current State

The genre pack system works well for fields that ARE wired: tone, lore, NPCs, character creation scenes, audio mood tracks, and creature voice presets all flow correctly from YAML → models → game systems. This epic handles the fields that fell through the cracks.

### Impact

The two highest-impact gaps affect combat feel:
- **`encounter_base_tension`** — the TensionTracker uses a hardcoded spike table instead of genre-specific base weights. A horror genre should start tense; a comedy genre should not.
- **`hp_formula`** — stat generation uses hardcoded math instead of genre-specific formulas. A gritty genre should produce fragile characters; a heroic genre should produce resilient ones.

## Technical Architecture

### Data Flow (Current vs Target)

**Current (broken):**
```
genre_pack.yaml → GenrePackLoader → RulesConfig model → (sits unused)
                                                          ↓
Game systems → hardcoded values
```

**Target (wired):**
```
genre_pack.yaml → GenrePackLoader → RulesConfig model → injected into consumers
                                                          ↓
TensionTracker ← encounter_base_tension
StatGenerator  ← hp_formula
PromptComposer ← custom_rules
VoiceAdapter   ← required_voice_models (validated at startup)
```

### Key Files

| File | Role | Stories |
|------|------|---------|
| `sidequest/genre/models.py` | Pydantic models defining the config fields | All |
| `sidequest/genre/loader.py` | Loads and validates genre pack YAML | 35-3, 35-4 |
| `sidequest/game/tension.py` | TensionTracker — consumer for `encounter_base_tension` | 35-1 |
| `sidequest/game/character.py` | Character stat generation — consumer for `hp_formula` | 35-2 |
| `sidequest/orchestrator.py` | Passes resolved config to agents — routes `custom_rules` | 35-5 |
| `sidequest/genre/config_resolver.py` | Pre-resolves config before agent injection | 35-5 |
| `sidequest/voice/protocol.py` | SynthesisEngine ABC — validates voice models | 35-4 |

### Voice Preset Consolidation (35-3)

Two voice preset systems exist:
- `GenrePack.voice_presets: VoicePresets` — top-level, loaded but **never read**
- `GenrePack.audio.creature_voice_presets: dict[str, CreatureVoicePreset]` — nested in AudioConfig, **fully wired** at `orchestrator.py:524-529`

Story 35-3 must pick one pattern and delete the other. The nested AudioConfig pattern is the one that works.

## Cross-Epic Dependencies

**Depends on:**
- Epic 27 (Game Prompt Composer) — completed. Provides the `GamePromptComposer` and `ConfigResolver` that story 35-5 will extend
- Epic 29 (Combat Pacing) — completed. Provides the `TensionTracker` that story 35-1 will modify

**Depended on by:**
- Epic 26 (Genre Axes) — future. Genre axes resolve tone/style values that flow through the same config pipeline. Clean wiring here makes axis integration straightforward.
