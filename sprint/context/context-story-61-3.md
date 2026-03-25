---
parent: context-epic-61.md
workflow: tdd
---

# Story 61-3: Engagement multiplier — scale trope progression by player engagement

## Business Context

Currently `tick_passive_progression()` advances all active tropes at a flat per-turn rate (e.g., 0.01 per turn). This means early-game players (no quests, no relationships, no trope involvement) and late-game players (many threads, driving their own story) get the same world pacing. Early-game players need the world to be more active; late-game players are driving themselves.

The engagement multiplier scales trope progression inversely with player engagement: low engagement = faster progression (world pushes harder, escalation beats fire sooner), high engagement = slower progression (world eases off).

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/game/state.py` — add `compute_engagement_multiplier()` function; modify `tick_passive_progression()` to accept optional `engagement_multiplier: float = 1.0` parameter
  - `sidequest/orchestrator.py` — compute multiplier before calling `tick_passive_progression()`, pass it through

- **Engagement signal (simple heuristic):**
  ```python
  def compute_engagement_multiplier(state: GameState) -> float:
      signals = []
      # Active quests (3+ = fully engaged on this axis)
      active_quests = sum(1 for v in state.quest_log.values() if v == "active")
      signals.append(min(active_quests / 3.0, 1.0))
      # Active trope involvement (2+ = engaged)
      active_tropes = len(state.get_active_tropes())
      signals.append(min(active_tropes / 2.0, 1.0))
      # Relationship depth (3+ = engaged)
      relationships = sum(len(char.relationships) for char in state.characters)
      signals.append(min(relationships / 3.0, 1.0))

      engagement = sum(signals) / len(signals) if signals else 0.0
      return 3.0 - (2.5 * engagement)  # Range: 0.5x to 3.0x
  ```

- **Integration point:** `tick_passive_progression()` already multiplies `passive_progression.rate_per_turn`. The multiplier is applied to that rate: `effective_rate = rate_per_turn * engagement_multiplier`.

- **Do NOT touch:**
  - Trope activation logic (world_state agent handles this)
  - `check_escalation_beats()` — it just checks thresholds, progression rate changes handle the rest
  - The multiplier thresholds (3 quests, 2 tropes, 3 relationships) are design knobs — implement them but expect tuning

## Scope Boundaries

**In scope:**
- `compute_engagement_multiplier()` function
- Modified `tick_passive_progression()` signature
- Orchestrator integration
- Tests: multiplier = 3.0 with empty state, multiplier = 0.5 with rich state, progression rate scales correctly

**Out of scope:**
- Scene directive (61-1)
- Faction agenda visibility filtering by engagement (61-5)

## Acceptance Criteria

- [ ] `compute_engagement_multiplier()` returns 3.0 when state has no quests, tropes, or relationships
- [ ] Returns ~0.5 when state has 3+ quests, 2+ active tropes, 3+ relationships
- [ ] `tick_passive_progression()` accepts `engagement_multiplier` parameter (default 1.0)
- [ ] Effective progression rate = base rate * multiplier
- [ ] Orchestrator computes and passes multiplier on each turn
- [ ] Existing behavior unchanged when multiplier is 1.0 (backward compatible)
