---
parent: context-epic-26.md
workflow: trivial
---

# Story 26-5: Low fantasy axes reference implementation

## Business Context

This story delivers the reference implementation that makes the axes system usable in practice. The data models and infrastructure (stories 26-1, 26-2, 26-3, 26-4) are the foundations; `axes.yaml` for the low_fantasy genre pack is the concrete proof that the system works and provides value to a player.

The low_fantasy pack already carries strong tonal assumptions: "gritty, low-magic world where survival is never guaranteed" hardcoded in `prompts.yaml`. These lines define what the world *is* (low-magic setting, sensory detail, living world rules) but conflate it with *how* it feels. A player could want the same low-magic taverns and sword-fights, but narrated in the comedic register of Discworld or the grimdark register of The First Law.

The `axes.yaml` file decouples setting from tone by defining three orthogonal axes:

1. **Gravity (genre-specific).** Epic grandeur vs street-level survival stakes. High gravity: "The world trembles at the edge of transformation. Ancient powers stir, and even small moments carry the weight of destiny." Low gravity: "Stakes are personal, not world-ending. Daggers in the dark, debts unpaid, a name whispered in the wrong tavern."

2. **Comedy (genre-universal).** Comedic vs serious narrative voice. Comedic: "The world is absurd and knows it. Lean into irony, understatement, and the comedy of competent people trapped in incompetent systems." Serious: "Every choice matters and the world doesn't care about your feelings. Moments of levity are earned—gallows humor from people who've seen too much."

3. **Outlook (genre-universal).** Hopeful vs cynical worldview. Hopeful: "Change is possible. NPCs have genuine hopes, secrets worth protecting, and the chance to become better." Cynical: "The world grinds on regardless. NPCs pursue self-interest; promises are broken; kindness rarely survives contact with reality."

Four named presets package common combinations:

- **Pratchett**: High comedy (0.9), low gravity (0.1), hopeful (0.8) — Discworld absurdism with found-family warmth
- **Abercrombie**: Low comedy (0.1), high gravity (0.9), cynical (0.1) — grimdark desperation and moral compromise
- **Tolkien**: High gravity (0.85), serious (0.2), hopeful (0.8) — epic grandeur tempered by nobility and hope
- **Leiber**: Mid gravity (0.5), high comedy (0.7), cynical (0.3) — sword-and-sorcery roguishness with earned humor

With these axes, a single low_fantasy genre pack can produce dramatically different play experiences. The operator doesn't duplicate 90% of the pack content; they simply dial the axes at session start or adjust mid-session with `/tone`.

## Technical Guardrails

**New file:** `genre_packs/low_fantasy/axes.yaml`

**Format and structure:**
- Top-level keys: `definitions`, `modifiers`, `presets`
- Must conform to the `AxisDefinition`, `AxisModifier`, and `AxisPreset` models from story 26-1
- GenrePackLoader validates that the file parses correctly and that modifiers and presets reference only defined axis IDs

**Axis definitions (3 required):**
- `gravity`: `poles: ["high", "low"]`, `default: 0.5`, `genre_specific: true`
- `comedy`: `poles: ["comedic", "serious"]`, `default: 0.7`, `genre_specific: false`
- `outlook`: `poles: ["hopeful", "cynical"]`, `default: 0.5`, `genre_specific: false`

**Modifier text per pole:**
- Each axis has a `modifiers` block with two keys matching the pole names
- Each modifier is ~50–100 words of natural language
- Targets all four agents (Narrator, Combat, NPC, WorldState)
- Use concrete, actionable guidance; avoid vague abstractions
- Example pattern: "X is Y. NPCs behave as Z. Describe moments with focus on W."

**Presets (4 required):**
- `pratchett`: `{gravity: 0.1, comedy: 0.9, outlook: 0.8}`
- `abercrombie`: `{gravity: 0.9, comedy: 0.1, outlook: 0.1}`
- `tolkien`: `{gravity: 0.85, comedy: 0.2, outlook: 0.8}`
- `leiber`: `{gravity: 0.5, comedy: 0.7, outlook: 0.3}`
- Each preset has a `name` and `description` field for player-facing UI

