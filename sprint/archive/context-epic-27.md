# Epic 27: Game Prompt Composer

## Overview

The Game Prompt Composer epic wires the existing `PromptComposer` (242 lines of dead code in `sidequest/prompt_composer.py`) into the orchestrator as the single assembly point for all agent prompts. Replaces ad-hoc string concatenation with attention-aware section placement, injects SOUL.md principles into agent prompts for the first time, deduplicates 8 copies of agency rules down to 1, and provides heatmap tooling for prompt inspection.

**Priority:** P1
**Repo:** sidequest
**Stories:** 7 (19 points)

| Story | Title | Points | Status | Workflow |
|-------|-------|--------|--------|----------|
| 27-1 | PromptSection model and section registry | 2 | backlog | tdd |
| 27-2 | GamePromptComposer core and system prompt assembly | 5 | backlog | tdd |
| 27-3 | SOUL.md parser and injection | 2 | backlog | tdd |
| 27-4 | Orchestrator integration | 3 | backlog | tdd |
| 27-5 | Agency rule deduplication | 2 | backlog | trivial |
| 27-6 | Per-turn message composition | 3 | backlog | tdd |
| 27-7 | Heatmap tool and prompt manifest | 2 | backlog | tdd |

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **PRD: Game Prompt Composer** (`docs/prd-game-prompt-composer.md`) | All — problem statement, section taxonomy, FRs, NFRs, story breakdown |
| **Game Prompt Composer Design** (`docs/game-prompt-composer-design.md`) | Section taxonomy, attention zones, XML envelope, composer API, assembly flow, migration path, heatmap tool design |
| **ADR: RAG-Based Lore Retrieval** (`docs/adr-rag-lore-retrieval.md`) | Composer integration section — lore section as dynamic slot, LoreRetriever interface |
| **Architecture** (`docs/architecture.md`) | Orchestrator prompt composition, agent compose_prompt pattern, genre system |
| **SOUL.md** (`SOUL.md`) | Source content for soul_principles section — Agency, Living World, Genre Truth, Cost Scales with Drama, Diamonds and Coal |

## Background

### The Problem: Scattered Prompt Assembly

Game agent prompts are assembled through ad-hoc string concatenation in `orchestrator.py` (L329-372). Four identical `compose_prompt()` functions exist across four agent modules, each doing the same thing: append `[GENRE CONTEXT]` to a base prompt. Lore, geography, and factions are concatenated inline in the orchestrator's `__init__`.

Meanwhile, `sidequest/prompt_composer.py` — 242 lines — already implements a three-tier rule taxonomy (critical/firm/coherence), genre pack merge semantics, and a `<before-you-respond>` self-check block. The orchestrator ignores all of it.

The consequences:
- Agency rules duplicated 8 times across agent modules and prompts.yaml entries
- SOUL.md principles (Genre Truth, Diamonds and Coal, etc.) never reach the model
- No visibility into what the model actually sees — no manifest, no token counts, no attention analysis
- Critical rules can land in the attention valley depending on prompt length

### What Exists Today

**Built and working (unused):**
- `PromptComposer` class with `assemble_system_prompt()`, rule taxonomy, genre pack merge
- `_BASE_CRITICAL`: 5 agency rules (agency, output-format, no-metagame, end-at-decision, no-invented-history)
- `_BASE_FIRM`: Per-agent rules (living-world, genre-truth, hook-injection, forward-momentum, mechanical-grounding)
- `_BASE_COHERENCE`: Per-agent guidelines (detail-weight, brevity, sensory-grounding)
- `_format_before_you_respond()`: WRONG/RIGHT examples + per-rule checklist

**Not yet built:**
- `GamePromptComposer` wrapping `PromptComposer` with section registry and attention zones
- `PromptSection` dataclass for named, categorized, zone-placed sections
- SOUL.md parser
- Heatmap renderer
- `compose_turn_message()` for per-turn dynamic sections

## Technical Architecture

### Component Structure

