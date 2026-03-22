---
parent: context-epic-35.md
workflow: trivial
---

# Story 35-3: Consolidate voice_presets — remove redundant top-level field

## Business Context

Two voice preset systems exist in the genre pack models:
- `GenrePack.voice_presets: VoicePresets` — top-level field, loaded from YAML, **never read by any code**
- `GenrePack.audio.creature_voice_presets: dict[str, CreatureVoicePreset]` — nested in AudioConfig, **fully wired** at `orchestrator.py:524-529`

Having two systems creates confusion for genre pack authors and risks future code wiring to the wrong one. This story picks the working pattern and removes the dead one.

## Technical Guardrails

- **Delete:** The top-level `voice_presets` field from `GenrePack` in `genre/models.py`, and the `VoicePresets` model if it's only used there
- **Keep:** `AudioConfig.creature_voice_presets` — this is the wired, working system
- **Check:** Genre pack YAML files for any `voice_presets:` top-level keys that would become dead config after removal
- **Check:** Tests that reference `voice_presets` or `VoicePresets` — update or remove
- **Do NOT** change how `creature_voice_presets` works — it's already correct

## Scope Boundaries

**In scope:**
- Remove `GenrePack.voice_presets` field and `VoicePresets` model
- Remove/update any `voice_presets:` keys in genre pack YAML files
- Update tests that reference the removed field
- Remove `AudioConfig.get_voice_preset()` method (zero call sites)

**Out of scope:**
- Changing how `creature_voice_presets` works
- Adding new voice preset features

## AC Context

1. **Dead field removed:** `GenrePack` model no longer has a `voice_presets` attribute. Importing or accessing it raises `AttributeError`.

2. **Working system untouched:** `AudioConfig.creature_voice_presets` continues to work exactly as before. The orchestrator voice preset wiring at lines 524-529 is unchanged.

3. **No genre pack breakage:** Genre packs that had `voice_presets:` in their YAML either have the key removed or it's ignored without error (Pydantic `extra = "ignore"` or similar).
