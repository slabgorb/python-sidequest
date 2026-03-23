---
parent: 18-context.md
workflow: tdd
---
# Story 18-4: Chase beat system — cinematic chase sequences with branching decisions

## Business Context

Every RPG system gets chases wrong by simulating physics: distance tracking, speed comparisons, skill check loops. The result is boring — ten rounds of "roll Athletics" until someone fails. SOUL.md's "Cut the Dull Bits" principle demands a cinematic approach: chases are 3-5 branching decisions, not distance simulations.

A chase is a sequence of **beats** — Obstacle, Fork, Escalation, Interference, Climax — where each beat presents 2-3 options using different character stats. The environment participates (genre cartography informs obstacles), and consequences persist (Heat, damage, faction awareness). The player decides, the dice resolve, and the narrative moves. No distance tracking.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/agents/combat.py` | Add chase mode — new sequence type alongside standard combat |
| `sidequest/agents/narrator.py` | Beat descriptions fed to narrator for cinematic rendering |
| `sidequest/agents/world_state.py` | Track chase consequences (Heat, faction awareness) |
| Genre pack files | Beat vocabulary per genre (see Story 18-8) |

### Existing State

- `CombatAgent` handles turn-based combat with known abilities enforcement
- No chase/sequence mode exists
- `WorldStateAgent` tracks environment changes and NPC attitudes — can accommodate Heat/faction tracking
- Genre packs have `combat_design.md` with combat tone guidelines

### Beat Types

| Beat | Description | Decision Pattern |
|------|-------------|-----------------|
| **Obstacle** | Physical barrier (wall, river, crowd) | Climb/Swim/Push through — different stats |
| **Fork** | Path splits (alley vs rooftop vs market) | Route choice affects next beat |
| **Escalation** | Threat increases (reinforcements, fire, collapse) | Fight/Flee/Hide — tension rises |
| **Interference** | Third party intervenes (bystander, rival, guard) | Negotiate/Dodge/Use — social vs physical |
| **Climax** | Final confrontation (corner, standoff, leap) | Resolve — consequences crystallize |

### Chase Resolution Flow

```
Chase Trigger (narrator detects pursuit/escape situation)
    │
    ▼
Beat 1: Obstacle or Fork (low tension)
    │ Player chooses from 2-3 options
    │ Stat check resolves
    ▼
Beat 2-3: Escalation or Interference (rising tension)
    │ Environment participates (genre obstacles)
    │ Consequences accumulate
    ▼
Beat 4-5: Climax (resolution)
    │ Final decision
    │ Chase outcome determined
    ▼
Consequences: Heat, damage, faction awareness, narrative outcome
```

### Patterns to Follow

- **Combat agent pattern:** Chase mode should parallel combat's existing turn structure, not replace it
- **Stat-diverse options:** Each beat offers options using different stats — a Strength option, an Agility option, a Charisma option. This prevents "best stat wins every time"
- **Known abilities gate:** Like combat, only abilities the character actually has are available. No Rule of Cool in mechanical resolution (SOUL.md: combat is mechanical)
- **Genre vocabulary:** Beat obstacles should draw from genre pack data (Story 18-8). Low Fantasy gets forest paths and river crossings; Neon Dystopia gets franchise checkpoints and drone pursuit

### What NOT to Touch

- Standard combat flow — chases are a parallel mode, not a replacement
- Narrator system prompt — chase narration uses existing narration pipeline
- Turn barrier / multiplayer — chases are single-character sequences (the chased character decides)

## Scope Boundaries

**In scope:**
- Chase beat data model (beat types, options, stat requirements)
- Chase sequence handler in combat agent (or adjacent module)
- 3-5 beats per chase with player decisions at each beat
- Environment-informed obstacles (location/region data feeds beat generation)
- Consequence tracking (Heat, damage, faction awareness persist via world state)
- Narrator integration (beat descriptions fed for cinematic rendering)

**Out of scope:**
- Multi-character chases (party chase scenes — future story)
- Beat vocabulary per genre pack (Story 18-8)
- Distance/speed simulation (explicitly rejected)
- Chase-specific renders or tactical maps

## AC Context

1. **Chase resolves in 3-5 beats:** A chase sequence initiated by the narrator produces 3-5 beat prompts, each requiring a player decision. No chase exceeds 5 beats.

2. **Each beat offers stat-diverse options:** Every beat presents 2-3 options that use different character stats (e.g., Strength to barrel through, Agility to vault over, Charisma to talk past a guard).

3. **Beats escalate:** The sequence follows a tension arc — early beats are low-stakes obstacles, middle beats introduce complications, the final beat is the climax.

4. **Environment participates:** Beat obstacles reference the current location/region from cartography or world state. A chase in a market produces market-appropriate obstacles (stalls, crowds, merchants); a chase in a dungeon produces dungeon obstacles (narrow corridors, locked doors, pit traps).

5. **No distance tracking:** There is no distance variable, no speed comparison, no "you are X meters apart." Decisions resolve the chase, not physics.

6. **Consequences persist:** After a chase, accumulated consequences (Heat gained, damage taken, faction awareness triggered) are written to world state and persist beyond the chase.

## Assumptions

- The combat agent can host a chase mode without architectural changes — it's a different resolution sequence, not a different system
- Beat generation can use LLM (Claude subprocess) with genre-specific guidance to create contextual obstacles
- Chases are relatively rare events (1-2 per session) — they don't need the same optimization as standard combat
- Players understand that chase options map to stats — the UI presents "Vault the wall [Agility]" style options
