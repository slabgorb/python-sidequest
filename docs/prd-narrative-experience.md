# PRD: Narrative Experience — Cinematic Storytelling Engine

*The narrator is a film editor, not a security camera. Every scene is a cut. Every transition is a choice. The world grows from play.*

## Problem Statement

The narrator currently treats all scenes equally — travel gets the same treatment as confrontation, a routine walk across town gets the same narration weight as a tense chase through Pigalle. Scene transitions are smooth and novelistic when they should be cinematic. Player inventions are acknowledged in the moment but not canonized into the world. And action sequences (chases, heists, escapes) fall back on repetitive skill-check loops that every RPG system has failed to make exciting.

This violates three SOUL.md principles:

> **Cut the Dull Bits.** Chekhov's Gun for scenes. If a scene doesn't force a decision, reveal something, or raise stakes — skip it. The complication is the scene. No complication, no scene.

> **Yes, And.** When a player introduces something into the world, canonize it. The world grows from play, not just from pre-generation. This is the MUSH principle.

> **Rule of Cool.** Lean toward allowing creative flavor. Power grabs get the genie-wish treatment — fun failures, not flat refusals.

### The Core Insight

The narrator should think like a film director, not a novelist. Films don't show you walking to the car. They cut to you already driving. They don't narrate six rounds of negotiation — they cut to the moment the price is named. And when action happens, it's three beats of escalating decisions, not ten rounds of "roll to drive."

The MUSH heritage reinforces this: the best collaborative storytelling worlds weren't pre-generated — they grew from play. A player's invention, if it passes the Rule of Cool gate, becomes part of the world permanently.

## Target User

Same as main PRD — operator running sessions for friends and family. The narrative experience improvements are invisible infrastructure. Players experience it as "the game felt like a movie" and "the world remembered what I did."

## Current Architecture

### What exists

- **Narrator agent** (`sidequest/agents/narrator.py`) generates prose per turn with a system prompt from `prompts.yaml`. Currently treats all scenes with uniform weight.
- **GamePromptComposer** assembles prompts with attention-zone placement. Accepts `pacing_hint` for narrator tension escalation.
- **Trope engine** modulates `tension_level` (0.0-1.0) which adjusts narrator tone — proves the float-drives-behavior pattern works.
- **GameState** (`sidequest/game/state.py`) persists world state between sessions with save/load/patch.
- **Combat agent** resolves mechanics and returns `CombatPatch`. Has `drama_weight` signal from combat pacing PRD.
- **Genre pack prompts** include `<rules>` for agency, living world, and detail weight — but no transition grammar.

### What's missing

- No scene transition vocabulary (smash cut, dissolve, montage, match cut, cold open)
- No fast-travel detection — narrator doesn't know when to skip vs. narrate travel
- No chase/heist beat system — action sequences use combat-style resolution
- No player invention canonization — Yes, And happens in narrator prose but not in world state
- No complication detection for travel — "is something happening on this route?" is unstructured
- No genie-wish consequence engine — Rule of Cool power-grab responses are ad-hoc

## Design

### 1. Narrator Cinematography — Film Grammar for Scene Transitions

The narrator's system prompt gains a **transition vocabulary** with explicit instructions for when to use each type:

| Transition | When To Use | Example |
|-----------|-------------|---------|
| **Smash Cut** | Scene ends abruptly, next scene begins mid-action. High tension. | "The glass shatters. — Morning. Your head hurts." |
| **Dissolve** | Scenes share a sensory thread. One bleeds into the next. | Rain on window → rain on cobblestones at new location |
| **Match Cut** | Visual/thematic echo connects two scenes. | The Don's ring on the table. A coin on a different table. |
| **Fade to Black** | Finality. Rest, passage of time, chapter break. | "The city goes dark. When it comes back, it's Thursday." |
| **Cold Open** | Session starts in medias res. Context comes later. | You're already running. You don't remember why yet. |
| **Montage** | Compress time. Multiple scenes in summary. | "Three days. Four bars. Six dead ends. On the seventh, a name." |

