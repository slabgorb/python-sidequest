# ADR: Intent-Based Agent Routing via LLM Classifier

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

SideQuest has multiple specialist agents (narrator, combat, NPC, world_state). Each player input needs to reach the right agent. "I swing my sword at the goblin" goes to combat. "I ask the innkeeper about rumors" goes to NPC. "I examine the strange runes" goes to narrator.

This routing decision requires understanding natural language intent, game context, and current state (e.g., are we in combat? is there an NPC present?).

## Decision

**An LLM-based IntentRouter classifies each player input into one of seven intent categories, which map to agent assignments.**

### Intent Categories

| Intent | Routed To | Triggers |
|--------|-----------|----------|
| `combat` | Combat Agent | Attacks, spells, tactical actions |
| `dialogue` | NPC Agent | Speaking to characters, persuasion |
| `exploration` | Narrator Agent | Moving, searching, investigating |
| `examine` | Narrator Agent | Looking closely, inspecting objects |
| `inventory` | World State Agent | Checking items, equipping |
| `world_query` | World State Agent | Asking about game mechanics, rules |
| `meta` | Narrator Agent | Out-of-character questions, help |

### Why LLM Classification, Not Rules

**Rejected: Keyword matching.** "I attack" → combat seems simple, but "I attack the argument he's making" should route to NPC (dialogue/persuasion). Natural language is ambiguous.

**Rejected: Regex patterns.** Same problem — rigid patterns miss context. "I draw my sword" in combat means attack; in a social scene it means threatening behavior (NPC agent).

**Accepted: LLM classifier.** A lightweight Claude call that receives the player input AND current game state (in combat? NPCs present? location?) and returns a single intent classification. The game state context resolves ambiguity that the text alone can't.

### Implementation Pattern

```python
class IntentRouter:
    async def classify(self, player_input: str, game_state: GameState) -> Route:
        prompt = self._build_classification_prompt(player_input, game_state)
        result = await self._call_claude(prompt)
        return self._parse_route(result)
```

The classification prompt includes:
- The player input
- Whether combat is active (`game_state.combat.in_combat`)
- NPCs present in the scene
- Current location
- A structured instruction to return exactly one intent category

### Cost-Aware Routing

The router is on the critical path (see ADR: Background-First Pipeline) — the player waits for it. It uses a lightweight prompt designed for fast classification (~1-2s). This is acceptable because:
- It runs once per turn (not per agent)
- The result determines ALL downstream agent work
- Misrouting is worse than a 1-second delay

### Multi-Agent Future

The current router picks ONE primary agent. The Orchestrator then always runs the world_state agent as a secondary (for JSON patches). Future work may allow the router to select multiple primary agents for complex inputs ("I attack the goblin while asking my companion to heal me" → combat + NPC).

## Consequences

**Positive:**
- Handles natural language ambiguity that keyword/regex cannot
- Context-aware — same text routes differently based on game state
- Easy to extend — add a new intent category without changing routing logic
- Single classification call replaces what would otherwise be multiple heuristic checks

**Negative:**
- LLM call on the critical path adds ~1-2s latency per turn
- Classification errors send the player to the wrong agent — misrouted turns feel off
- The router's Claude call has its own token cost (mitigated by Max subscription)
- Debugging misroutes requires inspecting the router's prompt + response
