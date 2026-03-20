---
story_id: "27-2"
jira_key: "none"
epic: "Epic 27: Game Prompt Composer"
workflow: "tdd"
---

# Story 27-2: GamePromptComposer core and system prompt assembly

## Story Details

- **ID:** 27-2
- **Title:** GamePromptComposer core and system prompt assembly
- **Jira Key:** none (personal project)
- **Points:** 5
- **Workflow:** tdd
- **Epic:** Epic 27 — Game Prompt Composer (19 points, 7 stories)
- **Stack Parent:** 27-1 (PromptSection model and section registry)

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-20T00:00:00Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20 | - | - |

## Story Context

### Epic Goal

Wire the existing 240-line `PromptComposer` (dead code) into the orchestrator as the single assembly point for all agent prompts. Replace ad-hoc string concatenation with attention-aware section placement and inject SOUL.md principles for the first time.

### This Story's Mission

Build the `GamePromptComposer` class that wraps the existing `PromptComposer` and implements `compose_system_prompt(agent_name, game_state)` — the core API that assembles full system prompts from named sections in attention-optimal order (PRIMACY → EARLY → VALLEY → LATE → RECENCY zones).

**Criticality:** This is the largest story in the epic (5 points) and the critical path. Stories 27-4 (orchestrator integration), 27-3 (SOUL.md parser), and 27-7 (heatmap tool) all depend on this.

### What Exists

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

2. **`compose_system_prompt(agent_name: str, game_state: GameState) -> str` method**:
   - Assembles sections 1-15 in attention-optimal order
   - Returns the full system prompt as a string
   - Side effect: populates `_section_registry[agent_name]` for manifest/heatmap
   - Wraps sections in named XML tags: `<section name="..." category="...">content</section>`

3. **Section Assembly Flow** (PRIMACY → EARLY → VALLEY → LATE → RECENCY):
   - **PRIMACY zone (high attention):**
     - system_preamble ← from agent module
     - agency_rules ← from PromptComposer._BASE_CRITICAL (single source of truth)
     - role_definition ← from agent module
   - **EARLY zone (moderate attention):**
     - soul_principles ← placeholder: return empty string (27-3 implements parser)
     - genre_tone ← from genre_pack.prompts.{agent}
     - genre_rules ← from genre_pack.prompts.{agent} <rules> (exclude agency/self-check)
     - narrative_guidelines ← from agent module
   - **VALLEY zone (low attention, backgrounding info):**
     - lore ← from genre_pack.lore
     - geography ← from genre_pack.lore.geography
     - factions ← from genre_pack.lore.factions (NPC agent only)
     - active_tropes ← from game_state.tropes
     - game_state ← from game_state
     - character_context ← from game_state PCs via format_character_context()
   - **LATE zone (rising attention):**
     - output_format ← from agent module
   - **RECENCY zone (high attention):**
     - before_you_respond ← from PromptComposer._format_before_you_respond()

4. **Stub methods** (implemented later, but API defined now):
   - `manifest(agent_name: str) -> list[PromptSection]` — return the section registry
   - `heatmap(agent_name: str) -> str` — placeholder returning empty string (27-7 implements)
   - `compose_turn_message()` — placeholder (27-6 implements)

## Scope Boundaries

### In Scope
- Core `GamePromptComposer` class and `compose_system_prompt()` method
- Section assembly logic for all 15-16 named sections per agent (with correct zone placement)
- XML envelope wrapping for section boundaries
- Section registry for manifest tracking
- Integration with existing agent module constants (NARRATOR_SYSTEM_PROMPT, etc.)
- Integration with existing genre pack lore/tone/rules
- Snapshot tests verifying output parity with current string concat
- **TDD:** tests drive implementation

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

## Acceptance Criteria

1. **`GamePromptComposer` class exists** with:
   - Constructor accepting `genre_pack: GenrePack | None`
   - `compose_system_prompt(agent_name: str, game_state: GameState) -> str` method
   - `manifest(agent_name: str) -> list[PromptSection]` method (API only, returns registry)
   - `heatmap()` and `compose_turn_message()` stub methods (empty implementations)
   - `_section_registry` attribute for tracking

2. **`compose_system_prompt()` assembles 15+ sections in correct order**:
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

4. **Content sourcing** — all sections must source from the specified locations per context doc

5. **Snapshot tests verify parity** — current string concat output matches GamePromptComposer output (allowing for whitespace/XML wrapping differences)

6. **Section registry (`manifest`) works** — after compose_system_prompt(), manifest() returns list of PromptSection objects with correct metadata

7. **Code quality** — TDD coverage, clear separation of concerns, no redundancy with PromptComposer, type hints, docstrings

## Key Test Cases

1. **Basic assembly (narrator with genre)** — compose_system_prompt("narrator", game_state) produces all sections in zone order
2. **Null genre pack** — compose_system_prompt() with genre_pack=None still assembles (genre sections empty)
3. **Null game state sections** — no active tropes, empty character list still assembles cleanly
4. **Section registry population** — manifest() returns correct list with non-zero token counts
5. **Zone ordering** — heatmap() stub exists; real implementation in 27-7
6. **XML envelope** — sections wrapped in named tags; boundaries clear
7. **Per-agent variations** — narrator differs from combat differs from npc differs from world_state
8. **Genre pack rule extraction** — genre_rules section excludes agency/self-check (already in agency_rules)

## Delivery Findings

No upstream findings.

## Design Deviations

No design deviations.
