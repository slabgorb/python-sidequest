# PRD: Game Prompt Composer

*Eight copies of the same agency rule. SOUL.md principles that never reach the model. A 240-line prompt assembler sitting in the codebase doing nothing.*

## Problem Statement

Game agent prompts are assembled through ad-hoc string concatenation scattered across the orchestrator and four agent modules. This creates three compounding problems:

1. **Rule duplication.** The agency rule ("NEVER write the player character acting, speaking, thinking, or feeling") exists in 8 places: once in each agent's `*_SYSTEM_PROMPT` constant and once in each agent's `prompts.yaml` genre extension. Updating a rule requires editing 8 files — and they've already drifted.

2. **Dead code.** `sidequest/prompt_composer.py` (242 lines) already implements a three-tier rule taxonomy (critical/firm/coherence) with genre pack merge semantics, a `<before-you-respond>` self-check block, and `assemble_system_prompt()`. The orchestrator ignores all of it and does its own string concatenation at L329-372.

3. **SOUL.md is human-only.** The project's core narrative principles (Agency, Living World, Genre Truth, Cost Scales with Drama, Diamonds and Coal) exist in `SOUL.md` but are never injected into agent prompts. The model doesn't know about them. Players experience the consequences when the narrator violates Genre Truth or ignores Diamonds and Coal.

### Secondary problems

- **No attention awareness.** Critical rules can land in the attention valley (middle 30% of the prompt) depending on prompt length, where they get the weakest attention scores.
- **No prompt visibility.** There's no way to inspect what the model actually sees — no manifest, no section breakdown, no token counts.
- **Fragile genre integration.** Genre packs contribute a single string blob per agent. Adding structure (like tone axes, lore sections, trope context) requires more ad-hoc concatenation in the orchestrator.

### SOUL.md Alignment

> **Genre Truth.** Consequences follow the genre pack's tone and lethality.

If Genre Truth never reaches the model, it can't follow it. The composer injects SOUL.md principles as a dedicated prompt section.

> **Tabletop First, Then Better.** Design as a tabletop DM would — then leverage the medium.

A tabletop DM keeps their principles in mind every response. Our agents don't even have access to theirs. The composer fixes this.

## Target User

Same as the main PRD: the game system itself. The prompt composer is infrastructure — operators and players experience its effects through more consistent, genre-truthful narration and fewer agency violations.

**Secondary users:**
- **Genre pack authors** — structured prompt sections instead of opaque string blobs
- **The developer (Keith)** — heatmap tooling for prompt inspection and debugging

## Current Architecture

### Prompt assembly today

```
Orchestrator.__init__ (L329-372):
  for each agent:
    base = agent.*_SYSTEM_PROMPT          # hardcoded constant
    ext = genre_pack.prompts.{agent}      # string blob from prompts.yaml
    prompt = agent.compose_prompt(base, ext)  # appends [GENRE CONTEXT]
    prompt += lore_text                    # appended inline
    prompt += geography_text              # appended inline
    prompt += factions_text               # NPC only, appended inline
```

Four identical `compose_prompt()` functions in four agent modules. Each does the same thing: append `[GENRE CONTEXT]` to the base. No rule taxonomy, no section ordering, no attention model.

### What exists but isn't wired in

`sidequest/prompt_composer.py` — 242 lines of working code:

| Component | What it does | Status |
|-----------|-------------|--------|
| `_BASE_CRITICAL` | 5 agency rules (agency, output-format, no-metagame, end-at-decision, no-invented-history) | Built, unused |
| `_BASE_FIRM` | Per-agent rules (living-world, genre-truth, mechanical-grounding, hook-injection, forward-momentum) | Built, unused |
| `_BASE_COHERENCE` | Per-agent guidelines (detail-weight, brevity, sensory-grounding) | Built, unused |
| `PromptComposer._build_taxonomy()` | Merges base rules with genre pack `rule_tiers` overrides | Built, unused |
| `assemble_system_prompt()` | Builds base + genre context + tiered rules + self-check | Built, unused |
| `_format_before_you_respond()` | WRONG/RIGHT examples + per-rule checklist | Built, unused |

### What doesn't exist yet

| Component | What it needs |
|-----------|--------------|
| `GamePromptComposer` | Wraps `PromptComposer`, adds section registry, SOUL.md parsing, attention-zone placement, lore/state/trope sections |
| `PromptSection` dataclass | Named, categorized, zone-placed section with token estimate |
| SOUL.md parser | Extracts named principles into injectable prompt sections |
| Heatmap renderer | Terminal visualization of section placement and attention scores |
| `compose_turn_message()` | Per-turn message assembly (context + player input), separate from system prompt |

## Solution: GamePromptComposer

A single assembly point for all game agent prompts. Wraps the existing `PromptComposer`, adds attention-aware section placement, SOUL.md injection, manifest/heatmap tooling, and per-turn message composition.

### Section Taxonomy

Every prompt section has a **name**, **category**, and **attention zone**:

