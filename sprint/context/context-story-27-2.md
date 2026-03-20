---
parent: context-epic-27.md
workflow: tdd
---

# Story 27-2: GamePromptComposer core and system prompt assembly

## Business Context

**Epic Goal:** Wire the existing 240-line `PromptComposer` (dead code) into the orchestrator as the single assembly point for all agent prompts. Replace ad-hoc string concatenation with attention-aware section placement and inject SOUL.md principles for the first time.

**Story 27-2 Goal:** Build the `GamePromptComposer` class that wraps the existing `PromptComposer` and implements `compose_system_prompt(agent_name, game_state)` — the core API that assembles full system prompts from named sections in attention-optimal order (PRIMACY → EARLY → VALLEY → LATE → RECENCY zones).

This is the largest story in the epic (5 points) and the critical path. Stories 27-4 (orchestrator integration), 27-3 (SOUL.md parser), and 27-7 (heatmap tool) all depend on this.

## Technical Guardrails

### What Already Exists

- **`PromptComposer`** in `sidequest/prompt_composer.py` (242 lines) — fully functional, unused
  - `_BASE_CRITICAL`, `_BASE_FIRM`, `_BASE_COHERENCE` rule tiers
  - `assemble_system_prompt()` method that builds base + genre context + tiered rules + self-check
  - `_format_before_you_respond()` self-check block with WRONG/RIGHT examples
  - Genre pack merge semantics via `rule_tiers`
- **`PromptSection` dataclass** — implemented in story 27-1; has `name`, `category`, `zone`, `content`, `source`, `tokens` fields
- **Genre packs** in `genre_packs/low_fantasy/prompts.yaml` — tone text per agent, `<rules>` tags for overrides
- **Game state** — `GameState` class with tropes, character data, location, quests, etc.
- **Lore context** — existing `format_lore_context()` and `format_factions_context()` helper functions in orchestrator

### What 27-2 Must Build

1. **`GamePromptComposer` class** that wraps `PromptComposer`:
   - Receives `genre_pack: GenrePack | None` in `__init__`
   - Maintains `_section_registry: dict[str, list[PromptSection]]` for manifest/heatmap tracking
   - Loads SOUL.md principles (27-3 implements parser; 27-2 just calls the hook)
   - Loads canonical agency rules from `PromptComposer._BASE_CRITICAL`

2. **`compose_system_prompt(agent_name: str, game_state: GameState) -> str`** method:
   - Assembles sections 1-16 in attention-optimal order (see Section Assembly Flow below)
   - Returns the full system prompt as a string
   - Side effect: populates `_section_registry[agent_name]` for manifest/heatmap
   - Wraps sections in named XML tags: `<section name="..." category="...">content</section>`

3. **Section Assembly Flow** (the core logic):
   ```
   PRIMACY zone (high attention):
     1. system_preamble       ← from agent module (narrator.NARRATOR_SYSTEM_PROMPT, etc.)
     2. agency_rules          ← from PromptComposer._BASE_CRITICAL (single source of truth)
     3. role_definition       ← from agent module

   EARLY zone (moderate attention):
     4. soul_principles       ← placeholder: return empty string (27-3 implements parser)
     5. genre_tone            ← from genre_pack.prompts.{agent} or empty
     6. genre_rules           ← from genre_pack.prompts.{agent} <rules> (exclude agency/self-check)
     7. narrative_guidelines  ← from agent module

   VALLEY zone (low attention, backgrounding info):
     8. lore                  ← from genre_pack.lore
     9. geography             ← from genre_pack.lore.geography
    10. factions              ← from genre_pack.lore.factions (NPC agent only)
    11. active_tropes         ← from game_state.tropes
    12. game_state            ← from game_state
    13. character_context     ← from game_state PCs via format_character_context()

   LATE zone (rising attention):
    14. output_format         ← from agent module

   RECENCY zone (high attention):
    15. before_you_respond    ← from PromptComposer._format_before_you_respond()
   ```

