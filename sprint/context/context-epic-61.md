# Epic 61: Active World Pacing

## Overview

Make the Living World SOUL.md principle real. The world currently stores rich faction agendas, trope escalation beats, and narrative hints — but presents them as passive context the narrator may optionally reference. Players experience a beautiful, responsive world that doesn't *do* anything unless pushed. The result is a walking simulator with excellent prose.

This epic adds three extensions to existing systems (no new agents, no new game loop):
1. **Scene Directive** — a mandatory narrator prompt block that tells the narrator what's happening in the world *right now*
2. **Engagement-Aware Progression** — trope escalation speeds up when players aren't self-directing, slows down when they are
3. **Faction Agendas** — structured actions factions are actively taking, injected into the scene directive

**Priority:** P1
**Repo:** sidequest (standalone)
**Stories:** 9 (20 points)

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **Product Brief** (`docs/briefs/active-world-pacing.md`) | Problem statement, R1-R5 requirements, SOUL alignment |
| **Architecture Design** (`docs/architecture/active-world-pacing-design.md`) | Extensions 1-4, data flow, story breakdown, risk assessment |
| **SOUL.md** | Living World, Cut the Dull Bits, Diamonds and Coal, Agency |

## Background

### The Playtesting Problem

During mutant_wasteland playtesting (Flickering Reach), the player experienced extended sessions of "puttering" — exploring locations, talking to NPCs, looking at things — without finding narrative threads. The world responded to everything the player did, but nothing happened *on its own*. Faction conflicts described in world.yaml existed as prose context but never manifested as on-screen events.

The player had to actively search for hooks rather than hooks finding them. This is the opposite of how a good DM works: a DM makes the world active enough that players walk into situations already in progress.

### What Exists Now

- **Trope system** (`tropes.yaml`, `GameState.active_tropes`): Escalation beats fire at progression thresholds. `tick_passive_progression()` advances tropes per-turn at a flat rate. `format_trope_context()` presents active tropes to the narrator.
- **World state agent** (`world_state.py`): Tracks consequences, activates tropes when triggers match. Purely reactive — never initiates.
- **Narrator prompt composition** (`prompt_builder.py`): Assembles context zones (character, world, tropes, topology). Narrator receives trope context as optional guidance.
- **`active_stakes` and `atmosphere` fields**: Already exist in GameState and WorldStatePatch. Underused.
- **`narrative_hints`**: Already defined per trope. Available but not prioritized.

### Key Design Decisions

1. **No new agents.** The narrator + world_state + trope engine handle this. Adding a "Director" agent would fragment responsibility.
2. **MUST-weave, not optional.** The scene directive uses mandatory language — the narrator must incorporate at least one active event. This is the single change that transforms passive context into active narration.
3. **Engagement is a dial, not a switch.** The multiplier ranges from 0.5x (very engaged, world eases off) to 3.0x (disengaged, world pushes harder). Derived from existing game state fields.
4. **Agency is inviolable.** Scene directives describe world events, never player actions. The player always chooses how to respond — including walking away.

## Technical Architecture

### Scene Directive Flow

```
tropes.yaml ──► GameState.active_tropes ──► check_escalation_beats() ──┐
                                                                        │
world.yaml ──► FactionAgenda models ────────────────────────────────────┤
                                                                        ▼
                                                        format_scene_directive()
                                                                        │
                                                                        ▼
                                                   PromptBuilder._build_narrator_context()
                                                                        │
                                                                        ▼
                                                   Narrator receives SCENE DIRECTIVE
                                                   (MUST weave at least one event)
```

### Engagement Multiplier

Computed from existing GameState fields:
- Active quest count (quests signal player-driven goals)
- Active trope count (player participating in storylines)
- Relationship count (player has formed connections)

Formula: `3.0 - (2.5 * normalized_engagement)` — ranges 0.5x to 3.0x.

Applied to `tick_passive_progression()` rate, and determines which faction agenda visibility tiers to include in the scene directive.

### Faction Agenda Visibility Tiers

| Tier | Engagement Level | Example |
|------|-----------------|---------|
| `background` | Always included | "You hear shouting from the docks" |
| `ambient` | Medium-low engagement | "Syndicate couriers pass in the shadows" |
| `nearby` | Low engagement | "An enforcer is questioning someone at the next stall" |
| `direct` | Very low engagement | "The enforcer turns to you: 'Have you seen this woman?'" |

## Story Dependencies

```
61-1 (scene directive)  ──┐
                           ├──► 61-5 (wire agendas into directive)
61-4 (agenda schema)   ──┘
                                    │
61-2 (MUST-weave) depends on 61-1  ▼
61-3 (engagement mult) is independent  61-6, 61-7 (content) depend on 61-4
61-8 (scenario entrances) is independent, P2
```

Stories 61-1, 61-3, 61-4 can be parallelized. 61-5 requires 61-1 + 61-4. Content stories (61-6, 61-7) require 61-4. 61-9 (end-to-end wiring) requires 61-1 + 61-3 + 61-5.
