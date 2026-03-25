# Epic 64: NPC Personality Engine — OCEAN Behavioral Model

## Overview

NPCs currently have `personality` (free text), `disposition` (numeric attitude toward party), and `attitude` (friendly/neutral/hostile). This gives the narrator *relationship* data but no *personality* data — a friendly NPC and a prickly NPC who likes you are indistinguishable. Random and emergent NPCs have no personality at all unless the narrator invents one on the spot, with no guarantee of consistency across turns.

This epic adds the OCEAN Big Five personality model to NPCs, serving three purposes:
1. **Behavioral shorthand** — five float scores give the narrator enough to improvise consistent personality for any NPC, especially emergent ones
2. **Shift tracking** — OCEAN changes logged as RAG-indexable lore, enabling "why is this NPC like this?" queries
3. **Instruction benchmarking** — same scenario + different narrator instructions → diff OCEAN shift distributions with confidence intervals

**Priority:** P1
**Repo:** sidequest (standalone)
**Stories:** 12 (42 points)

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **Design Memory** (`memory/project_npc_ocean_model.md`) | Model spec, measurement vision, shift-log-as-lore, phases |
| **Pennyfarthing OCEAN Research** (`pf-1/pennyfarthing/pennyfarthing-dist/personas/TRAIL-OCEAN-MAPPING.md`) | OCEAN → error-detection hypotheses, dimension definitions |
| **Pennyfarthing Theme Schema** (`pf-1/pennyfarthing/pennyfarthing-dist/personas/theme-schema.yaml`) | OCEAN field spec (1-5 int in PF; we use 0.0-10.0 float) |
| **Pennyfarthing Benchmark Integration** (`pf-1/pennyfarthing/pennyfarthing-dist/src/pf/benchmark/integration.py`) | OCEAN correlation code, adaptable for NPC shift analysis |
| **Persona Effectiveness Research** (`pf-1/pennyfarthing/pennyfarthing-dist/guides/persona-effectiveness.md`) | Research synthesis on persona prompting effects |
| **SOUL.md** | Living World, Diamonds and Coal, Agency |

## Background

### The Personality Gap

The NPC model has rich narrative fields (`backstory`, `personality`, `dialogue_quirks`, `relationships`) but these are unstructured text that only developed NPCs possess. The coal-to-diamond pattern means most NPCs start as coal — a name, a role, maybe a location. When a player talks to a random merchant, the narrator has nothing to work with except the genre's general tone.

**Current NPC personality sources:**
- `personality: str` — free text, usually empty for emergent NPCs
- `disposition: int` — numeric attitude toward party (>10 friendly, <-10 hostile)
- `attitude: str` — coerced from disposition (friendly/neutral/hostile)
- `dialogue_quirks: list[str]` — speech patterns, usually empty for emergent NPCs

**What's missing:** A compact, structured personality representation that works for *every* NPC — from Won Pyru (rich backstory, deep lore) to "the merchant at the gate" (just created by the player walking up to them).

### Why OCEAN

The Big Five (OCEAN) personality model is well-studied, compact, and already implemented in Pennyfarthing for agent personas. Each dimension maps cleanly to NPC behavior:

| Dimension | What It Predicts for NPCs |
|-----------|--------------------------|
| **O** (Openness) | Receptive to new ideas, curious about strangers, willing to change |
| **C** (Conscientiousness) | Reliable, keeps promises, plans ahead, follows rules/honor codes |
| **E** (Extraversion) | Talkative, seeks company, leads groups, confronts directly |
| **A** (Agreeableness) | Cooperative, trusting, generous, avoids confrontation |
| **N** (Neuroticism) | Anxious, reactive to threats, holds grudges, emotional volatility |

**OCEAN is personality. Disposition is relationship.** They are orthogonal:
- High-A friendly NPC = warm and helpful
- Low-A friendly NPC = likes you but is still prickly about it
- High-N hostile NPC = aggressive and volatile
- Low-N hostile NPC = cold, calculated enemy

### Connection to Pennyfarthing

Pennyfarthing assigns OCEAN scores (integer 1-5) to every agent persona across 102 themes (630+ profiles). The benchmark integration code correlates OCEAN with task performance. Key research findings:

- **High-O predicts reasoning error detection** (creative problem-solving)
- **High-C predicts planning error detection** (methodical analysis)
- **Low-N predicts execution stability** (calm under pressure)

The same methodology — controlled variable, measured outcome — applies to NPC behavior. Change a narrator instruction, run the same scenario, diff OCEAN shift distributions. This gives empirical measurement of what instructions actually do.

### Key Design Decisions

1. **Floats, not integers.** Scale 0.0-10.0. Integers (1-5 like Pennyfarthing) are too coarse for tracking gradual shifts. A +0.3 shift from witnessing something amazing is a meaningful change that accumulates over sessions.

2. **Layers on disposition, doesn't replace.** OCEAN = personality (how the NPC behaves in general). Disposition = relationship (how they feel about the party). Both feed the narrator independently.

3. **Shifts are lore.** OCEAN changes are append-only entries in `ocean_shifts.jsonl`, embedded into `lore.db` as RAG fragments. The narrator can surface "Won Pyru became more guarded after the betrayal" via retrieval, not because it's always in the prompt.

4. **Variance is a feature.** Running the same scenario multiple times should produce a distribution of OCEAN shifts, not identical results. Confidence intervals on the benchmark graph tell you whether an instruction has a real effect vs. noise.

5. **Backward compatible.** NPCs without OCEAN scores default to 5.0 (neutral midpoint) on all dimensions. Existing saves load unchanged.

