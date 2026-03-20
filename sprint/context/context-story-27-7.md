---
parent: context-epic-27.md
workflow: tdd
---

# Story 27-7: Heatmap tool and prompt manifest

## Business Context

After 27-2 completes the `GamePromptComposer` core and system prompt assembly, this story delivers the inspection tooling that makes prompt composition visible and debuggable.

The problem: once prompts are assembled by the composer, there's no way to verify:
- Which sections landed where in the attention curve
- How many tokens each section consumed
- Whether critical rules (agency_rules, before_you_respond) actually occupy the U-curve peaks where they get high attention
- What the manifest of sections looks like for a given agent

**FR-6 (Heatmap Tool):** `GamePromptComposer.heatmap(agent_name)` returns a Rich terminal visualization with:
- Section positions (token offset)
- Token counts per section
- Attention scores using the U-curve model from "Lost in the Middle" (Liu et al. 2023)
- Heat color coding (high/medium/low attention)
- Category summary table showing verdict (WELL-PLACED, attention dip, LOST IN MIDDLE, etc.)

**FR-8 (Prompt Manifest):** `GamePromptComposer.manifest(agent_name)` returns an ordered `list[PromptSection]` from the last composition. Each `PromptSection` includes name, category, zone, content, source, and token count. Enables programmatic inspection and snapshot testing of prompt structure.

**Accessibility:** Both features accessible via:
- `--heatmap {agent_name}` CLI flag for inspection from shell
- `.heatmap()` and `.manifest()` API methods for in-session debugging

The developer (Keith) uses this to verify that section placement matches the design doc's attention zones and to catch regressions when prompt content changes.

## Technical Guardrails

### Data Model: PromptSection (from 27-1)

Already defined by story 27-1:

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

From "Lost in the Middle" (Liu et al. 2023), adapted in Pennyfarthing `heatmap.py`:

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

### Token Estimation

Use the same estimation logic as the rest of the codebase (if available) or a simple fallback:
- Rough: ~1 token per 4 characters
- Or: use `tiktoken` if available in the environment
- Store estimate on section during composition, reuse in heatmap

### Section Registry

The `GamePromptComposer._section_registry` dict (from 27-2) stores the manifest for each agent after composition:

```python
self._section_registry[agent_name] = list[PromptSection]
```

Story 27-7 reads from this registry to compute heatmap and manifest outputs.

### Heatmap Rendering with Rich

Use the `rich` library (already a project dependency) to render the heatmap table:

- **Column headers:** Pos, Section, Cat, Tokens, %Tot, Size (bar chart), Attn, Heat
- **Color coding:** Red (HIGH), Orange/Yellow (MODERATE), Green/Blue (LOW)
- **Category summary table** below the section rows, showing:
  - Category name + emoji icon
  - Total tokens and % of prompt
  - Average attention score
  - Verdict: WELL-PLACED, attention dip, LOST IN MIDDLE, etc.

Output example (from design doc):

```
═══════════════════════════════════════════════════════════════════════════════
  NARRATOR AGENT HEAT MAP — Section-by-Section with Attention Model
  Total: ~2,847 tokens across 16 sections
═══════════════════════════════════════════════════════════════════════════════

  Pos  Section                      Cat  Tokens   %Tot  Size             Attn  Heat
  ──────────────────────────────────────────────────────────────────────────────
    0  system_preamble              🆔     180   6.3%  ███░░░░░░░░░░░░  0.92  🟥🟥🟥
  180  agency_rules                 🛑     120   4.2%  ██░░░░░░░░░░░░░  0.83  🟥🟥🟥
  ...
 2430  before_you_respond           🛑      80   2.8%  █░░░░░░░░░░░░░░  0.72  🟧🟧🟧
 2510  ──── per-turn message ────
 2510  context_block                📋     250   8.8%  ████░░░░░░░░░░░  0.82  🟥🟥🟥
 2760  user_input                   ⚡      87   3.1%  █░░░░░░░░░░░░░░  0.95  🟥🟥🟥

  CATEGORY SUMMARY:
  ──────────────────────────────────────────────────────────────
  Category       Tokens  % Total  Avg Attn  Verdict
  identity 🆔      510    17.9%     0.62    WELL-PLACED ✓
  guardrail 🛑     200     7.0%     0.78    WELL-PLACED ✓  ← agency in primacy + recency
  soul 💎          280     9.8%     0.55    attention dip ⚠️
  genre 🎭         820    28.8%     0.25    LOST IN MIDDLE — acceptable (backgrounding info)
  state 📋         850    29.9%     0.35    attention dip ⚠️ — expected for context
  format 📝        100     3.5%     0.48    attention dip ⚠️
  action ⚡          87     3.1%     0.95    WELL-PLACED ✓
```

## Scope Boundaries

### In Scope