**Implementation:** Add a `transition_hints` section to genre pack `prompts.yaml` narrator prompt. The narrator selects transitions based on:
- Scene tension delta (high → low = dissolve/fade; low → high = smash cut)
- Time skip magnitude (minutes = cut; hours = fade; days = montage)
- Narrative weight of next scene (high = cold open or smash cut; low = skip entirely)

**Fast Travel Rule:** If travel has no complication, the narrator uses a single-sentence arrival and no transition narration. The world state agent can inject complications based on:
- Route danger level (from `cartography.yaml`)
- Active trope tension levels
- Faction territory crossings
- Random encounter tables (weighted by route danger)

If no complication triggers → fast travel. Complication triggers → the complication IS the scene.

### 2. Chase Beat System — Branching Decision Sequences

Chases, heists, escapes, and other extended action sequences use a **beat system** instead of combat-style resolution:

```
Sequence = 3-5 beats
Each beat = situation → 2-3 options → stat check → consequence → next beat
Beats escalate: obstacle → hazard → interference → climax
```

**Beat Types:**

| Type | Description | Example |
|------|-------------|---------|
| **Obstacle** | Something in the way. Immediate physical challenge. | Truck backing out across the road |
| **Fork** | Route splits. Each path has different tradeoffs. | Market (crowds, slow) vs. alley (fast, dark, dangerous) |
| **Escalation** | Stakes increase. New actors enter. | Police join the chase. Passenger is injured. |
| **Interference** | Third faction intervenes. | You're crossing Milieu territory and they noticed. |
| **Climax** | Final decision. Resolves the sequence. | Corner them or let them go. |

**Key Design Principles:**
- **3-5 beats maximum.** Hitchcock, not surveillance footage.
- **Each beat uses a different stat.** Following through the market = Savvy. Jumping the gap = Reflex. Bluffing past the checkpoint = Nerve.
- **The environment participates.** Genre and world cartography inform obstacles. Paris chases go through markets and over bridges. Cyberpunk chases cross franchise borders and dodge drones.
- **The chase is about something else.** The mechanical chase wraps a narrative question: will you catch them, and what will you do when you do? The package, the passenger, the moral dilemma.
- **No distance tracking.** Beats resolve through decisions, not arithmetic.

**Implementation:** The combat agent gains a `chase` mode (or a new `sequence` agent handles it). The narrator feeds beat descriptions. The world state agent tracks consequences (Heat, faction awareness, collateral damage). Genre packs provide beat vocabularies in `combat_design.md` or a new `sequences.yaml`.

### 3. Player-Initiated World Building — Yes, And Canonization

When a player introduces a world detail that passes the Rule of Cool gate, the system canonizes it:

**The Canonization Pipeline:**

```
Player introduces detail
  → Narrator acknowledges (immediate, in prose)
  → World state agent evaluates:
      - Does it violate Genre Truth? → Reject (rare)
      - Does it grant mechanical advantage? → Genie wish (broken, cursed, ironic)
      - Is it pure flavor? → Canonize
  → If canonized:
      - Add to world state as location/object/fact
      - Available for NPC reference in future scenes
      - Available for trope hooks
      - Persists across sessions
```

**Promotion Ladder** (mirrors existing item/NPC promotion):

| Stage | Trigger | Effect |
|-------|---------|--------|
| **Mentioned** | Player introduces it once | Narrator plays along. Not persisted. |
| **Referenced** | Player or other players interact with it again | Added to session world state. |
| **Canonized** | Third reference or NPC engagement | Added to persistent world state. NPCs know about it. |
| **Landmark** | Becomes a recurring location or plot element | Gets a cartography entry. May get a landmark image (Epic 51). |

**Genie Wish Engine:**

When a player's invention crosses the mechanical advantage line, the narrator doesn't refuse — it grants the wish with ironic consequences:

- The weapon works once, at the worst moment, on the wrong target
- The vehicle runs but attracts attention (Heat increase)
- The contact exists but wants something terrible in return
- The shortcut works but deposits you in hostile territory

Consequences should be **fun**, not punitive. The player should laugh, not feel cheated. The genie is mischievous, not malicious.

**Implementation:** World state agent gains a `player_inventions` tracker. New entries evaluated against Genre Truth and mechanical advantage gates. Promotion tracked by reference count. Genie wish consequences authored by narrator with guidance from a consequence template in genre pack prompts.