6. **Genre archetypes provide baselines.** `NpcArchetype` in genre packs gets OCEAN profiles so that archetype-generated NPCs start with genre-appropriate personalities. Random/emergent NPCs get genre-weighted random scores.

7. **Behavioral summary, not raw numbers.** The narrator never sees `O:8.2 C:3.1`. It sees "Deeply curious and accommodating but disorganized and reserved. Calm under pressure." A translation layer converts scores to English.

## Technical Architecture

### Data Model

```
NPC (existing model — sidequest/game/npc.py)
  │
  ├── ocean_o: float = 5.0      # Openness (0.0-10.0)
  ├── ocean_c: float = 5.0      # Conscientiousness
  ├── ocean_e: float = 5.0      # Extraversion
  ├── ocean_a: float = 5.0      # Agreeableness
  ├── ocean_n: float = 5.0      # Neuroticism
  │
  └── (existing fields unchanged)

NpcArchetype (genre/models.py)
  │
  └── ocean: dict[str, float]   # Baseline OCEAN for this archetype

OceanShiftEntry (new, in save system)
  │
  ├── npc_name: str
  ├── dimension: str             # O, C, E, A, N
  ├── old_value: float
  ├── new_value: float
  ├── cause: str                 # Narrative text ("witnessed multi-element channeling")
  └── timestamp: str
```

### Data Flow

```
Genre Pack                          Play Session
    │                                    │
    ├── archetypes.yaml                  ├── Narrator Agent
    │   └── ocean baselines              │   └── reads OCEAN summary → adjusts NPC voice
    │                                    │
    ├── (random generation)              ├── World State Agent
    │   └── genre-weighted randoms       │   └── detects events → proposes OCEAN shifts
    │                                    │
    └── progression.yaml                 ├── ocean_shifts.jsonl
        └── (future: OCEAN growth            │   └── append-only shift log
             tied to affinity tiers)         │
                                         └── lore.db
                                             └── shift entries as RAG fragments
```

### Prompt Integration

The narrator receives OCEAN as a behavioral summary, not raw scores:

```
[NPC: Won Pyru]
Role: wandering master | Location: Fen Dao | Attitude: friendly (disposition: 25)
Personality: Deeply curious (O:8.2), disciplined (C:7.5), reserved (E:2.1),
  measured in trust (A:4.8), unflappable (N:1.3).
  → Won't volunteer information but answers honestly if asked directly.
    Refuses requests that conflict with his mission without apology.
```

### Measurement Pipeline

```
Fixed Scenario (save state + player input)
    │
    ├── Instruction A ──→ Run ──→ OCEAN Shifts A ──→ ┐
    ├── Instruction A ──→ Run ──→ OCEAN Shifts A' ──→ ├── Distribution A
    ├── Instruction A ──→ Run ──→ OCEAN Shifts A" ──→ ┘
    │                                                     │
    ├── Instruction B ──→ Run ──→ OCEAN Shifts B ──→ ┐   ├── Compare
    ├── Instruction B ──→ Run ──→ OCEAN Shifts B' ──→ ├── Distribution B
    └── Instruction B ──→ Run ──→ OCEAN Shifts B" ──→ ┘

    Result: "Instruction A produces N shifts of +1.2 to +2.8 (95% CI).
             Instruction B produces N shifts of +0.1 to +0.6 (95% CI).
             Instruction A has a statistically significant larger effect."
```

## Story Map

### Foundation (must be first)
- **64-1** (2pt) Add OCEAN profile to NPC model — the fields, validators, defaults, serialization
- **64-12** (3pt) Backfill OCEAN profiles on existing saves and NPC archetypes

### Narrator Integration (needs 64-1)
- **64-3** (3pt) OCEAN behavioral summary — scores to narrator prompt text
- **64-4** (5pt) Narrator reads OCEAN and adjusts NPC voice and behavior

### Content (needs 64-1)
- **64-2** (3pt) Genre archetype OCEAN baselines and random NPC generation

### Shift Tracking (needs 64-1)
- **64-5** (3pt) OCEAN shift log — ocean_shifts.jsonl with cause tracking
- **64-6** (3pt) Embed OCEAN shifts into lore.db as RAG fragments
- **64-7** (5pt) World state agent proposes OCEAN shifts from game events
- **64-8** (2pt) Connect OCEAN A-dimension to disposition system

### Measurement (needs 64-5)
- **64-9** (3pt) Playtest OCEAN shift scorecard
- **64-10** (8pt) Benchmark harness — variable instruction OCEAN diff with CI

### Tooling (needs 64-1, 64-5)
- **64-11** (2pt) sq-tools OCEAN inspection and drift alerts

## What This Epic Does NOT Cover

- **Genre-specific personality extensions** (morality, courage, loyalty as 6th-8th dimensions) — revisit after base OCEAN proves out
- **Player character OCEAN** — players have agency; personality scoring is for NPCs the narrator controls
- **OCEAN visualization** (sparklines, heatmaps) — nice-to-have once the scorecard exists
- **Cross-NPC consistency validation** — fold into benchmark harness (64-10) as a test scenario

## SOUL Alignment

- **Living World:** NPCs with OCEAN profiles behave consistently across encounters. Their personality evolves from events, not arbitrary narrator choices. The world feels more alive because NPCs remember what happened to them — through OCEAN shifts embedded as lore.
- **Diamonds and Coal:** OCEAN provides the minimum viable personality for coal NPCs. Five numbers and the narrator can improvise. As the NPC becomes a diamond (players engage), the rich lore fields fill in alongside the OCEAN baseline.
- **Agency:** OCEAN drives NPC behavior, never player behavior. Players are never scored or categorized. This is a tool for the narrator to portray the world, not to judge the players.