1. **`manifest(agent_name: str) -> list[PromptSection]` method**
   - Returns section list from `_section_registry[agent_name]`
   - Populated by `compose_system_prompt()` (27-2)
   - Each section includes all metadata: name, category, zone, tokens, source
   - Testable via snapshot tests

2. **`heatmap(agent_name: str) -> str` method**
   - Reads manifest for the agent
   - Computes attention score for each section using U-curve model
   - Renders Rich table with Pos, Section, Cat, Tokens, %Tot, Size, Attn, Heat columns
   - Includes category summary table
   - Returns formatted string (not printed directly)

3. **CLI integration: `--heatmap {agent_name}` flag**
   - Added to `main.py` argument parser
   - When invoked: instantiate a `GamePromptComposer`, compose a dummy system prompt, render heatmap, print, exit
   - Useful for quick inspection without running a full game session

4. **Tests**
   - Test `manifest()` returns correct section order and metadata
   - Test `heatmap()` output contains all sections with correct positions and attention scores
   - Snapshot test the heatmap rendering for one agent (e.g., narrator)
   - Test that U-curve attention model is correctly applied

### Out of Scope

- **Per-turn heatmap:** The heatmap tool shows the **system prompt composition** only. Per-turn message sections (game_state, character_context, user_input) are mentioned in the output for context but not the focus of analysis. (Future work: extend to per-turn messages.)
- **Interactive heatmap:** No REPL or real-time prompt editing. The heatmap is static inspection only.
- **Trope promotion:** The story description mentions trope-driven section reordering (story 27-6 context). Not included here.
- **Token budget enforcement:** The composer can warn if prompts exceed a threshold (PRD FR-N), but enforcement (truncation, dropping sections) is not in this story.

## AC Context

### From 27-2 (GamePromptComposer Core)

Story 27-7 depends on 27-2 for:
- `GamePromptComposer` class and `_section_registry` dict
- `compose_system_prompt()` method that populates the registry
- `PromptSection` dataclass (from 27-1)

### Acceptance Criteria

**AC1: manifest() API**
- [ ] `manifest(agent_name)` returns `list[PromptSection]` in composition order
- [ ] Each section includes: name, category, zone, content, source, tokens
- [ ] Calling `manifest()` before any composition raises appropriate error or returns empty list
- [ ] Token count is non-zero for all sections

**AC2: heatmap() rendering**
- [ ] `heatmap(agent_name)` returns a formatted string (not printed)
- [ ] Output includes header with agent name, total tokens, total sections
- [ ] Section rows include: position (Pos), section name, category emoji, tokens, %Tot (percentage), size bar, attention score, heat emoji
- [ ] Attention scores computed correctly using U-curve model (section midpoint position)
- [ ] Category summary table below section rows
- [ ] Summary includes: category emoji + name, total tokens, % of prompt, average attention, verdict

**AC3: Heat coloring**
- [ ] HIGH attention (0.7+) → 🟥 (red)
- [ ] MODERATE attention (0.40-0.69) → 🟧🟨 (orange/yellow)
- [ ] LOW attention (0-0.39) → 🟩🟦 (green/blue)

**AC4: CLI flag**
- [ ] `python -m sidequest --heatmap narrator` composes a system prompt and renders narrator's heatmap
- [ ] `python -m sidequest --heatmap combat` renders combat agent's heatmap
- [ ] `python -m sidequest --heatmap invalid_agent` exits gracefully with error message
- [ ] Flag is mutually exclusive with `--genre` and other game-start flags

**AC5: Correctness & Coverage**
- [ ] Manifest and heatmap verified for all four agents (narrator, combat, npc, world_state)
- [ ] Guardrail sections (agency_rules, before_you_respond) marked as WELL-PLACED in summary
- [ ] Genre and state sections in VALLEY zone marked as expected low attention
- [ ] Token estimates consistent across multiple compositions

### Test Strategy (TDD)

1. **Unit tests for manifest()**
   - Test section order matches composition order
   - Test metadata presence and correctness
   - Test multiple agents return different manifests

2. **Unit tests for heatmap() computation**
   - Test attention score calculation (U-curve)
   - Test category bucketing and summary math
   - Test edge cases (zero tokens, single section, large prompt)

3. **Integration tests**
   - Compose system prompt for narrator, check manifest and heatmap
   - Snapshot test heatmap output for consistency

4. **CLI tests**
   - Test `--heatmap` flag integration
   - Test invalid agent names
   - Test that heatmap exits cleanly without starting a game session

### Dependencies & Assumptions

- **27-1:** `PromptSection` dataclass already exists
- **27-2:** `GamePromptComposer`, `compose_system_prompt()`, `_section_registry` already implemented
- **Rich library:** Already a project dependency; use for table rendering
- **U-curve model:** Adapt from Pennyfarthing `heatmap.py` or implement inline
- **Game session:** CLI `--heatmap` flag must work without initializing a full game state or orchestrator