4. **Stub methods** (implemented later, but API defined now):
   - `manifest(agent_name: str) -> list[PromptSection]` — return the section registry
   - `heatmap(agent_name: str) -> str` — placeholder returning empty string (27-7 implements)
   - `compose_turn_message()` — placeholder (27-6 implements)

### Architectural Constraints

- **Backward compatibility:** The assembled prompt must be functionally equivalent to current string concatenation (verified by snapshot tests). No changes to output formatting.
- **No latency impact:** Section assembly is pure string manipulation — target < 5ms added to session init.
- **Wrap, don't replace:** `GamePromptComposer` wraps `PromptComposer` internally; existing tests must continue to pass.
- **XML envelope:** Each section wrapped in `<section name="..." category="...">content</section>` tags for clarity.
- **Zone placement:** Sections must respect their assigned zones; no ad-hoc reordering.

### Current Orchestrator State

Today (lines 329-372 in `orchestrator.py`):

```python
prompts: dict[str, str] = {
    "narrator": NARRATOR_SYSTEM_PROMPT,
    "combat": COMBAT_SYSTEM_PROMPT,
    "npc": NPC_SYSTEM_PROMPT,
    "world_state": WORLD_STATE_SYSTEM_PROMPT,
}

compose_fns = {
    "narrator": narrator_compose,  # appends [GENRE CONTEXT]
    "combat": combat_compose,
    "npc": npc_compose,
    "world_state": ws_compose,
}

if genre_pack:
    genre_extensions = {...}
    for agent_name in prompts:
        prompts[agent_name] = compose_fns[agent_name](...)

    lore = genre_pack.lore
    for agent_name in prompts:
        lore_text = format_lore_context(lore)
        prompts[agent_name] += f"\n\n{lore_text}"
        if agent_name == "npc" and lore.factions:
            factions_text = format_factions_context(lore.factions)
            prompts[agent_name] += f"\n\n{factions_text}"
```

This ad-hoc concatenation is what 27-4 will replace with `GamePromptComposer.compose_system_prompt()`.

## Scope Boundaries

### In Scope

- Core `GamePromptComposer` class and `compose_system_prompt()` method
- Section assembly logic for all 16 named sections per agent (with correct zone placement)
- XML envelope wrapping for section boundaries
- Section registry for manifest tracking
- Integration with existing agent module constants (NARRATOR_SYSTEM_PROMPT, etc.)
- Integration with existing genre pack lore/tone/rules
- Snapshot tests verifying output parity with current string concat
- TDD: tests drive implementation

### Out of Scope

- SOUL.md parser (story 27-3)
- Orchestrator integration (story 27-4)
- Heatmap rendering (story 27-7)
- Per-turn message composition `compose_turn_message()` (story 27-6)
- Agency rule deduplication from prompts.yaml (story 27-5)
- Token counting (estimation only)

### Not Changed

- Agent base prompts (narrator.NARRATOR_SYSTEM_PROMPT, etc.) — used as-is
- Genre pack format (prompts.yaml) — parsed as-is
- Game state structure — read but not modified
- Existing `PromptComposer` class — wrapped, not modified

## AC Context

### Acceptance Criteria

1. **`GamePromptComposer` class exists** with:
   - Constructor accepting `genre_pack: GenrePack | None`
   - `compose_system_prompt(agent_name: str, game_state: GameState) -> str` method
   - `manifest(agent_name: str) -> list[PromptSection]` method (API only, returns registry)
   - `heatmap()` and `compose_turn_message()` stub methods (empty implementations)
   - `_section_registry` attribute for tracking

2. **`compose_system_prompt()` assembles 16 sections in correct order**:
   - For **narrator agent**: system_preamble → agency_rules → role_definition → soul_principles → genre_tone → genre_rules → narrative_guidelines → lore → geography → active_tropes → game_state → character_context → output_format → before_you_respond
   - For **combat agent**: omits factions section; varies content per zone
   - For **npc agent**: includes factions; varies dialogue-specific guidelines
   - For **world_state agent**: omits narrative/lore sections; varies to JSON focus
   - Each section wrapped in XML: `<section name="..." category="...">...</section>`

