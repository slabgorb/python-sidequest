---
parent: 18-context.md
workflow: tdd
---

# Story 18-5: Narrator cinematography — scene transitions as film grammar (smash cut, dissolve, montage)

## Business Context

The narrator currently uses uniform prose transitions between scenes. Every scene opens the same way regardless of narrative context — there's no cinematic vocabulary for how scenes connect. The PRD's design lineage draws from Hitchcock ("drama is life with the dull bits cut out") and film grammar (transitions communicate meaning).

18-5 is the **capstone** of the P1 narrative trio. Where 18-9 established the injection mechanism and 18-6 established scene weight gating, 18-5 delivers the **full transition vocabulary** — the narrator becomes a film editor who selects transitions based on context, not a novelist who bridges every scene with prose.

**Depends on 18-9** (transition injection mechanism) and **18-6** (scene weight detection). The transition type selection logic in 18-9 is minimal; 18-5 refines it into the complete selection matrix from the PRD.

## Technical Guardrails

### Transition Vocabulary (from PRD)

| Transition | When To Use | Signal |
|-----------|-------------|--------|
| **Smash Cut** | Scene ends abruptly, next begins mid-action | Low→high tension delta |
| **Dissolve** | Scenes share a sensory thread, one bleeds into next | High→low tension with sensory echo |
| **Match Cut** | Visual/thematic echo connects two scenes | Shared element between scenes |
| **Fade to Black** | Finality, rest, passage of time, chapter break | Large time skip, session end |
| **Cold Open** | Session starts in medias res | Session start flag |
| **Montage** | Compress time, multiple scenes in summary | Multi-day time skip |

### Selection Matrix (extends 18-9's minimal logic)

The full selection matrix considers:
1. **Tension delta** — difference between previous and current scene tension
2. **Time skip magnitude** — minutes, hours, days between scenes
3. **Sensory echoes** — shared environmental elements (rain→rain, fire→fire)
4. **Session boundaries** — first scene of session = cold open candidate
5. **Scene weight** (from 18-6) — fast travel = no transition; brief scene = cut; full scene = selected transition

### Architectural Constraints

- All transition logic builds on 18-9's `TransitionType` enum and `compute_transition_type()` function
- All prompt injection uses 18-9's PromptSection mechanism (LATE zone)
- Genre-specific transition voices (added in 18-9) may need expansion — more examples per type
- The narrator is **guided, not constrained** — the transition hint is a suggestion, not a rigid format

### Key Files

| File | Role |
|------|------|
| `sidequest/prompt_composer.py` | GamePromptComposer — extend transition computation |
| Genre pack `prompts.yaml` (all 5) | Expand transition_hints with full vocabulary examples |
| `sidequest/game/tension.py` | TensionTracker — tension delta computation |
| `sidequest/game/state.py` | GameState — session start flag, time tracking |
| Tests from 18-9 | Extend with full vocabulary test cases |

## Scope Boundaries

### In Scope

- Expand `compute_transition_type()` to the full selection matrix (tension delta, time skip, sensory echo, session boundary)
- Add all 6 transition types to the vocabulary with distinct prompt instructions per type
- Expand genre pack `transition_hints` with richer examples for each transition type across all 5 packs
- Add "last scene summary" extraction — a 1-2 sentence summary of the previous scene for the transition instruction block
- Integrate with scene weight (18-6): fast travel suppresses transitions; full scenes get the computed type
- Session start detection: first narrator invocation of a session = cold open candidate

### Out of Scope

- Sensory echo detection (matching environmental elements between scenes) — complex NLP, defer to refinement
- Match cut detection (requires understanding visual/thematic parallels) — defer to refinement
- Audio/music sting triggers on transitions (future audio pipeline integration)
- Chase beat system or action sequence handling (18-4)
- Player-initiated world building (18-3)

## AC Context

### AC 1: Narrator uses at least 3 different transition types per session

**What must be true:** Over the course of a typical session (10-15 narrator invocations), the transition computation selects at least 3 distinct TransitionType values. This requires the selection logic to be sensitive enough to scene context variation, not just defaulting to one type.

**Test approach:** Simulate a session sequence with varied scene contexts (tension changes, time skips, session start). Assert >= 3 unique TransitionType values across the sequence.

### AC 2: Smash cuts land mid-action with no bridging narration

**What must be true:** When TransitionType is `smash_cut`, the prompt instruction explicitly tells the narrator: "Begin mid-action. No bridging narration. No 'meanwhile' or 'later that day.' The reader is already there."

**Test approach:** Unit test the prompt section content for smash_cut. Verify instruction text contains the mid-action directive.

### AC 3: Montages compress multi-day stretches into 2-3 sentences

**What must be true:** When TransitionType is `montage`, the prompt instruction tells the narrator to compress the time period into 2-3 evocative sentences. "Three days. Four bars. Six dead ends."

**Test approach:** Unit test the prompt section content for montage. Verify instruction includes compression directive and sentence target.

### AC 4: Cold opens start sessions in medias res

**What must be true:** When a session starts (first narrator invocation), if the previous session ended with unresolved tension or a cliffhanger, the transition type is `cold_open`. The instruction tells the narrator: "Start in the middle of something. Context comes later."

**Test approach:** Unit test `compute_transition_type()` with session_start=True and unresolved tension. Verify cold_open is selected.

### AC 5: No "you walk for a while" transitions — every transition communicates meaning

**What must be true:** The `none` / fallback transition type (from 18-9) is used when scene weight is low enough for fast travel. There is no "neutral bridge" transition. Either the transition communicates meaning (smash cut, dissolve, montage, etc.) or it's skipped entirely.

**Test approach:** Verify that `compute_transition_type()` never returns a "neutral" or "bridge" type. The return values are either a specific cinematic type or `none` (which means no transition section is injected).

## Assumptions

- 18-9 is merged: TransitionType enum, compute_transition_type(), PromptSection registration, and genre pack transition_hints all exist
- 18-6 is merged: scene weight computation is available and feeds into transition decisions
- "Last scene summary" can be derived from conversation history — the orchestrator or a lightweight summarizer extracts 1-2 sentences from the previous narrator response
- Session start detection is available via a flag on GameState or the orchestrator (e.g., turn count = 0 or session_started_at timestamp)
- Sensory echo and match cut are stretch goals — the full selection matrix works without them by defaulting to tension-based and time-based selection
- Genre pack transition_hints from 18-9 provide the base; 18-5 expands them but doesn't restructure the schema
