---
story_id: "5-10"
jira_key: "SKIP"
epic: "5"
workflow: "tdd"
---
# Story 5-10: Memory Manager — 80GB Context Budget Allocation

## Story Details
- **ID:** 5-10
- **Epic:** 5 (Wiring: Connect All Built Subsystems)
- **Workflow:** tdd
- **Repos:** sidequest
- **Stack Parent:** none (independent story)

## Problem Statement

The game loop coordinates 6+ Claude agents (Narrator, Combat, NPC, World State, MusicDirector, ArtDirector) on an M3 Max with 128GB RAM and 80GB ML allocation budget. Current implementation doesn't manage context budget strategically:

1. **Agent prompts grow unbounded** — as game history accumulates, system prompts + session context balloon without eviction
2. **World state snapshots not pruned** — full game state JSON appended to every prompt, including 3000-turn histories
3. **Session memory not bucketed** — no distinction between "critical" context (recent turns, current character state) and "archival" (old NPC encounters, obsolete world facts)
4. **NPC registry bloats** — all NPCs from all prior sessions loaded into NPC agent prompt
5. **No fallback strategy** — when context budget exhausted, game crashes rather than gracefully degrading

## Design Goals

Build a `MemoryManager` that:

1. **Allocates budget to each agent** — fixed slices per agent (e.g., narrator gets 12GB, combat gets 8GB, etc.)
2. **Prioritizes recent context** — last N turns stay resident, older turns evicted via sliding window
3. **Snapshots world state** — compress full GameState to a summary every M turns, keep only summary in context after that
4. **Tiers NPC registry** — "active" NPCs (encountered last 20 turns) stay in context, "archived" NPCs moved to disk
5. **Detects budget pressure** — warn at 70%, start eviction at 85%, emergency compress at 95%
6. **Graceful degradation** — if budget exhausted, keep game playable (shorter histories, summarized state) not crash

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16 | 2026-03-16 | - |
| red | 2026-03-16 | 2026-03-16 | - |
| green | 2026-03-16 | 2026-03-16 | - |
| review | 2026-03-16 | 2026-03-16 | - |
| finish | 2026-03-16 | - | - |

## Delivery Findings

No upstream findings.

## Design Deviations

None yet.

## Implementation Notes

### Core Components

**MemoryManager class** (`sidequest/game/memory_manager.py`)
- Tracks usage per agent and total budget
- Implements LRU eviction policy for turn history
- Manages snapshot creation and archival

**BudgetConfig** (Pydantic model)
- Per-agent limits (narrator, combat, npc, world_state, music, art)
- Eviction thresholds (warning, active, emergency)
- Snapshot frequency (every N turns)
- NPC registry tiers

**Integration points**
- `Orchestrator.run()` — call `memory_manager.pre_turn()` / `post_turn()` to track budgets
- `OrchestratorSession.compose_context()` — use memory manager to build context with eviction applied
- `GameState.save()` — trigger snapshots when memory pressure detected
- `NPCAgent.compose_prompt()` — use tiered registry instead of full NPC list

### Testing Strategy

1. **Unit tests** — MemoryManager budget tracking, eviction logic, snapshot format
2. **Integration tests** — Full game loop with memory tracking, verify context sizes stay within budget
3. **Benchmark** — Run a 50-turn session with memory manager, measure memory pressure curve, verify graceful degradation
4. **Manual play** — 2-3 hour session to feel the experience under realistic load

## Acceptance Criteria

- [ ] MemoryManager tracks per-agent context size (tokens or chars)
- [ ] Budget pressure warnings logged at 70%, 85%, 95%
- [ ] Turn history eviction working (older turns removed, recent kept)
- [ ] World state snapshots created every 10 turns
- [ ] NPC registry split into active/archived tiers
- [ ] Game loop stable for 50+ turn session without budget exhaustion
- [ ] All unit tests pass
- [ ] Manual play test completes without degradation warnings below 80% budget