3. **Sections map to correct zones**:
   - **PRIMACY:** system_preamble, agency_rules, role_definition
   - **EARLY:** soul_principles, genre_tone, genre_rules, narrative_guidelines
   - **VALLEY:** lore, geography, factions (NPC only), active_tropes, game_state, character_context
   - **LATE:** output_format
   - **RECENCY:** before_you_respond

4. **Content sourcing**:
   - `system_preamble` — extracted from agent module NARRATOR_SYSTEM_PROMPT (sans genre/input placeholders)
   - `agency_rules` — from `PromptComposer._BASE_CRITICAL` (single source of truth)
   - `role_definition` — extracted from agent module
   - `soul_principles` — empty string (27-3 will populate)
   - `genre_tone` — from `genre_pack.prompts.{agent_name}` (tone portion)
   - `genre_rules` — from `genre_pack.prompts.{agent_name}` (rules portion, excluding agency/self-check)
   - `narrative_guidelines` — extracted from agent module
   - `lore` — from `genre_pack.lore` via existing `format_lore_context()`
   - `geography` — from `genre_pack.lore.geography` via existing helper
   - `factions` — from `genre_pack.lore.factions` (NPC only) via existing helper
   - `active_tropes` — from `game_state.tropes` via existing `format_trope_context()`
   - `game_state` — from `game_state` via existing `format_game_state_context()`
   - `character_context` — from `game_state.characters` via existing `format_character_context()`
   - `output_format` — extracted from agent module
   - `before_you_respond` — from `PromptComposer._format_before_you_respond(critical_rules)`

5. **Snapshot tests verify parity**:
   - Assemble a prompt using current string concat (narrator, with low_fantasy genre)
   - Assemble the same prompt using `GamePromptComposer.compose_system_prompt()`
   - Verify the outputs are functionally equivalent (may differ in whitespace/section wrapping)
   - Snapshot for regression detection

6. **Section registry (`manifest`) works**:
   - After `compose_system_prompt()` completes, `manifest("narrator")` returns a list of 16 `PromptSection` objects
   - Each section has correct name, category, zone, content (non-empty), source, tokens (estimated)
   - Order matches the assembly order (PRIMACY → EARLY → VALLEY → LATE → RECENCY)

7. **Code quality**:
   - All code paths covered by tests (TDD)
   - Clear separation: `GamePromptComposer` coordinates, `PromptComposer` handles rules
   - No redundant code with `PromptComposer`
   - Type hints throughout
   - Docstrings for public API

### Key Test Cases

1. **Basic assembly (narrator with genre)** — compose_system_prompt("narrator", game_state) produces all 16 sections in zone order
2. **Null genre pack** — compose_system_prompt() with genre_pack=None still assembles (genre sections empty)
3. **Null game state sections** — no active tropes, empty character list still assembles cleanly
4. **Section registry population** — manifest() returns correct list with non-zero token counts
5. **Zone ordering** — heatmap() stub exists; real implementation in 27-7
6. **XML envelope** — sections wrapped in named tags; boundaries clear
7. **Per-agent variations** — narrator differs from combat differs from npc differs from world_state
8. **Genre pack rule extraction** — genre_rules section excludes agency/self-check (already in agency_rules)

### Definition of Done

- [x] `GamePromptComposer` class in `sidequest/prompt_composer.py`
- [x] `compose_system_prompt(agent_name, game_state)` fully implemented
- [x] All 16 sections assembled in correct zone order
- [x] XML envelope wrapping each section
- [x] Section registry populated and accessible via `manifest()`
- [x] Snapshot tests verify parity with current output
- [x] Stub methods (`heatmap()`, `compose_turn_message()`) present
- [x] Tests passing (TDD)
- [x] No changes to orchestrator or agent modules (integration in 27-4)
- [x] PR reviewed and merged

## Dependencies

- **27-1 (PromptSection model)** — must complete first; defines the data structure
- **Existing PromptComposer** — wrapped, not modified
- **Existing agent modules** — constants read, not changed
- **Existing genre pack loader** — read via GenrePack instance
- **Existing game state** — read via GameState instance
