---
parent: 18-context.md
workflow: tdd
---

# Story 18-9: Narrator transition prompt injection — film grammar in system prompt

## Business Context

The narrator currently treats every scene opening identically — there is no vocabulary for how one scene connects to the next. A tense confrontation ends, and the next scene begins with the same neutral prose as a walk across town. The PRD's core insight is that the narrator should think like a film director: a smash cut says something different than a dissolve, and that vocabulary communicates meaning to the player without extra words.

18-9 is the **foundation story** for the entire Epic 18 narrative experience system. It creates the injection mechanism that 18-5 (full cinematography vocabulary) and 18-6 (scene weight detection) both build on. Without this, transition types have nowhere to go in the prompt pipeline.

## Technical Guardrails

### Prompt Architecture (GamePromptComposer)

The narrator prompt is assembled by `GamePromptComposer._assemble_sections()` in `sidequest/prompt_composer.py` (line 491). Sections are registered in zone order:

| Zone | Purpose | Examples |
|------|---------|----------|
| PRIMACY | Identity, agency rules | system_preamble, agency_rules |
| EARLY | Genre tone, rules, guidelines | genre_tone, genre_rules, narrative_guidelines |
| VALLEY | Background reference (low attention) | lore, geography, active_tropes, topology |
| LATE | Per-turn state (high attention) | game_state, active_character, output_format |
| RECENCY | Final guardrails | before_you_respond |

**Transition injection belongs in LATE zone** — it is per-turn contextual state that needs high attention, not static genre configuration. This placement mirrors how `game_state` and `active_character` sections deliver per-turn context.

### Two Prompt Systems Coexist

1. **GamePromptComposer** (section-based, zone-ordered) — the target for this story
2. **Old `compose_narrator_prompt()`** in `narrator.py` (line 368) — deprecated, concatenation-based

**Do NOT modify the old path.** All new work targets GamePromptComposer exclusively.

### Genre Pack Structure

All five genre packs (`low_fantasy`, `mutant_wasteland`, `neon_dystopia`, `pulp_noir`, `elemental_harmony`) use `prompts.yaml` with keys: `narrator`, `combat`, `npc`, `world_state`. None currently have transition hints. This story adds a `transition_hints` key (or equivalent) to the genre pack schema.

### Existing Pacing Signals

`sidequest/game/tension.py` has `TensionTracker` with `drama_weight` and tension spikes, but this does **not** currently feed into narrator prompts. 18-9 creates the first explicit linkage between game-level pacing signals and narrator prose guidance.

### Key Files

| File | Role |
|------|------|
| `sidequest/prompt_composer.py` | GamePromptComposer._assemble_sections() — add transition section |
| `sidequest/agents/narrator.py` | NARRATOR_SYSTEM_PROMPT reference; do NOT modify old compose path |
| `genre_packs/*/prompts.yaml` | Add transition_hints per genre (all 5 packs) |
| `sidequest/game/tension.py` | TensionTracker — source for tension-based transition selection |
| `genre_packs/*/genre.yaml` | Genre pack model — may need schema update for transition_hints |

## Scope Boundaries

### In Scope

- Define a `TransitionType` enum (or Literal type) with values: `smash_cut`, `dissolve`, `match_cut`, `fade_to_black`, `cold_open`, `montage`, `none`
- Implement `compute_transition_type()` that examines scene context (tension delta, time skip, session start) and returns a TransitionType
- Register a new `PromptSection` (name: `transition_hint`, category: GENRE or STATE, zone: LATE) in GamePromptComposer._assemble_sections() for the narrator agent
- Format the section as `[TRANSITION: {type}]` with last scene summary and transition-specific instruction
- Add `transition_hints` to genre pack `prompts.yaml` for all 5 packs with genre-specific transition voice and examples
- Transition injection is **optional** — if no transition type is computed, the section is omitted and the narrator falls back to natural transitions

### Out of Scope

- Full transition vocabulary and selection refinement (18-5: Narrator Cinematography)
- Scene weight detection and fast travel gating (18-6)
- Audio/music sting triggers on transitions (future integration)
- Modifying the old `compose_narrator_prompt()` path in narrator.py
- Chase beat system or any action sequence handling (18-4)

## AC Context

### AC 1: Transition type computed from scene context and injected into prompt

**What must be true:** A function (likely on GamePromptComposer or a helper) examines available scene context — at minimum: previous scene tension level, current scene tension level, time elapsed between scenes, and whether this is a session start — and returns a TransitionType value.

**Selection logic (from PRD):**
- High tension → low tension = dissolve or fade
- Low tension → high tension = smash cut or cold open
- Large time skip = montage or fade to black
- Session start = cold open
- Default (no strong signal) = `none` (omit section)

**Test approach:** Unit test `compute_transition_type()` with explicit scene context fixtures: tension deltas, time skips, session starts. Verify correct transition type for each scenario.

### AC 2: Narrator respects injected transition type in opening narration

**What must be true:** When the transition section is present in the assembled prompt, the narrator's opening prose reflects the transition type. A smash cut begins mid-action with no bridging narration. A montage compresses time. A cold open starts in medias res.

**Test approach:** This is a prompt-engineering AC — verify the section content is correctly formatted and placed in the LATE zone. Integration testing (actual narrator output) is out of scope for unit tests but can be validated in playtesting.

### AC 3: Genre-specific transition voice

**What must be true:** Each genre pack's `prompts.yaml` includes transition examples in the genre's voice:
- **Pulp Noir:** Hard cuts, voice-over narration, "the city went dark" fades
- **Neon Dystopia:** Glitch cuts, data-stream dissolves, signal-loss fades
- **Low Fantasy:** Natural dissolves (rain/fog), campfire fades, dawn cold opens
- **Mutant Wasteland:** Static-burst cuts, radiation shimmer dissolves
- **Elemental Harmony:** Elemental transitions (fire→ember fade, water→flow dissolve)

**Test approach:** Validate all 5 genre packs have a `transition_hints` key with non-empty content. Validate the transition section content includes genre-specific examples when a genre pack is loaded.

### AC 4: Transition injection is optional — fallback to natural transitions

**What must be true:** When `compute_transition_type()` returns `none` (or the transition section would be empty), no transition section is registered. The narrator receives no transition guidance and uses its natural prose transitions.

**Test approach:** Unit test that `_assemble_sections()` for narrator does NOT include a transition_hint section when the computed type is `none`. Verify section count matches expected (no extra empty section).

## Assumptions

- GamePromptComposer is the active prompt path for narrator — the old `compose_narrator_prompt()` is not called in production flows
- TensionTracker's current tension level is accessible at prompt composition time (via GameState)
- Genre pack `prompts.yaml` schema can be extended without breaking existing loading (GenrePackLoader handles unknown keys gracefully)
- "Last scene summary" for the transition injection can be derived from the conversation history or a lightweight scene tracker — if no summary is available, the transition instruction works without it
- 18-5 will refine and expand the transition vocabulary; 18-9 establishes the mechanism with a minimal but functional set

## Key Files

| File | Role |
|------|------|
| `sidequest/prompt_composer.py:491` | `_assemble_sections()` — injection point for transition PromptSection |
| `sidequest/prompt_composer.py:433` | `compose_system_prompt()` — assembles sections into XML |
| `sidequest/game/tension.py` | TensionTracker — tension_level source for transition computation |
| `genre_packs/low_fantasy/prompts.yaml` | Reference genre pack for transition_hints addition |
| `sidequest/genre/models.py` | GenrePack Pydantic model — may need transition_hints field |
| `sidequest/genre/loader.py` | GenrePackLoader — verify it handles new prompts.yaml keys |
