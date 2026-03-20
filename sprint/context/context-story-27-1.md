---
parent: context-epic-27.md
workflow: tdd
---

# Story 27-1: PromptSection model and section registry

## Business Context

The Game Prompt Composer epic replaces ad-hoc prompt assembly (scattered string concatenation across orchestrator and agent modules) with a single, structured assembly point. This story lays the foundation by defining the data model for prompt sections.

Today, prompt sections are unnamed strings: "base prompt + genre context + rules + self-check" is just text concatenation with no structure. You cannot inspect what's in a prompt, count tokens per section, or control where critical content lands in the attention curve.

PromptSection is the building block: a named, categorized, zone-labeled unit of prompt content. It enables:
- **Manifest inspection** — "what's in this prompt?" becomes answerable via a list of PromptSection objects
- **Heatmap tooling** — section placement and token counts become visualizable
- **Attention-aware assembly** — critical rules go in primacy and recency zones; lore and game state go in the low-attention valley
- **Deduplication** — sections are the canonical source, not scattered strings across files

The section registry on GamePromptComposer is the memory: after composing a prompt, `manifest()` returns the ordered list of sections that were assembled. This enables snapshot testing, debugging, and heatmap generation.

## Technical Guardrails

1. **PromptSection is immutable after creation** — fields are final. Use dataclass with `frozen=True` to prevent accidental mutation.

2. **Categories are closed enum** — exactly these six categories, no custom strings:
   - `identity` — system preamble, role definition, agent persona
   - `guardrail` — agency rules, self-check blocks, unbreakable constraints
   - `soul` — SOUL.md principles (Genre Truth, Diamonds and Coal, etc.)
   - `genre` — genre-specific tone, rules, lore, geography, factions
   - `state` — dynamic game state: tropes, character context, world changes
   - `action` — player input and turn-specific directives
   - `format` — output format instructions, response structure

3. **Zones are closed enum** — exactly these five zones, in order from primacy to recency:
   - `primacy` (0–15% of tokens) — highest attention, identity + guardrails
   - `early` (15–35%) — moderate attention, soul + genre tone + rules
   - `valley` (35–65%) — lowest attention, lore + game state + context
   - `late` (65–85%) — rising attention, output format
   - `recency` (85–100%) — high attention (U-curve peak), self-check + player input

4. **Zones must be ordered** — sections are assembled in zone order: primacy → early → valley → late → recency. Within each zone, sections appear in the order they were registered. The registry maintains this invariant.

5. **Token counting is estimated** — use `len(content.split())` as a rough approximation (underestimates by ~20% vs. actual tokenizer, but consistent). Exact token counts are not critical for story 27-1; the field exists for future heatmap tooling (27-7).

6. **Source field is optional but recommended** — track where a section came from: `"agent_module"`, `"genre_pack.lore"`, `"SOUL.md"`, etc. Useful for debugging and documentation.

7. **Registry is per-agent** — GamePromptComposer maintains separate registries for narrator, combat, npc, world_state. Composing a prompt updates only that agent's registry.

## Scope Boundaries

### In Scope
- Define `PromptSection` dataclass with name, category, zone, content, source, tokens fields
- Validate categories and zones against closed enums (raise ValueError for invalid)
- Add a section registry to GamePromptComposer (list of sections in order, keyed by agent name)
- Implement `registry(agent_name: str) -> list[PromptSection]` method to retrieve the current registry
- Write tests for PromptSection construction, validation, and ordering

### Out of Scope
- Heatmap rendering (27-7)
- Actual prompt assembly logic (27-2)
- SOUL.md parsing (27-3)
- Orchestrator integration (27-4)
- Per-turn message composition (27-6)
- Token counting accuracy — approximate is fine for this story

## AC Context

### From the PRD (docs/prd-game-prompt-composer.md)

**FR-1: PromptSection Data Model**
> Add `PromptSection` dataclass with `name`, `category`, `zone`, `content`, `source`, and `tokens` fields. Categories: identity, guardrail, soul, genre, state, action, format. Zones: primacy, early, valley, late, recency.

**NFR-3: Genre Pack Compatibility**
> Sections are the internal representation; genre packs continue using the current prompts.yaml format. No changes to genre pack structure required.

### From the Design Doc (docs/game-prompt-composer-design.md)

**Section Assembly Flow** — sections are placed in zone order (primacy → early → valley → late → recency) and concatenated with XML envelope:

```xml
<section name="agency_rules" category="guardrail">
[AGENCY RULES — ABSOLUTE]
NEVER control the player character...
</section>
```

**16 Named Sections (Narrator example):**
| Section | Category | Zone |
|---------|----------|------|
| system_preamble | identity | primacy |
| agency_rules | guardrail | primacy |
| role_definition | identity | primacy |
| soul_principles | soul | early |
| genre_tone | genre | early |
| genre_rules | genre | early |
| narrative_guidelines | identity | early |
| lore | genre | valley |
| geography | genre | valley |
| factions | genre | valley (NPC only) |
| active_tropes | state | valley |
| game_state | state | valley |
| character_context | state | valley |
| output_format | format | late |
| before_you_respond | guardrail | recency |
| user_input | action | recency |

Other agents (combat, npc, world_state) follow the same structure with role-specific content and omitted sections.

### Acceptance Criteria

1. **PromptSection dataclass exists** with immutable fields: name (str), category (Literal[...]), zone (Literal[...]), content (str), source (str | None), tokens (int).

2. **Category validation** — only these six categories allowed: identity, guardrail, soul, genre, state, action, format. Invalid category raises ValueError with clear message.

3. **Zone validation** — only these five zones allowed, in order: primacy, early, valley, late, recency. Invalid zone raises ValueError with clear message.

4. **Zone order enforced in registry** — sections are stored in zone order (primacy first, recency last). If a section is registered out of order, it's inserted into the correct zone position, or ValueError is raised (behavior TBD in tests).

5. **GamePromptComposer has section registry** — `_sections: dict[str, list[PromptSection]]` (keyed by agent_name). Initial implementation can be empty; sections are populated by the compose methods in story 27-2.

6. **Registry accessor method** — `registry(agent_name: str) -> list[PromptSection]` returns the ordered list for that agent, empty list if agent not yet composed.

7. **Token estimation** — `tokens` field is populated on PromptSection creation: `len(content.split())` is acceptable as an approximation.

8. **Tests cover**:
   - PromptSection construction with valid and invalid categories/zones
   - Zone ordering in registry
   - Registry retrieval for single and multiple agents
   - Immutability of PromptSection (frozen dataclass)
   - Token field population

### No Breaking Changes

- Existing `PromptComposer` class and tests remain untouched
- No changes to agent modules or orchestrator yet
- No changes to genre pack structure

### Code Location

- Implement in `/Users/keithavery/Projects/sq-1/sidequest/prompt_composer.py` (extend, don't create new file)
- Tests in `/Users/keithavery/Projects/sq-1/tests/test_prompt_composer.py` (add to existing test file if it exists, or create)
