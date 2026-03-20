---
story_id: "27-7"
jira_key: "none"
epic: "Epic 27 (no Jira)"
workflow: "tdd"
---
# Story 27-7: Heatmap tool and prompt manifest

## Story Details
- **ID:** 27-7
- **Title:** Heatmap tool and prompt manifest
- **Points:** 2
- **Workflow:** tdd
- **Epic:** 27 (Game Prompt Composer)
- **Stack Parent:** 27-2 (GamePromptComposer core)
- **Status:** setup complete

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-20 10:35:00

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20 | - | - |

## Story Summary

After 27-2 completes the `GamePromptComposer` core, this story delivers inspection tooling that makes prompt composition visible and debuggable.

**FR-6 (Heatmap Tool):** `GamePromptComposer.heatmap(agent_name)` returns a Rich terminal visualization showing:
- Section positions and token counts
- Attention scores using the U-curve model from "Lost in the Middle" (Liu et al. 2023)
- Heat color coding (red/orange/blue for high/moderate/low attention)
- Category summary table with verdicts (WELL-PLACED, attention dip, LOST IN MIDDLE, etc.)

**FR-8 (Prompt Manifest):** `GamePromptComposer.manifest(agent_name)` returns an ordered `list[PromptSection]` from the last composition, enabling programmatic inspection and snapshot testing.

**Accessibility:** Both features accessible via:
- `--heatmap {agent_name}` CLI flag for inspection from shell
- `.heatmap()` and `.manifest()` API methods for in-session debugging

## Acceptance Criteria

### AC1: manifest() API
- [ ] `manifest(agent_name)` returns `list[PromptSection]` in composition order
- [ ] Each section includes: name, category, zone, content, source, tokens
- [ ] Calling `manifest()` before any composition raises appropriate error or returns empty list
- [ ] Token count is non-zero for all sections

### AC2: heatmap() rendering
- [ ] `heatmap(agent_name)` returns a formatted string (not printed)
- [ ] Output includes header with agent name, total tokens, total sections
- [ ] Section rows include: position (Pos), section name, category emoji, tokens, %Tot, size bar, attention score, heat emoji
- [ ] Attention scores computed correctly using U-curve model (section midpoint position)
- [ ] Category summary table below section rows
- [ ] Summary includes: category emoji + name, total tokens, % of prompt, average attention, verdict

### AC3: Heat coloring
- [ ] HIGH attention (0.7+) → 🟥 (red)
- [ ] MODERATE attention (0.40-0.69) → 🟧🟨 (orange/yellow)
- [ ] LOW attention (0-0.39) → 🟩🟦 (green/blue)

### AC4: CLI flag
- [ ] `python -m sidequest --heatmap narrator` composes a system prompt and renders narrator's heatmap
- [ ] `python -m sidequest --heatmap combat` renders combat agent's heatmap
- [ ] `python -m sidequest --heatmap invalid_agent` exits gracefully with error message
- [ ] Flag is mutually exclusive with `--genre` and other game-start flags

### AC5: Correctness & Coverage
- [ ] Manifest and heatmap verified for all four agents (narrator, combat, npc, world_state)
- [ ] Guardrail sections (agency_rules, before_you_respond) marked as WELL-PLACED in summary
- [ ] Genre and state sections in VALLEY zone marked as expected low attention
- [ ] Token estimates consistent across multiple compositions

## Technical Context

### Data Model: PromptSection (from 27-1)
```python
@dataclass
class PromptSection:
    name: str                    # e.g., "agency_rules", "soul_principles"
    category: str                # identity, guardrail, soul, genre, state, action, format
    zone: str                    # primacy, early, valley, late, recency
    content: str
    source: str                  # file path or "inline"
    tokens: int = 0              # estimated after assembly
```

### Attention Model: U-Curve
From "Lost in the Middle" (Liu et al. 2023):
```
Zone        Position    Min Attention
─────────── ─────────── ──────────────
PRIMACY     0-15%       0.80+
EARLY       15-35%      0.55-0.72
VALLEY      35-65%      0.15-0.38
LATE        65-85%      0.48-0.65
RECENCY     85-100%     0.70+
```

The attention score for a section is computed from its **midpoint position** as a percentage of total tokens.

### Section Registry (from 27-2)
The `GamePromptComposer._section_registry` dict stores the manifest for each agent after composition:
```python
self._section_registry[agent_name] = list[PromptSection]
```

Story 27-7 reads from this registry to compute heatmap and manifest outputs.

### Token Estimation
- Rough fallback: ~1 token per 4 characters
- Or: use `tiktoken` if available in the environment
- Store estimate on section during composition, reuse in heatmap

## Implementation Plan

### Phase 1: Red (Tests)
1. Write unit tests for `manifest(agent_name: str) -> list[PromptSection]`
   - Test section order matches composition order
   - Test metadata presence and correctness
   - Test multiple agents return different manifests
   - Test behavior before any composition

2. Write unit tests for `heatmap()` computation
   - Test attention score calculation (U-curve model)
   - Test category bucketing and summary math
   - Test edge cases (zero tokens, single section, large prompt)

3. Write integration tests
   - Compose system prompt for narrator, check manifest and heatmap
   - Snapshot test heatmap output for consistency

4. Write CLI tests
   - Test `--heatmap` flag integration
   - Test invalid agent names
   - Test that heatmap exits cleanly without starting a game session

### Phase 2: Green (Implementation)
1. Implement `manifest(agent_name: str) -> list[PromptSection]` method
   - Returns section list from `_section_registry[agent_name]`
   - Populated by `compose_system_prompt()` (27-2)
   - Raises appropriate error if agent not found or not yet composed

2. Implement `heatmap(agent_name: str) -> str` method
   - Reads manifest for the agent
   - Computes attention score for each section using U-curve model
   - Renders Rich table with all required columns
   - Includes category summary table
   - Returns formatted string (not printed directly)

3. Implement U-curve attention model
   - Zone boundaries and minimum attention scores
   - Compute midpoint position for each section
   - Map position to attention score based on zone

4. Implement Rich table rendering
   - Section rows: Pos, Section, Cat, Tokens, %Tot, Size, Attn, Heat
   - Category summary table below
   - Color coding for heat emoji based on attention

5. Add CLI integration to `main.py`
   - Add `--heatmap {agent_name}` flag to argument parser
   - Make flag mutually exclusive with game-start flags
   - When invoked: instantiate GamePromptComposer, compose system prompt, render heatmap, print, exit

### Phase 3: Refactor
1. Extract U-curve model to separate module if needed
2. Consolidate table rendering logic
3. Optimize token estimation if needed
4. Add documentation and type hints

## Dependencies
- **27-1:** `PromptSection` dataclass already exists
- **27-2:** `GamePromptComposer`, `compose_system_prompt()`, `_section_registry` already implemented
- **Rich library:** Already a project dependency; use for table rendering
- **tiktoken:** Check if available for token estimation (fallback to 1 token per 4 chars)

## Notes
- This is the final story in Epic 27 (stories 27-1 through 27-6 are complete)
- No Jira key — this is a personal project
- TDD workflow: write tests first, then implement
- Focus on making prompt composition visible and debuggable for the developer

## Delivery Findings

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

None noted at setup.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
