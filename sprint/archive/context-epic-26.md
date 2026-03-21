# Epic 26: Genre Alignment Axes

## Overview

The Genre Alignment Axes epic adds configurable tone/style axes layered on top of genre packs. Operators select presets ("Pratchett mode", "Abercrombie mode") or dial individual axes (comedy, gravity, outlook) at session start and mid-session, producing dramatically different play experiences without duplicating genre pack content. The system injects a `[TONE]` section into all four agent prompts, composing naturally with the existing trope engine's tension modulation.

**Priority:** P2
**Repo:** sidequest
**Stories:** 6 (15 points)

| Story | Title | Points | Status | Workflow |
|-------|-------|--------|--------|----------|
| 26-1 | Axis definition data model and loader | 3 | backlog | tdd |
| 26-2 | Axis values in GameState | 2 | backlog | tdd |
| 26-3 | Tone context composition | 3 | backlog | tdd |
| 26-4 | Orchestrator tone injection | 3 | backlog | tdd |
| 26-5 | Low fantasy axes reference implementation | 2 | backlog | trivial |
| 26-6 | Operator tone command | 2 | backlog | tdd |

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **PRD: Genre Alignment Axes** (`docs/prd-genre-alignment-axes.md`) | All — problem statement, solution design, FRs, NFRs, story breakdown, success metrics |
| **Exploration: Genre Alignment Axes** (`docs/explorations/genre-alignment-axes.md`) | Proposed data model (Option A/B), prompt injection strategy, interpolation approach, interaction with existing systems |
| **Architecture** (`docs/architecture.md`) | Genre System (models.py, loader.py), Orchestrator prompt composition (compose_prompt), Agents section, Game State (state.py) |
| **Main PRD** (`docs/prd.md`) | Genre Agnosticism, Storytelling Engine, Genre Pack Templates |
| **SOUL.md** (`SOUL.md`) | Genre Truth, Cost Scales with Drama — axes must honor these principles |

## Background

### The Problem: Tone Locked in Prose

Genre packs define *what* the world is (low fantasy, sci-fi, cosmic horror) but not *how* it feels. The same low-fantasy setting could play as Discworld (comedic, warm, absurd) or as The First Law (brutal, cynical, grimdark). Currently, tone is hardcoded in the prose of `prompts.yaml` — "gritty, low-magic world where survival is never guaranteed" is baked into the `low_fantasy` pack. Changing tone requires duplicating an entire genre pack even when the setting, lore, rules, visuals, and audio are identical.

This creates two concrete problems:

1. **Genre pack sprawl.** Every tone variation becomes a separate pack to maintain. "Comedic low fantasy" and "grimdark low fantasy" share 90% of their content but live as separate directories.
2. **No runtime tone control.** Once a session starts, the tone is fixed. The operator cannot nudge the world toward gallows humor after a grim scene or dial up epic grandeur when the party reaches the ancient citadel.

### Existing Pattern: Trope Engine tension_level

The trope engine's `TropeDefinition.tension_level` (0.0–1.0) already modulates narrator tone at runtime via `_tension_guidance()` in `narrator.py`. This proves the pattern — a float value driving prompt text injection per-turn — but it's narrow: tension only, narrator only. Axes generalize this to multiple dimensions across all four agents.

### What This Epic Provides

Orthogonal tone axes defined per genre pack in `axes.yaml`. Each axis has two poles (e.g., comedic/serious), modifier text for each pole, and a float value (0.0–1.0) controlling interpolation. A threshold blend (< 0.35 = pole A, > 0.65 = pole B, middle = blend) produces deterministic, testable tone text that gets injected as a `[TONE]` section into all four agent prompts. Named presets provide quick setup. A `/tone` command enables mid-session adjustment.

## Technical Architecture

### Component Structure

```
sidequest/
├── genre/
│   ├── models.py          # AxisDefinition, AxisModifier, AxisPreset (NEW - 26-1)
│   ├── loader.py           # _FILE_MAP extension for axes.yaml (UPDATE - 26-1)
│   └── axes.py             # format_tone_context() (NEW - 26-3)
├── game/
│   └── state.py            # GameState.axis_values: list[AxisValue] (UPDATE - 26-2)
├── orchestrator.py         # [TONE] injection at init + [TONE UPDATE] per-turn (UPDATE - 26-4)
└── main.py                 # /tone command handler (UPDATE - 26-6)

genre_packs/
└── low_fantasy/
    └── axes.yaml           # NEW — 3 axes, 4 presets (26-5)
```

