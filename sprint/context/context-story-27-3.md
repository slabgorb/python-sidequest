---
parent: context-epic-27.md
workflow: tdd
---

# Story 27-3: SOUL.md parser and injection

## Business Context

SOUL.md contains seven core narrative principles that guide the game's AI agents:

1. **Agency** — The player controls their character's actions, thoughts, feelings; agents describe the world, not the player's response.
2. **Living World** — NPCs act on their own goals with plans, timelines, relationships; they can refuse, leave, attack, lie, or die without player permission.
3. **Genre Truth** — Consequences follow the genre pack's tone and lethality; don't soften or escalate beyond it.
4. **Tabletop First, Then Better** — Design as a tabletop DM would; then leverage the digital medium (asymmetric message passing, multi-sensory delivery, persistent visual state, per-character voice).
5. **Cost Scales with Drama** — Computational effort follows narrative weight; don't spend cycles on nothing, don't skimp when the story demands it.
6. **Diamonds and Coal** — Detail signals importance; match narrative detail to narrative weight, and promote coal to diamonds when players take genuine interest.
7. **The Test** — If a response includes the player doing something they didn't ask to do, it's wrong.

Currently, these principles exist in `SOUL.md` but are never injected into agent system prompts. The model has no access to them. Players experience the consequences when the narrator violates Genre Truth or ignores Diamonds and Coal.

This story bridges the gap: parse SOUL.md's principles into a structured format and inject them as a named `soul_principles` section in the EARLY zone of all four agents' prompts. The composer is then prepared to assemble prompts that actually teach the model why it exists.

## Technical Guardrails

1. **Parser must be robust to whitespace and formatting changes.** SOUL.md uses the format `**Principle Name.** Description text.` The parser should extract principle names and full descriptions reliably, with minimal coupling to exact formatting.

2. **Principles are read-only injections.** The composer injects the full set of seven principles unchanged into every agent. Genre packs cannot override, remove, or reorder principles. This ensures uniform soul guidance across agents.

3. **Principle text must include the full multi-sentence description.** A principle's value is in its detail and nuance. Truncating descriptions (e.g., to first sentence only) loses meaning. The cost of including all text is worth the fidelity.

4. **Test using snapshot verification.** The parser's output must be stable and inspectable. Tests should capture the parsed principles as a snapshot to catch accidental changes to principle extraction.

5. **Early zone placement is cosmetic within the composer.** This story defines the `soul_principles` section; the composer's `compose_system_prompt()` method places it in the EARLY zone (FR-2, already built by 27-2). No special ordering logic needed here.

## Scope Boundaries

**In scope:**
- Parse `SOUL.md` into a `list[SoulPrinciple]` dataclass or equivalent
- Extract 7 principles with name and full description text
- Inject parsed principles into a `soul_principles` prompt section (naming follows composer convention)
- Unit tests covering parser correctness and edge cases
- Integration test verifying all four agents receive the same principles in their system prompts

**Out of scope:**
- Composer section placement (handled by 27-2)
- Zone assignment logic (defined by 27-2 as EARLY)
- Per-agent principle filtering or customization
- SOUL.md authoring or future principle additions

## AC Context

### AC-1: Parser extracts all seven principles from SOUL.md

**Given** the current SOUL.md file
**When** the parser runs
**Then** it extracts exactly 7 `SoulPrinciple` objects:
- Agency
- Living World
- Genre Truth
- Tabletop First, Then Better
- Cost Scales with Drama
- Diamonds and Coal
- The Test

Each with complete description text (all sentences).

### AC-2: Parser is resilient to whitespace and formatting

**Given** a SOUL.md-like file with:
- Trailing whitespace on principle lines
- Extra blank lines between principles
- No trailing period on the last principle description
- Slightly different formatting (e.g., **Name:** instead of **Name.**)

**When** the parser runs
**Then** it still extracts all principles correctly (or raises a clear validation error)

### AC-3: Parsed principles are injected into all four agents' system prompts

**Given** a GamePromptComposer with parsed soul principles
**When** `compose_system_prompt()` is called for narrator, combat, npc, and world_state agents
**Then** each returns a system prompt containing:
- A `<section name="soul_principles">` XML wrapper
- All seven principle names and full descriptions
- Identical content across all four agents

### AC-4: Snapshot tests verify parser stability

**Given** test file `tests/test_soul_parser.py`
**When** tests run
**Then** snapshot comparisons catch any unintended changes to:
- Principle names
- Principle descriptions
- Number of principles extracted
- Parsing of edge cases

### AC-5: Composer integration test verifies injection

**Given** test file `tests/test_game_prompt_composer.py` (from 27-2)
**When** testing `compose_system_prompt()` for each agent
**Then** assertions verify:
- soul_principles section is present
- All seven principles are in the section
- Section placement is in EARLY zone (verified by section order in manifest)
- Content is identical across all agents