```
sidequest/
├── prompt_composer.py      # EXISTING — PromptComposer, rule taxonomy, <before-you-respond>
│                           # EXTEND — add PromptSection, GamePromptComposer, heatmap
├── agents/
│   ├── narrator.py         # compose_prompt() to REMOVE (27-4)
│   ├── combat.py           # compose_prompt() to REMOVE (27-4)
│   ├── npc.py              # compose_prompt() to REMOVE (27-4)
│   └── world_state.py      # compose_prompt() to REMOVE (27-4)
├── orchestrator.py         # L329-372 ad-hoc concat to REPLACE with composer (27-4)
│                           # _build_agent_context() to REPLACE with compose_turn_message (27-6)
└── main.py                 # --heatmap CLI flag (27-7)

SOUL.md                     # Source for soul_principles section (27-3)

genre_packs/
└── low_fantasy/
    └── prompts.yaml        # Agency/self-check <rule> tags to REMOVE (27-5)
```

### Section Assembly Flow

```
GamePromptComposer.compose_system_prompt("narrator", game_state)
  │
  ├── PRIMACY zone (high attention)
  │   ├── system_preamble     ← from agent module (stripped of redundant rules)
  │   ├── agency_rules        ← from PromptComposer._BASE_CRITICAL (single source)
  │   └── role_definition     ← from agent module
  │
  ├── EARLY zone (moderate attention)
  │   ├── soul_principles     ← parsed from SOUL.md (27-3)
  │   ├── genre_tone          ← from genre_pack.prompts.{agent}
  │   ├── genre_rules         ← from genre_pack rule_tiers (minus agency/self-check)
  │   └── narrative_guidelines ← from agent module
  │
  ├── VALLEY zone (low attention — backgrounding info)
  │   ├── lore                ← from genre_pack.lore (future: RAG retriever)
  │   ├── geography           ← from genre_pack.lore.geography
  │   ├── factions            ← from genre_pack.lore.factions (NPC only)
  │   ├── active_tropes       ← from game_state tropes
  │   ├── game_state          ← from game_state
  │   └── character_context   ← from format_*_context()
  │
  ├── LATE zone (rising attention)
  │   └── output_format       ← from agent module
  │
  └── RECENCY zone (high attention)
      ├── before_you_respond  ← from PromptComposer._format_before_you_respond()
      └── user_input          ← sanitized player input (per-turn only)
```

### Key Interfaces

**GamePromptComposer API:**
- `compose_system_prompt(agent_name: str, game_state: GameState) -> str` — full system prompt with all sections in attention-optimal order
- `compose_turn_message(agent_name: str, player_input: str, game_state: GameState) -> str` — per-turn message with dynamic sections
- `manifest(agent_name: str) -> list[PromptSection]` — ordered section list from last composition
- `heatmap(agent_name: str) -> str` — Rich terminal rendering of attention analysis

**PromptComposer (existing, preserved):**
- `assemble_system_prompt(agent_name, base_prompt, genre_context)` — wrapped by GamePromptComposer internally
- `get_agent_rules(agent_name) -> RuleTierConfig` — used for rule injection
- `_format_before_you_respond(critical_rules)` — reused in RECENCY zone

**Orchestrator changes (27-4):**
```python
# Before:
prompts["narrator"] = narrator_compose(base, genre_ext)
prompts["narrator"] += f"\n\n{lore_text}"

# After:
self.composer = GamePromptComposer(genre_pack)
prompts["narrator"] = self.composer.compose_system_prompt("narrator", self.state)
```

### Interaction with Epic 26 (Genre Alignment Axes)

The axes `[TONE]` section slots into the composer as a named `tone` section in the EARLY zone, placed after `genre_tone`. The composer handles placement; the axes system provides content via `format_tone_context()`. If Epic 26 ships first, the orchestrator injects `[TONE]` inline; when Epic 27 ships, the injection migrates to a composer section. No conflict — the migration is additive.

## Cross-Epic Dependencies

**Depends on:**
- None. The existing `PromptComposer` and orchestrator are the only inputs.

**Depended on by:**
- Epic 26 (Genre Alignment Axes) — axes `[TONE]` section benefits from composer's section placement but doesn't require it. Soft dependency.
- RAG Lore Retrieval (future) — the composer's lore section becomes the dynamic slot that the `LoreRetriever` interface plugs into. Hard dependency — RAG cannot ship without the composer.
- Any future prompt section (trope promotion, per-character context weighting) — the composer provides the infrastructure.
