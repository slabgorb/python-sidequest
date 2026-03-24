# E59: Cinematic Chase Engine — Epic Context

## 1. Epic Overview

First-class chase system that treats chases as a primary dramatic engine, not a combat sidebar. Genre-agnostic foundation with Road Warrior as the proving ground. Beats (narrative structure) + Lead (mechanical state) + AI narrator (cinematic rendering) = something no TTRPG has done.

The unifying principle is SOUL.md's **Cut the Dull Bits**: chases are decision points, not dice loops. Every beat earns its screen time through a decision, a consequence, or rising stakes.

### Design Pillars

1. **Beats, not physics.** No distance tracking, no speed math. Decisions resolve chases.
2. **Lead as single transparent variable.** Both sides see where they stand. Pursuer wants 0, runner wants the goal. Inspired by Night's Black Agents.
3. **Multi-actor.** Driver + crew each act per beat. The party participates, not just one character.
4. **Rig-as-participant.** Vehicle stats feed resolution. Rig damage is narrated, not just tracked.
5. **Terrain changes the math.** Open road favors speed. Tight streets favor maneuverability. Environment is mechanical, not just flavor.
6. **Attrition as drama.** The chase degrades — rig, crew, resources. Loss is visible and narrated.
7. **AI narrator renders cinematically.** The narrator has two inputs per beat: beat type + lead position. Same beat narrates differently at lead 2 vs lead 8.

### What "Done" Looks Like

- A chase can run 3-5 beats with meaningful player decisions at each beat
- Multiple crew members act per beat (driver, gunner, mechanic, support)
- Rig HP degrades visibly through narrator descriptions across 4 tiers
- Terrain mechanically favors different rig types (speed vs maneuver)
- Lead variable tracks chase state transparently
- Chase consequences (damage, injuries, fuel, faction awareness) persist
- Works in foot, mounted, and vehicular modes
- Genre packs provide mechanical beat vocabulary (not just flavor text)
- Extended chases show attrition: crew falls, rig degrades, fortress becomes skeleton
- Environment escalates independently (storms, visibility, road collapse)
- Convoy set pieces work (multi-vehicle formations)
- Pacing integrates with scene weight system (chase aftermath = heavy scene)

## 2. Key Research: Night's Black Agents Thriller Chase

NBA (Kenneth Hite, Pelgrane Press, GUMSHOE system) is the best existing TTRPG chase system. Key mechanics we're learning from:

### The Lead System
- Single variable tracking distance between pursuer and runner
- Runner wins at goal lead (typically 10), pursuer wins at 0
- Starting lead = half goal, modified by circumstances
- Each round: both sides commit resources simultaneously, then resolve
- Lead changes by 1-2 based on comparative success

### What We Steal
- **Lead as pacing variable** — maps to our beat system. Lead position informs which beat type fires and how the narrator renders it.
- **Terrain changes the math** — open (speed wins), normal (balanced), cramped (maneuver wins). Our rig types have natural speed/maneuver splits.
- **Simultaneous decisions** — both sides commit before revealing. Creates real tension.
- **Swerve as high-risk gambit** — doubles lead change, costs heavily. Maps to Nerve stat.
- **Boarding scales with lead** — closer = easier to jump between vehicles. Elegant and physical.
- **Combat woven into chase** — attack mid-chase at resource cost, not separate phases.
- **Resource tension** — finite pool means every spend is a tradeoff (speed vs attack vs defense).

### What We Don't Steal
- **Point-buy pools** — GUMSHOE-specific. We use whatever resolution SideQuest uses elsewhere.
- **GM-as-narrator burden** — NBA punts on cinematic narration, relying on GM improv. We have an AI narrator — cinematics should be built into the system.
- **Single-character focus** — NBA chases are 1v1 contests. We need multi-actor crews.