**No new code required.** The GenrePackLoader (26-1) already handles YAML parsing and validation. Operators load the pack, and the axes are immediately available at session start (story 26-2 initializes GameState with axis defaults, story 26-4 injects them into prompts).

## Scope Boundaries

**In scope:**
- axes.yaml content: definitions, modifiers, presets for low_fantasy
- Modifier prose for all three axes, both poles each (6 blocks ~50–100 words each)
- Preset definitions: names, descriptions, axis value mappings

**Out of scope:**
- Model code (AxisDefinition, AxisModifier, AxisPreset, AxisValue) — defined in 26-1
- Loader code (GenrePackLoader updates for axes.yaml) — in 26-1
- GameState integration (axis_values field, initialization from defaults, apply_patch support) — story 26-2
- Tone context composition (format_tone_context function, threshold interpolation) — story 26-3
- Orchestrator prompt injection ([TONE] section build and injection, per-turn [TONE UPDATE]) — story 26-4
- `/tone` command for mid-session axis adjustment — story 26-6

## AC Context

### AC-1: Low fantasy pack defines three axes with modifier text for both poles

**Given** the low_fantasy genre pack is loaded

**When** the orchestrator calls `genre_pack.axes.definitions` and `genre_pack.axes.modifiers`

**Then** the pack defines exactly three axes:
- `gravity` with poles `["high", "low"]`, `genre_specific: true`, `default: 0.5`
- `comedy` with poles `["comedic", "serious"]`, `genre_specific: false`, `default: 0.7`
- `outlook` with poles `["hopeful", "cynical"]`, `genre_specific: false`, `default: 0.5`

AND each axis has modifier text for both poles:
- Each modifier is ~50–100 words
- Modifier text is accessible via `modifiers[axis_id][pole_name]`
- No parsing errors from axes.yaml

---

### AC-2: Low fantasy pack includes four named presets with valid references

**Given** the low_fantasy genre pack is loaded

**When** the orchestrator calls `genre_pack.axes.presets`

**Then** the pack defines exactly four presets:
- `pratchett`: name "Pratchett", description (player-facing), values `{gravity: 0.1, comedy: 0.9, outlook: 0.8}`
- `abercrombie`: name "Abercrombie", description (player-facing), values `{gravity: 0.9, comedy: 0.1, outlook: 0.1}`
- `tolkien`: name "Tolkien", description (player-facing), values `{gravity: 0.85, comedy: 0.2, outlook: 0.8}`
- `leiber`: name "Leiber", description (player-facing), values `{gravity: 0.5, comedy: 0.7, outlook: 0.3}`

AND every axis_id referenced in preset values exists in the definitions (no dangling references)

---

### AC-3: Two sessions with different presets show perceptibly different narrator tone (playtest validation)

**Given** two test sessions are run with the low_fantasy pack:
- Session A: Pratchett preset selected at start (comedy high, gravity low, outlook hopeful)
- Session B: Abercrombie preset selected at start (comedy low, gravity high, outlook cynical)

**When** the same opening scenario is narrated in both sessions (e.g., "You enter a tavern where merchants are haggling")

**Then** the narrator's voice differs noticeably:
- Session A: Tavern scene includes absurdity, minor characters with quirky names/mannerisms, warm tone, found-family hints
- Session B: Tavern scene includes grit, tension, untrustworthy characters, moral ambiguity, survival focus

**How to verify:** Playtest by starting two games with different presets, play the opening sequence to the first NPC interaction, capture narrator output, and confirm tonal differences match the preset intent. This is manual validation — the test framework (26-1, 26-2, 26-3, 26-4) provides the technical assurance; this AC verifies the *content* produces the intended experience.
