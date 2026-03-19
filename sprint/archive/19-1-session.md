---
story_id: "19-1"
jira_key: "none"
epic: "19"
workflow: "tdd"
---

# Story 19-1: Wire PromptComposer rule taxonomy into agent prompts

## Story Details

- **ID:** 19-1
- **Epic:** 19 (Integration Wiring Catch-Up)
- **Jira Key:** none
- **Workflow:** tdd
- **Points:** 5
- **Stack Parent:** none (standalone)
- **Repo:** sidequest
- **Branch:** feat/19-1-wire-prompt-composer-taxonomy

## Story Description

Implement the three-tier rule enforcement taxonomy (critical/firm/coherence) with XML tags in agent system prompts. Add `<before-you-respond>` self-check blocks. Wire through PromptComposer so genre packs can override/extend rules.

### Subtasks

1. Define rule schema in prompts.yaml
2. Add critical rules for all agents (agency, output-format, no-metagame)
3. Add firm rules per agent (living-world, genre-truth, mechanical-grounding)
4. Add coherence guidelines (detail-weight, brevity, sensory-grounding)
5. Implement `<before-you-respond>` self-check block assembly

## Current System Context

### Existing Prompts Structure

**Location:** `genre_packs/low_fantasy/prompts.yaml`

The prompts.yaml file already defines narrative context for each agent:
- `narrator:` — Main storytelling voice
- `combat:` — Combat-specific guidelines
- `npc:` — NPC dialogue and interaction
- `world_state:` — World state evolution and management

Current agents use simple XML rule blocks like:
```xml
<rule name="agency">
  NEVER write the player character acting, speaking, thinking, or feeling...
</rule>
<rule name="self-check">
  Before returning: if your response includes the player doing something...
</rule>
```

### Agent System Prompts

**Location:** `sidequest/agents/` (narrator.py, combat.py, npc.py, world_state.py)

Each agent defines:
- `{AGENT}_SYSTEM_PROMPT` constant with static prompt text
- `compose_prompt(base: str, genre_extension: str)` function that appends genre context

Example from narrator.py:
```python
NARRATOR_SYSTEM_PROMPT = """..."""  # Static prompt
def compose_prompt(base: str, genre_extension: str) -> str:
    if not genre_extension or not genre_extension.strip():
        return base
    return f"{base}\n\n[GENRE CONTEXT]\n{genre_extension}"
```

### Orchestrator Integration

**Location:** `sidequest/orchestrator.py` line ~329

System prompts are loaded into a dict:
```python
self._system_prompts = {
    "narrator": NARRATOR_SYSTEM_PROMPT,
    "combat": COMBAT_SYSTEM_PROMPT,
    "npc": NPC_SYSTEM_PROMPT,
    "world_state": WORLD_STATE_SYSTEM_PROMPT,
}
```

Prompts are accessed when spinning up agent sessions.

### Genre Pack Loader

**Location:** `sidequest/genre/loader.py`

GenrePackLoader loads prompts.yaml from genre packs, exposing genre-specific narrative context.

### SOUL.md — Guidance Rules

**Location:** `SOUL.md`

Defines the core agent rules:
- **Agency** — Player controls their character
- **Living World** — NPCs act independently
- **Genre Truth** — Match consequences to genre tone
- **Diamonds and Coal** — Detail signals importance
- **The Test** — Self-check rule: never write player actions they didn't request

## Three-Tier Rule Taxonomy

The story requires implementing these tiers:

### Critical Rules
Essential safety guardrails that prevent breaking the system. All agents must enforce.
- **agency** — Never puppeteer the player character
- **output-format** — Follow expected response structure (no metagame, no system queries)
- **no-metagame** — Never reference the system, mechanics, or testing state to player

### Firm Rules
Agent-specific constraints that enforce consistency and genre coherence.
- **living-world** (narrator, world_state) — NPCs act independently between scenes
- **genre-truth** (combat, narrator) — Match consequences to low-fantasy tone
- **mechanical-grounding** (combat, npc) — All mechanical references must be valid

### Coherence Guidelines
Optimization hints for response quality without hard constraints.
- **detail-weight** (narrator, npc) — Match description depth to narrative significance
- **brevity** (all) — Keep responses concise unless drama demands else
- **sensory-grounding** (narrator, combat) — Ground descriptions in sensory detail

## Workflow Tracking

**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-19T12:47:45Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T12:46:32Z | 2026-03-19T12:47:45Z | 1m 13s |
| red | 2026-03-19T12:47:45Z | - | - |

## Development Plan

### Phase 1: Red (TDD)
1. Write tests for rule taxonomy structure
   - Test that critical/firm/coherence tiers can be defined in prompts.yaml
   - Test that PromptComposer can load and merge rule tiers
   - Test that `<before-you-respond>` blocks are assembled correctly
2. Write tests for system prompt composition
   - Test that narrative agents include all tier levels
   - Test that genre pack overrides work
   - Test XML structure validation

### Phase 2: Green (Implementation)
1. Update prompts.yaml schema to support rule tiers
   ```yaml
   narrator:
     tone: "..."
     rules:
       critical:
         - { name: "agency", text: "..." }
       firm:
         - { name: "living-world", text: "..." }
       coherence:
         - { name: "detail-weight", text: "..." }
   ```

2. Create PromptComposer.assemble_system_prompt() method
   - Load base prompt
   - Merge critical rules (all agents)
   - Merge agent-specific firm rules
   - Add coherence guidelines
   - Assemble `<before-you-respond>` self-check block

3. Update agent compose_prompt() functions
   - Call PromptComposer.assemble_system_prompt()
   - Inject genre pack rules and extensions

4. Wire into orchestrator initialization
   - Load genre pack's PromptComposer
   - Call assemble_system_prompt() for each agent
   - Use result as system prompt in agent sessions

### Phase 3: Architect (Spec Check)
- Verify rule taxonomy matches SOUL.md guidance
- Verify `<before-you-respond>` blocks are clear and actionable
- Verify genre pack override/extension mechanism works as expected

### Phase 4: Reviewer (Code Review)
- Test coverage for rule assembly
- Prompt quality and clarity
- Integration with agent initialization

## Delivery Findings

No upstream findings at this time.

## Sm Assessment

5-point story, biggest in Epic 19. Wires PromptComposer rule taxonomy (critical/firm/coherence tiers) into all 4 agent prompts with genre pack override support. TDD workflow.

## Design Deviations

No deviations recorded at this time.