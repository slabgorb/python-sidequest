# ADR: Trope Engine — Genre-Defined Narrative Pacing via Trope Lifecycle

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Tabletop RPGs have natural pacing problems — long stretches where nothing drives the story forward, or too many simultaneous plot threads. A good DM introduces genre-appropriate narrative beats at the right moments: the mentor's death in a hero's journey, the twist in a mystery, the betrayal in political intrigue.

These recurring narrative patterns are *tropes*. They're genre-specific (low fantasy has "the reluctant hero," space opera has "first contact"), follow a lifecycle (dormant → active → progressing → resolved), and should fire at dramatically appropriate moments.

## Decision

**Tropes are defined in the genre pack's `tropes.yaml`, tracked as `TropeState` objects in GameState, and progress through a lifecycle with escalation beats that fire narrative events.**

### Trope Lifecycle

```
DORMANT → ACTIVE → PROGRESSING → RESOLVED
```

| Status | Meaning |
|--------|---------|
| `DORMANT` | Defined but not yet triggered — waiting for narrative conditions |
| `ACTIVE` | Triggered — the trope is now part of the story |
| `PROGRESSING` | Actively escalating — tension is building |
| `RESOLVED` | Complete — the trope's arc has concluded (or been subverted) |

### Trope Definition (Genre Pack)

```yaml
# tropes.yaml
tropes:
  reluctant_hero:
    name: "The Reluctant Hero"
    description: "The protagonist resists their destiny"
    stages: [denial, reluctant_action, acceptance, commitment]
    escalation_beats:
      - threshold: 0.25
        description: "A mentor figure pushes the hero toward action"
        npcs_involved: ["mentor"]
        stakes: "low"
      - threshold: 0.5
        description: "Consequences of inaction become personal"
        stakes: "medium"
      - threshold: 0.75
        description: "The hero must act or lose something irreplaceable"
        stakes: "high"
      - threshold: 1.0
        description: "Full commitment — the hero accepts their role"
        stakes: "climactic"
    passive_progression:
      rate_per_turn: 0.02
```

### Progression Mechanics

**Passive tick:** Each turn, active tropes advance by `rate_per_turn`. This ensures tropes don't stall even during quiet gameplay.

**Escalation beats:** At defined progression thresholds (0.25, 0.5, 0.75, 1.0), narrative events fire. Each beat has:
- `description` — what happens narratively
- `npcs_involved` — which NPCs are part of this beat
- `stakes` — how dramatic the beat is (feeds into Cost Scales with Drama)

**Beat deduplication:** `fired_beats` tracks which thresholds have already fired, preventing re-triggering on subsequent ticks.

**Between-session advance:** Tropes can progress between play sessions via `rate_per_day * elapsed_days`, simulating the Living World principle — the world moves even when the player is absent.

### Achievement Integration

The `AchievementTracker` watches trope status transitions:

| Transition | Trigger |
|-----------|---------|
| DORMANT → ACTIVE | `"activated"` — the trope begins |
| Any → PROGRESSING | `"progressing"` — the trope escalates |
| Any → RESOLVED | `"resolved"` — the trope concludes |
| RESOLVED + "subverted" note | `"subverted"` — the trope was turned on its head |

Achievements are defined per-trope in the genre pack, earning the player recognition for engaging with genre-appropriate narrative arcs.

### Subversion

A trope can be *subverted* when it resolves in an unexpected way. The world_state agent can add a "subverted" note to a resolved trope, which triggers the subversion achievement. This rewards creative play that defies genre expectations.

## Alternatives Considered

**1. DM-driven pacing (no engine)**
Rejected. The narrator agent doesn't have memory of long-term pacing. It responds turn-by-turn. Tropes provide the cross-turn narrative structure.

**2. Fixed event timeline**
Rejected. Rigid timelines don't respond to player actions. Tropes with passive progression + escalation beats create organic-feeling pacing.

**3. Player-visible trope tracking**
Considered for future. Currently tropes are internal state — players experience the narrative beats but don't see the machinery. Could add trope discovery as a meta-mechanic.

## Consequences

**Positive:**
- Genre-appropriate pacing without manual intervention
- Living World — tropes progress between sessions
- Achievement integration rewards genre engagement
- Subversion mechanic rewards creative play
- Escalation beats create natural dramatic structure

**Negative:**
- Passive progression can feel mechanical if rates aren't tuned
- The narrator agent needs to incorporate escalation beats into its responses — this is a prompt engineering challenge
- Trope authoring (defining stages, beats, thresholds) is complex
- Multiple active tropes can conflict or overwhelm the narrative