### The Synthesis
Beats = narrative structure (what's happening cinematically)
Lead = mechanical state (who's winning)

Each beat, the lead shifts based on player decisions. The narrator renders the result using both inputs. A chase at lead 2 (pursuer breathing down your neck) narrates differently than the same obstacle beat at lead 8 (you're pulling away). Neither system alone does this — NBA has the mechanics without the narrator, our beat system has the narrator without the mechanics.

## 3. Dependencies

### Hard Dependencies

| Dependency | Source | Status | Why |
|---|---|---|---|
| CombatAgent | Existing | Done | Chase mode runs parallel to combat, same agent or adjacent module |
| NarratorAgent | Existing | Done | Beat descriptions rendered cinematically by narrator |
| WorldStateAgent | Existing | Done | Consequence persistence (Heat, faction, rig damage) |
| Genre pack system | Existing | Done | Beat vocabulary and rig types come from genre packs |
| GamePromptComposer | Epic 27 | Done | Pacing hints feed chase tempo |

### Soft Dependencies

| Dependency | Source | Status | Why |
|---|---|---|---|
| Scene weight gating (18-6) | Epic 18 | Done | Chase aftermath triggers heavy scene weight |
| Road Warrior genre pack | New | Done | Proving ground genre with rig-as-armor, vehicular-first design |

## 4. Story Breakdown

### Foundation Layer

**59-1: Chase beat engine — narrative sequence with decision points (5pts, P1)**
The skeleton. Beat model (Opening, Pursuit, Escalation, Crisis, Resolution), lead variable, tension arc, decision flow. Each beat presents 2-3 options using different stats. Lead shifts based on resolution. Narrator receives beat type + lead position for rendering.

**59-2: Chase cinematography — narrator rendering modes for chase beats (5pts, P1)**
The narrator's chase vocabulary. Wide/close/chaos/breath shot types. Lead-aware narration (lead 2 = claustrophobic tension, lead 8 = open road triumph). Genre-informed visual language. Integration with existing narrator pipeline.

**59-3: Multi-actor beats — crew actions within narrative flow (5pts, P1)**
Driver + crew each get actions per beat. Driver controls route/maneuver. Gunner fires mounted weapons. Mechanic patches damage. Support assists/negotiates. Actions resolve together, narrator weaves into one cinematic moment. Empty roles (crew lost to attrition) go unhandled — absence is mechanical.

**59-4: Chase modes — foot/mounted/vehicular (3pts, P1)**
Mode dimension on beats. Genre declares which modes exist. Mode shapes available actions, narrator vocabulary, and terrain interaction. Foot chases use Athletics-equivalent. Vehicular chases use Grip + rig stats. Mounted (horses, bikes) is a middle ground.

### Vehicular Layer

**59-5: Rig-as-character — vehicle stats feed narrative stakes (5pts, P1)**
Rig stats (Speed, Armor, Rig HP, Fuel, Maneuver) feed into beat resolution. Speed vs Maneuver split per NBA's terrain model: open road favors speed, cramped favors maneuver. Rig damage is narrated across 4 tiers. Rig type (interceptor, war rig, bike, hauler, frankenstein) determines stat profile.

**59-6: Boarding and inter-vehicle action (3pts, P1)**
War boy moments. Jumping between rigs mid-chase. Difficulty scales with lead (closer = easier, per NBA). Nerve check. Success = you're on their rig. Failure = bad. Hijacking, sabotage, rescue as boarding objectives.

**59-7: Damage cascade as narrative escalation (3pts, P1)**
Mechanical failures compound. Blown tire → Speed penalty → harder Grip checks → more vulnerable to next hit. Mount slots destroyed = weapon lost. Armor panel torn = flank exposed. The narrator tracks and reflects cumulative degradation. Each loss changes available actions.

**59-8: Terrain-as-narrator — environment generates dramatic beats (3pts, P1)**
Cartography feeds beat generation. Canyon narrows (cramped → maneuver matters), open desert (speed matters), blind curves, bridges, cliff edges. Environment has its own dramatic contribution — it's not just backdrop.

### Content & Integration Layer

**59-9: Beat vocabulary per genre — cinematic flavor library (2pts, P2)**
Subsumes story 18-8. Each genre provides mechanical beat vocabulary — obstacles carry stat modifiers, not just flavor. "Oil slick" = Grip check, failure = Speed penalty. Genre-specific: Road Warrior gets vehicular obstacles, Low Fantasy gets foot chase obstacles, Neon Dystopia gets urban vehicle pursuit.

**59-10: Consequence narrative — chase aftermath as story beat (3pts, P1)**
Chase ends → narrator delivers consequences as a scene. Limping rig, crew checking wounds, smoke on the horizon behind. Heat gained, faction awareness triggered, fuel burned, injuries sustained — all written to world state and narrated. The aftermath IS a scene, not a stat dump.

**59-11: Convoy set pieces — multi-vehicle narrative sequences (5pts, P2)**
The Fury Road story. War rig + escort vehicles vs pursuit column. Multiple rigs on each side with formation dynamics. Escorts can peel off to engage pursuers. The war rig is the objective — protect it or take it. Narrated as spectacle.

**59-12: Pacing integration — chase tempo talks to scene weight system (3pts, P1)**
Ties into 18-6's scene gating. Chase = heavy scene. Chase aftermath = heavy scene. Quiet follows loud. The scene weight system should never schedule another high-intensity scene immediately after a chase.

### Attrition & Environment

**59-13: Attrition narrative — progressive loss during extended chases (5pts, P1)**
The Fury Road third act. Rig degrades, crew falls, fortress becomes skeleton. Narrator tracks what has been lost and reflects absences. "The gunner mount is empty now." "The engine that was roaring is wheezing." Each loss changes available actions and narrative tone. The drama is in what you used to have.

**59-14: Environmental escalation — terrain as rising threat (3pts, P1)**
Weather, visibility, road conditions worsen mid-chase as independent escalation axis. Sandstorm = visibility drops, Grip harder, pursuit changes. Nightfall = headlights or darkness. Bridge collapse = route forced. The environment has its own tension arc that compounds with rig/crew attrition.

## 5. Relationship to Epic 18

Stories 18-4 (Chase beat system) and 18-8 (Beat vocabulary per genre) are **superseded** by this epic:
- 18-4 → absorbed into 59-1 (beat engine) + 59-8 (terrain) + 59-10 (consequences)
- 18-8 → absorbed into 59-9 (beat vocabulary)

These stories should be cancelled or marked as moved to E57 when implementation begins.

## 6. Design Risks

1. **The flowchart problem.** If beats feel like a branching menu, the chase is dead. Each beat needs to feel like a real decision with real stakes, not a dialogue tree. The lead variable helps — your choice moves a number that matters.

2. **Multi-actor complexity.** 4 crew members × 3 options each = combinatorial explosion. The narrator needs to weave multiple actions into one coherent cinematic moment. This is the hardest narrative challenge.

3. **Pacing.** Too many beats = drag. Too few = unsatisfying. NBA suggests 5-8 rounds typical. Our 3-5 beats may need tuning. The lead goal variable (how far you need to go) controls this naturally.

4. **Genre-agnostic vs genre-specific.** The engine must work for foot chases in Low Fantasy AND war rig convoys in Road Warrior. The mode system (59-4) and beat vocabulary (59-9) handle this, but the core beat engine must be abstract enough to support both.

## 7. Rig Damage Model (Road Warrior specific)

From `genre_packs/road_warrior/rules.yaml`:

- **In the rig:** Damage hits Rig HP. Driver is shielded.
- **Rig at 0:** Crash event. Driver takes injury roll. Exposed.
- **Dismounted:** No HP buffer. Injury system. Specific wounds with penalties.
- **Tiers:** 100% tight → 75% cosmetic → 50% failing → 25% skeleton → 0% wreck.
- **HP works for cars.** Unlike human HP (which is always absurd), rig HP maps to physical degradation that the narrator can describe honestly. This is the genre's mechanical insight.