```
Zone        Position    Attention    Content
----------- ----------- ------------ --------------------------------
PRIMACY     0-15%       HIGH (0.8+)  Identity, agency rules
EARLY       15-35%      MODERATE     SOUL principles, genre tone
VALLEY      35-65%      LOW (0.15+)  Lore, game state, tropes
LATE        65-85%      RISING       Output format instructions
RECENCY     85-100%     HIGH (0.7+)  Self-check, player input
```

Critical guardrails (agency rules, self-check) occupy **both peaks** of the U-curve — primacy and recency. Even if the model "loses" content in the valley, the agency rules are reinforced at both ends.

### 16 Named Sections (Narrator)

| # | Section | Category | Zone |
|---|---------|----------|------|
| 1 | system_preamble | identity | primacy |
| 2 | agency_rules | guardrail | primacy |
| 3 | role_definition | identity | primacy |
| 4 | soul_principles | soul | early |
| 5 | genre_tone | genre | early |
| 6 | genre_rules | genre | early |
| 7 | narrative_guidelines | identity | early |
| 8 | lore | genre | valley |
| 9 | geography | genre | valley |
| 10 | factions | genre | valley (NPC only) |
| 11 | active_tropes | state | valley |
| 12 | game_state | state | valley |
| 13 | character_context | state | valley |
| 14 | output_format | format | late |
| 15 | before_you_respond | guardrail | recency |
| 16 | user_input | action | recency |

Other agents follow the same structure with role-specific content and omitted sections (e.g., combat agent has no factions section).

### XML Envelope

Sections are wrapped in named XML tags for clear boundary parsing:

```xml
<section name="agency_rules" category="guardrail">
[AGENCY RULES — ABSOLUTE]
NEVER control the player character...
</section>
```

### Agency Rules — Single Source of Truth

The existing `PromptComposer._BASE_CRITICAL` becomes the canonical definition. Agency and self-check `<rule>` tags in `prompts.yaml` become redundant — the composer injects the canonical versions. Genre packs can add rules via `rule_tiers` but cannot override or remove critical rules.

### SOUL.md Integration

SOUL.md uses a consistent format: `**Principle Name.** Description text.` The composer parses this into named principles and injects them as a dedicated section in the EARLY zone. All four agents receive the full set.

### Heatmap Tool

Terminal visualization showing section placement, token counts, and attention scores:

```
  Pos  Section                 Cat  Tokens   %Tot  Attn  Heat
  ─────────────────────────────────────────────────────────────
    0  system_preamble         ID     180   6.3%  0.92  HIGH
  180  agency_rules            GR     120   4.2%  0.83  HIGH
  300  role_definition         ID     150   5.3%  0.72  MED
  ...
 2430  before_you_respond      GR      80   2.8%  0.72  MED
 2510  user_input              ACT     87   3.1%  0.95  HIGH
```

Accessible via `--heatmap` CLI flag or `/heatmap` in-session command.

## Interaction with Existing Systems

### Genre Alignment Axes (Epic 26)

The axes system injects a `[TONE]` section after `[GENRE CONTEXT]`. With the composer, this becomes a named `tone` section in the EARLY zone, placed after `genre_tone`. The composer handles placement; the axes system just provides content. Clean integration.

### Trope Engine

`format_trope_context()` currently produces an `[ACTIVE TROPES]` block injected per-turn. With the composer, this becomes a named `active_tropes` section in the VALLEY zone. The composer can promote high-tension tropes (> 0.8) to the LATE zone for better attention — a "Cost Scales with Drama" application.

### RAG Lore Retrieval (future)

The composer's `lore` section becomes a **dynamic slot**. The `LoreRetriever` interface (static or keyword-based) plugs into the composer's lore section assembly. The composer doesn't know or care which retriever is active.

### Existing PromptComposer

`GamePromptComposer` wraps `PromptComposer` — it doesn't replace it. The three-tier rule taxonomy, genre pack merge semantics, and `<before-you-respond>` block are all preserved. Existing tests continue to pass unchanged.

## Functional Requirements

### FR-1: PromptSection Data Model
Add `PromptSection` dataclass with `name`, `category`, `zone`, `content`, `source`, and `tokens` fields. Categories: identity, guardrail, soul, genre, state, action, format. Zones: primacy, early, valley, late, recency.

### FR-2: GamePromptComposer Core
Create `GamePromptComposer` class that wraps existing `PromptComposer`. Implements `compose_system_prompt(agent_name, game_state)` that builds the full system prompt from named sections in attention-optimal order. Maintains a section registry for manifest/heatmap.

### FR-3: SOUL.md Parser and Injection
Parse `SOUL.md` into named principles. Inject as a dedicated `soul_principles` section in the EARLY zone for all four agents.

### FR-4: Orchestrator Integration
Replace the orchestrator's ad-hoc string concatenation (L329-372) with `GamePromptComposer.compose_system_prompt()`. Replace `_build_agent_context()` with `compose_turn_message()`. Remove the four identical `compose_prompt()` functions from agent modules.

### FR-5: Agency Rule Deduplication
Agency rules defined once in `PromptComposer._BASE_CRITICAL`, injected by the composer. Remove redundant agency/self-check `<rule>` tags from `prompts.yaml`. Genre packs add rules via `rule_tiers` — cannot override critical rules.

