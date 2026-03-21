# ADR: SOUL.md as Machine-Readable Design Principles

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Game AI agents need consistent behavioral guardrails — player agency, world consistency, tonal fidelity. These principles were initially scattered across individual agent system prompts, leading to drift: the narrator's agency rule might say one thing, the combat agent's version another.

The project needed a single source of truth for principles that apply to ALL agents, parseable by both humans and code.

## Decision

**SOUL.md is both a human-readable design document and a machine-parsed prompt component.** A dedicated parser (`sidequest/soul.py`) extracts bold-header paragraphs into `SoulPrinciple` objects, cached via `lru_cache`. The `GamePromptComposer` injects these into every agent's system prompt in the EARLY attention zone.

### The Seven Principles

| Principle | Enforcement Mechanism |
|-----------|----------------------|
| **Agency** | Critical rule in prompt composer + "THE TEST" in before-you-respond block |
| **Living World** | Firm rule for narrator and world_state agents |
| **Genre Truth** | Firm rule + genre pack `rule_tiers` override system |
| **Tabletop First, Then Better** | Architectural pattern — Orchestrator coordinates like a DM |
| **Cost Scales with Drama** | RenderTier step counts, MusicDirector play/no-play, AudioInterpreter intensity |
| **Diamonds and Coal** | `narrative_weight` field on items, detail-weight coherence rule |
| **The Test** | Hard-coded verification in before-you-respond XML block |

### Injection Flow

```
SOUL.md (file)
  → soul.py parse_soul_principles() [lru_cache]
  → SoulPrinciple objects
  → GamePromptComposer._get_soul_content()
  → PromptSection(zone=EARLY, category=SOUL)
  → Every agent system prompt
```

The EARLY zone ensures principles land in a high-attention position — they're read before genre rules, game state, or user input.

### The Before-You-Respond Block

The prompt composer appends a `<before-you-respond>` XML block to every agent prompt. This block:

1. Lists all critical rules for the agent to verify against
2. Includes "THE TEST" — the agency principle stated as a hard verification step
3. Provides WRONG/RIGHT examples so the agent can self-check
4. Acts as the final attention anchor (LATE zone)

This is a prompt engineering pattern where the principle appears twice: once in EARLY zone (sets context), once in LATE zone (enforces at generation time).

## Alternatives Considered

**1. Hardcode principles in each agent's system prompt**
Rejected. Leads to drift between agents. Changes require editing 4+ files.

**2. YAML/JSON configuration file**
Rejected. SOUL.md is meant to be read by humans too — it's a design document, not just config. Markdown preserves readability.

**3. Inject principles only where relevant (e.g., Agency only in narrator)**
Rejected. All principles apply to all agents. Agency violations can happen in combat agent responses. Genre truth applies to NPC dialogue. Universal injection is correct.

## Consequences

**Positive:**
- Single source of truth — edit SOUL.md, all agents update
- Human-readable AND machine-parseable
- Cached parsing — zero cost after first load
- Dual-zone injection (EARLY + LATE) maximizes principle adherence
- Test coverage verifies all agents receive agency rules

**Negative:**
- Token cost: ~200 tokens per agent per call for SOUL content
- Parsing depends on SOUL.md formatting (bold headers) — format changes could break parser
- All principles injected always, even when irrelevant to current turn (mitigated by RAG lore retrieval reducing other content)