### 4. Scene Weight Detection — When to Play vs. When to Skip

The narrator needs a signal for "is this scene worth playing?" Currently every scene gets narration. The Cut the Dull Bits principle demands selective attention.

**Scene Weight Formula:**

```
scene_weight = max(
    route_danger,           # from cartography
    active_trope_tension,   # highest active trope progression
    faction_territory_flag, # crossing hostile/rival territory
    player_intent_signal,   # player explicitly wants to explore/investigate
    complication_roll        # random, weighted by danger level
)

if scene_weight < 0.2:
    fast_travel()   # "You arrive. It's raining."
elif scene_weight < 0.5:
    brief_scene()   # One complication, one decision, move on
else:
    full_scene()    # Multiple beats, full narration, consequences
```

**Implementation:** Extend `GamePromptComposer` to compute scene weight before narrator invocation. Below threshold = inject fast-travel instruction. Above threshold = inject complication details and transition hint.

## Stories

These stories already exist in Epic 18:

| ID | Title | Points | Priority |
|----|-------|--------|----------|
| 18-3 | Player-initiated world building — canonize player inventions into world state | 5 | P2 |
| 18-4 | Chase beat system — cinematic chase scenes as branching decision points | 5 | P2 |
| 18-5 | Narrator cinematography — scene transitions as film grammar | 5 | P1 |

### Additional stories needed:

| Title | Points | Priority | Rationale |
|-------|--------|----------|-----------|
| Scene weight detection — fast travel vs. full narration gating | 3 | P1 | Without this, Cut the Dull Bits is a prompt suggestion, not a system behavior |
| Genie wish consequence engine — Rule of Cool power-grab responses | 3 | P2 | Structured ironic consequences for mechanical advantage attempts |
| Beat vocabulary per genre pack — chase/heist/escape templates | 2 | P2 | Genre packs need sequence-specific beat types (Noir: market chase; Cyber: border crossing) |
| Narrator transition prompt injection — film grammar in system prompt | 2 | P1 | The actual prompt engineering for smash cuts, dissolves, montages |

## Dependencies

- **Combat Pacing PRD** (existing) — `drama_weight` signal feeds into scene weight detection
- **GamePromptComposer** (Epic 27, complete) — `pacing_hint` and attention zones provide the injection point
- **World State Agent** — needs `player_inventions` tracker and promotion logic
- **Genre Pack Prompts** — each pack's `prompts.yaml` needs transition hints and beat vocabularies

## Success Metrics

- **Fast travel rate:** >60% of travel scenes should be fast-traveled (no narration padding)
- **Chase satisfaction:** Playtester feedback: "the chase felt exciting" not "we rolled Drive six times"
- **World persistence:** Player inventions from session N appear in NPC dialogue in session N+1
- **Transition variety:** Narrator uses at least 3 different transition types per session (not just cuts)
- **Genie wish delight:** Power-grab consequences generate laughter, not frustration

## Design Lineage

This PRD draws from:

- **MUSH tradition** — Collaborative world-building where the best content emerged from player creativity, not pre-generation. The staff said "yes, and" and the world grew.
- **Hitchcock's editing** — "Drama is life with the dull bits cut out." Every scene earns its screen time.
- **Film grammar** — Transitions communicate meaning. A smash cut says something different than a dissolve. The medium has a vocabulary; the narrator should use it.
- **Tabletop DM instincts** — A good DM fast-travels boring routes, lingers on tense moments, and improvises when players surprise them. The system should do what the DM does, then do it better.

## Open Questions

1. **Beat system scope:** Should the beat system handle only chases, or also heists, social encounters, and escape sequences? Broader scope = more stories but more consistent experience.
2. **Transition orchestration:** Should transitions trigger music/visual changes? A smash cut could trigger a music sting. A dissolve could crossfade both music and scene image. This connects to the audio pipeline.
3. **Canonization conflicts:** What happens when two players introduce contradictory world details? First-come-first-served, or narrator adjudicates?
4. **Genre-specific transitions:** Should different genre packs have different default transition styles? Noir = hard cuts and voice-over. Cyberpunk = glitch transitions. Fantasy = dissolves and fades.
