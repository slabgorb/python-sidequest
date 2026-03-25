# ADR: Cinematic Chase Engine — Beats, Not Physics

**Status:** Accepted
**Date:** 2026-03-25 (retrospective — implemented in Epic 59)
**Design Reference:** Night's Black Agents (Kenneth Hite, Pelgrane Press, GUMSHOE system)

## Context

Chases in tabletop RPGs are notoriously dull — endless dice rolls tracking distance, speed, and acceleration. The drama evaporates into arithmetic. SideQuest needed a chase system that felt like a *scene*, not a *spreadsheet*.

Night's Black Agents solved this with a single "Lead" variable and simultaneous decisions. We steal the Lead concept but add what NBA lacks: an AI narrator that renders the chase cinematically based on mechanical state.

## Decision

**Chases are resolved through narrative beats with player decision points, not physics simulation. A single Lead variable tracks who's winning. The AI narrator renders each beat differently based on Lead position and chase phase.**

### Core Principles

1. **Beats, not physics.** No distance tracking, no speed math. Each beat presents 2-3 decision options. Decisions resolve the beat and shift the Lead.

2. **Lead as single transparent variable.** Both sides see where they stand. Pursuer wants Lead 0 (caught), runner wants the goal Lead (escaped). Starting Lead is half the goal.

3. **Five-phase arc.** Every chase follows SETUP → OPENING → ESCALATION → CLIMAX → RESOLUTION. The narrator's camera work and prose style shift with each phase.

4. **Multi-actor.** Driver + crew each act per beat. Gunner fires, mechanic patches, support assists. Empty roles (crew lost to attrition) go unhandled — absence is mechanical.

5. **Rig-as-participant.** Vehicle stats (Speed, Armor, HP, Fuel, Maneuver) feed beat resolution. Rig damage is narrated across four tiers (Pristine → Cosmetic → Failing → Skeleton → Wreck). Rig type determines stat profile (interceptor, war rig, bike, hauler, frankenstein).

6. **Terrain changes the math.** Open road favors Speed. Tight streets favor Maneuver. Environment is mechanical, not just flavor.

### Architecture

```
ChaseState (on GameState, sibling to CombatState)
  ├── ChasePhase — SETUP/OPENING/ESCALATION/CLIMAX/RESOLUTION
  ├── Lead (separation) — integer, transparent to both sides
  ├── ChaseBeat[] — narrative moments with events and stakes
  ├── DecisionPoint — player choices with separation_delta
  ├── RigStats — HP, speed, armor, maneuver, fuel
  └── ChaseOutcome — ESCAPE/CAUGHT/CRASHED/ABANDONED

ChasePatch — structured agent output (like CombatPatch)
ChaseCinematography — camera angles, pacing, lead-aware narration
ChasePacing — scene weight integration, aftermath markers, cooldown
```

### Pacing Integration

Chase scenes register as "heavy" (weight 0.7-0.95) in the scene weight system from Epic 18. Chase aftermath is also heavy. The `should_suppress_high_intensity()` function prevents back-to-back high-intensity scenes — quiet follows loud. This follows SOUL.md's "Cut the Dull Bits" principle: the aftermath IS the scene, not a stat dump.

### Chase Modes

Three modes with genre-appropriate vocabulary:
- **Vehicular** — rig stats, terrain, boarding, fuel attrition
- **Mounted** — middle ground between foot and vehicular
- **Foot** — Athletics-equivalent, simpler rig model

## Alternatives Considered

1. **Physics simulation** (distance, speed, acceleration). Rejected — produces boring number crunching, violates "Cut the Dull Bits."
2. **Simple skill check** (one roll determines outcome). Rejected — no drama, no player agency during the chase.
3. **Combat reskin** (use CombatState with chase flavor). Rejected — chases have fundamentally different tension mechanics (Lead vs HP).

## Consequences

- ChaseState is a first-class field on GameState, persisted in saves
- Genre packs provide chase beat vocabulary (obstacles, terrain) via rules.yaml
- The narrator needs chase-specific cinematography prompts (camera angles, lead-aware rendering)
- Scene weight system must account for chase aftermath cooldown
- Extended chases show visible attrition — the drama is in what you used to have