### Key Data Models (New)

**AxisDefinition**: `id: str`, `name: str`, `description: str`, `poles: list[str]` (exactly 2), `default: float` (0.0–1.0), `genre_specific: bool`

**AxisModifier**: Keyed by axis id, maps pole names to modifier text strings (~50-100 words each)

**AxisPreset**: `name: str`, `description: str`, `values: dict[str, float]` mapping axis ids to values

**AxisValue**: `axis_id: str`, `value: float` (0.0–1.0) — stored in GameState

### Data Flow

```
Genre Pack (YAML)                    Session Start
    │                                       │
    ├── axes.yaml ──> GenrePack.axes ─────>│ defaults or preset selection
    │     definitions                       │
    │     modifiers                         v
    │     presets                     GameState.axis_values
    │                                       │
    │                              ┌────────┴────────┐
    │                              v                  v
    │                     format_tone_context()  /tone command
    │                     (genre/axes.py)        (mid-session)
    │                         26-3                  26-6
    │                              │                  │
    │                              v                  v
    │                     [TONE] section        apply_patch()
    │                              │            updates axis_values
    │                              v                  │
    │                     Orchestrator ────────────────┘
    │                     inject into all 4 agents
    │                         26-4
    │                              │
    │                     ┌───┬────┴────┬────┐
    │                     v   v         v    v
    │                  Narrator Combat  NPC  WorldState
    │                  (tone-aware prompts for all agents)
```

### Prompt Injection Points

**At init (static):** `Orchestrator.__init__` (L330-355) already iterates agents and appends genre extensions via `compose_prompt()`. New step: build `[TONE]` section from axis values + modifiers, inject after `[GENRE CONTEXT]`.

**Per-turn (dynamic):** When `axis_values` change mid-session, include `[TONE UPDATE]` block in the next agent message — same pattern as `format_trope_context()` for `[ACTIVE TROPES]`. Agent system prompt doesn't change; per-turn context overrides.

### Interpolation Strategy

Threshold blend (deterministic, testable, zero-cost):
- Value < 0.35 → first pole modifier text only
- Value > 0.65 → second pole modifier text only
- 0.35–0.65 → both poles with "Balance between X and Y" framing

### Key Interfaces

**Genre pack loader (26-1):** `_FILE_MAP` gains an entry for `axes.yaml` as an *optional* file. Packs without it load unchanged (NFR-5 backward compatibility). Validator checks modifier keys match definition pole names and preset axis ids exist.

**GameState patch (26-2):** `apply_patch()` gains `axis_values` support. Patch format: `{"axis_values": [{"axis_id": "comedy", "value": 0.2}]}`. Partial updates — only specified axes change, others retain current values.

**Tone composition (26-3):** `format_tone_context(axis_values, axis_defs) -> str` in new `genre/axes.py` module. Follows `format_trope_context()` pattern exactly. Returns formatted `[TONE]` text block. Must stay under 400 tokens for 4 axes (NFR-1).

**Composition with tension (NFR-3):** Tension is *situational* (this scene is tense). Axes are *tonal* (this campaign is comedic). They layer: `[GENRE CONTEXT]` → `[TONE]` → `[ACTIVE TROPES]`. The LLM synthesizes all three naturally.

## Cross-Epic Dependencies

**Depends on:**
- Epic 17 (Inventory System) — soft dependency only. Axes and inventory are orthogonal, but both modify the orchestrator's prompt composition. Axes should not conflict with inventory context injection patterns.

**Depended on by:**
- Future genre packs — once axes infrastructure exists, new genre packs (cosmic horror, sci-fi) can define their own genre-specific axes (hard/soft sci-fi, mythic/mundane) using the same `axes.yaml` format.
- Audio axis coupling (explicitly deferred) — the thematic audio PRD notes axes and audio themes are orthogonal and can compose later without coupling now.
