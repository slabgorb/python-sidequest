# Epic 37: Ability Validation — Keep Players Honest

## Overview

Players can currently claim any action ("I fly") with zero mechanical enforcement. The narrator has no structured ability data to check against — validation is pure LLM honor system via prompt instructions. This epic wires the existing progression data (abilities_by_tier in genre pack progression.yaml) into narrator and combat agent context, and enforces genre-truthful responses.

The first half (37-1 through 37-4) is complete: `known_abilities` exists on the Character model, abilities_by_tier exists in genre pack progression schema, abilities are populated on character creation, and the narrator agent receives ability context. The remaining stories (37-5 through 37-12) wire combat, banned_spells, advancement updates, Discord announcements, prompt updates, and behavioral/unit tests.

**Priority:** P1
**Repo:** sidequest
**Stories:** 12 (35 points) — 4 done (12pts), 8 remaining (23pts)

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **SOUL.md** | Genre Truth principle — "Consequences follow the genre pack's tone and lethality" |
| **ADR: Unified Character Model** (`docs/adr-unified-character-model.md`) | Character model structure, `known_abilities` field placement |
| **Epic 37 YAML** (`sprint/epic-37.yaml`) | Full story list, design decisions, context blocks |
| **37-1 session archive** (`sprint/archive/37-1-session.md`) | Implementation details for `known_abilities` field |

## Background

### The Problem

Genre packs define per-tier abilities in `progression.yaml` (e.g., Air tier_0 has "Enhanced leap", tier_1 has "Glide", tier_2 has "True flight"). This data exists but was never surfaced to any agent. When a player says "I fly," the narrator has no structured way to know whether the character can actually fly — it relies entirely on prompt instructions and LLM judgment.

### What's Already Done (37-1 through 37-4)

- **37-1:** `known_abilities: list[str]` added to Character model at `sidequest/game/character.py:142`
- **37-2:** `abilities_by_tier` added to genre pack progression schema
- **37-3:** Character creation populates `known_abilities` from genre pack progression data
- **37-4:** Narrator agent receives ability context — `sidequest/agents/narrator.py:149` injects ability bullets into narrator prompt when `character.known_abilities` is non-empty

### What Remains (37-5 through 37-12)

The wiring half: combat agent integration, banned_spells injection, advancement updates, Discord announcements, prompt hardening, and comprehensive test coverage.

### Design Decisions

1. **Failures are narrated in-fiction** — "Gravity, unmoved by your confidence, returns you to the ground" — never system error messages. The world always responds.
2. **Combat is strict** (mechanical stakes), **narrative is Rule-of-Cool flexible** (degraded success allowed for near-misses).
3. `banned_spells` already exists on `GenreRules` at `sidequest/genre/models.py:106` but is never consulted by any agent.
4. `custom_rules` is already formatted by prompt_composer (`sidequest/prompt_composer.py:653`) — this pattern can be reused for ability/spell injection.

## Technical Architecture

### Key Files

| File | Role | Status |
|------|------|--------|
| `sidequest/game/character.py:142` | `known_abilities: list[str]` field | Done (37-1) |
| `sidequest/agents/narrator.py:149` | Injects ability bullets into narrator prompt | Done (37-4) |
| `sidequest/agents/combat.py` | Combat agent — needs `known_abilities` injection (37-5) |
| `sidequest/genre/models.py:106` | `banned_spells: list[str]` on GenreRules — needs wiring (37-6) |
| `sidequest/orchestrator.py` | Coordinates agents — where advancement triggers fire (37-7, 37-8) |
| `sidequest/prompt_composer.py` | Prompt assembly — `_fmt_custom_rules()` pattern for reuse |
| `sidequest/game/progression.py` | Progression logic — tier advancement, ability resolution |
| `genre_packs/*/progression.yaml` | Source of truth for abilities_by_tier |

### Data Flow

```
genre_pack/progression.yaml
  → GenrePackLoader → ProgressionConfig.abilities_by_tier
    → Character creation: populates known_abilities from tier_0
    → Tier advancement: adds new abilities from next tier
      → Narrator agent: receives ability list in prompt context
      → Combat agent: receives ability list + banned_spells (TODO)
      → Discord: announces new abilities on advancement (TODO)
```

### Wiring Pattern

The narrator wiring (37-4) established the pattern at `sidequest/agents/narrator.py:149`:
```python
if character.known_abilities:
    ability_bullets = "\n".join(f"- {a}" for a in character.known_abilities)
    # injected into narrator system prompt
```

Combat agent (37-5) and banned_spells (37-6) should follow this same injection pattern. The prompt_composer's `_fmt_custom_rules()` at line 653 shows how genre pack data is formatted for prompt sections.

## Cross-Epic Dependencies

**Depends on:**
- Epic 3 (Character Model) — provides the Character class and ProgressionState
- Genre pack system — provides progression.yaml with abilities_by_tier data

**Depended on by:**
- Epic 32-17 (Narrator continuity drift) — ability enforcement reduces narrator drift
- Future combat epic — mechanical combat needs ability validation as prerequisite