### FR-6: Heatmap Tool
Implement `heatmap(agent_name)` method on `GamePromptComposer`. Terminal rendering with Rich showing section positions, token counts, attention scores. Accessible via `--heatmap` CLI flag.

### FR-7: Per-Turn Message Composition
Implement `compose_turn_message(agent_name, player_input, game_state)` for per-turn context assembly. Dynamic sections (game state, character context, tropes, lore) are fresh each turn. Static sections (identity, rules, soul) remain in the system prompt.

### FR-8: Prompt Manifest
Implement `manifest(agent_name)` method returning the ordered list of `PromptSection` objects from the last composition. Enables programmatic inspection and testing of prompt structure.

## Non-Functional Requirements

NFR-1: **Backward Compatibility** — Prompt output must be functionally equivalent to current string concatenation. Verified by snapshot tests comparing old vs. new assembled prompts.

NFR-2: **No Latency Impact** — Prompt composition must add < 5ms to session init. Section assembly is pure string manipulation — no API calls.

NFR-3: **Genre Pack Compatibility** — Existing `prompts.yaml` format works unchanged. Structured `prompts_v2.yaml` format is optional (future).

NFR-4: **Token Budget Awareness** — Composer should warn (log) when total system prompt exceeds a configurable threshold (default: 4000 tokens). Valley content growing unchecked degrades attention quality.

## Story Breakdown

| # | Story | Points | Deps | Notes |
|---|-------|--------|------|-------|
| 1 | **PromptSection model + section registry** — dataclass, categories, zones, registry on GamePromptComposer | 2 | None | Foundation |
| 2 | **GamePromptComposer core + system prompt assembly** — wraps PromptComposer, compose_system_prompt(), attention-zone ordering | 5 | 1 | Core logic — largest story |
| 3 | **SOUL.md parser and injection** — parse principles, inject as soul_principles section in EARLY zone | 2 | 2 | New capability |
| 4 | **Orchestrator integration** — replace ad-hoc concat with composer, remove 4x compose_prompt(), migrate lore/geography/factions injection | 3 | 2 | Wiring — high-risk refactor |
| 5 | **Agency rule deduplication** — remove redundant rules from prompts.yaml and agent base prompts, verify single-source injection | 2 | 4 | Cleanup |
| 6 | **Per-turn message composition** — compose_turn_message() for dynamic sections (state, characters, tropes, player input) | 3 | 4 | Completes the composer |
| 7 | **Heatmap tool + prompt manifest** — Rich terminal rendering, --heatmap CLI flag, manifest() API | 2 | 2 | Developer tooling |

**Total: 19 points across 7 stories.**

### Critical Path: Stories 1 → 2 → 4 (10 points)

The core pipeline: define sections, build the composer, wire it into the orchestrator. After these three, the system works with the new assembly path.

### Value Add: Stories 3, 5, 6, 7 (9 points)

SOUL.md injection (3) and agency deduplication (5) deliver the headline benefits. Per-turn composition (6) completes the composer's API. Heatmap (7) is developer tooling.

## Non-Goals

- **prompts_v2.yaml structured format.** Genre packs continue using the current `prompts.yaml` format. A structured alternative is future work.
- **Automatic attention optimization.** The composer places sections by zone but doesn't dynamically reorder based on content length. Manual zone assignment is sufficient.
- **RAG lore retrieval.** The composer's lore section becomes RAG-ready (dynamic slot), but implementing the retriever is a separate epic. The design doc (`docs/adr-rag-lore-retrieval.md`) is ready when we are.
- **Token budget enforcement.** The composer warns but doesn't truncate or drop sections. Budget enforcement is a future concern.
- **Per-character prompt variation.** All PCs share the same agent prompts. Per-character prompt customization is not in scope.

## Success Metrics

- **Zero rule duplication** — agency rules defined in exactly 1 place, injected by the composer
- **SOUL.md principles reach all agents** — verified by manifest inspection
- **Agency rules in both U-curve peaks** — primacy and recency zone placement confirmed by heatmap
- **Prompt output parity** — snapshot tests confirm functional equivalence with current assembly
- **Developer can inspect any prompt** — `--heatmap` shows section breakdown for any agent

## Open Questions

1. **System prompt vs per-turn boundary.** The design doc proposes sections 1-7 + 14 as static (system prompt) and 8-13 + 15-16 as dynamic (per-turn). This means `before_you_respond` moves to per-turn messages. Is that the right split, or should the self-check stay in the system prompt for stronger persistence?

2. **Token budget threshold.** What's the right default warning threshold? The current narrator prompt is ~2800 tokens. 4000 seems reasonable as a ceiling before attention quality degrades.

3. **Trope promotion.** Should high-tension tropes (> 0.8) be promoted from VALLEY to LATE zone? This is architecturally clean ("Cost Scales with Drama") but changes prompt structure mid-session.

4. **Sync pipeline interaction.** The `--sync-pipeline` debug flag already exists. Should `--heatmap` be a separate flag or combined into a `--debug` mode?
