---
parent: context-epic-19.md
workflow: tdd
---

# Story 19-1: Wire PromptComposer rule taxonomy into agent prompts

## Business Context

Agent prompts currently embed rules as flat XML blocks inside genre pack `prompts.yaml` strings. All rules have equal weight, so there is no way for the system (or future genre packs) to distinguish between hard safety rules (agency — never puppet the player character) and soft stylistic guidelines (detail-weight — match description depth to narrative weight). This story introduces a three-tier rule taxonomy (critical / firm / coherence) with explicit `<before-you-respond>` self-check blocks, and wires it through `compose_prompt()` so genre packs can override or extend rules per tier.

This is a prerequisite for story 19-19 (prompt injection hardening) — the taxonomy provides the structured prompt surface that injection defences will wrap with XML delimiters. It also defines the contract future genre packs must follow for rule definitions.

## Technical Guardrails

### Key files to modify

| File | Role |
|------|------|
| `genre_packs/low_fantasy/prompts.yaml` | Restructure existing flat `<rules>` into tiered taxonomy |
| `sidequest/agents/narrator.py` | Update `compose_prompt()` to assemble taxonomy + self-check |
| `sidequest/agents/combat.py` | Same pattern |
| `sidequest/agents/npc.py` | Same pattern |
| `sidequest/agents/world_state.py` | Same pattern |
| `sidequest/genre/models.py` | Possibly extend `PromptExtensions` if schema changes needed |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/orchestrator.py:280-344` | Prompt composition + session init — calls `compose_fns[agent](base, extension)` |
| `sidequest/media/prompt_composer.py` | Image prompt composer (different system — do NOT confuse with agent prompt composition) |
| `tests/test_agent_prompt_composition.py` | Existing tests for `compose_prompt()` — must remain green |
| `tests/test_agency_rules.py` | Existing tests for agency/self-check rule presence — must remain green |

### Patterns to preserve

- **`compose_prompt(base: str, genre_extension: str) -> str` signature** — the orchestrator calls this for all four agents at init time (lines 290-307). The function signature must not change. The taxonomy assembly happens *inside* the genre extension string or inside `compose_prompt` itself.
- **`[GENRE CONTEXT]` header** — existing tests assert this header separates base from extension. Do not rename or remove it.
- **Agent system prompt constants** (`NARRATOR_SYSTEM_PROMPT`, `COMBAT_SYSTEM_PROMPT`, etc.) — these are the base prompts. Rules from the genre pack are appended via `compose_prompt`, not embedded in the constants.
- **`PromptExtensions` model** — currently holds flat strings per agent. If the rule taxonomy requires structured data (e.g., `rules: {critical: [...], firm: [...], coherence: [...]}`) the model needs to support both the new structured format and the existing flat string format for backward compatibility.

### What NOT to touch

- `sidequest/media/prompt_composer.py` — this is the *image* prompt composer, unrelated to agent prompt composition despite the similar name.
- `sidequest/orchestrator.py` — the orchestrator's prompt wiring loop should not need changes if `compose_prompt()` handles taxonomy internally. If schema changes to `PromptExtensions` are needed, the orchestrator's `genre_extensions` dict construction (lines 298-303) may need minor updates.
- `_build_agent_context()` — this is about runtime context formatting, not system prompt composition.

## Scope Boundaries

**In scope:**
- Define a three-tier rule schema in `prompts.yaml`: `critical` (hard rules, e.g., agency, no-metagame, output-format), `firm` (agent-specific rules, e.g., living-world, genre-truth, mechanical-grounding), `coherence` (soft guidelines, e.g., detail-weight, brevity, sensory-grounding)
- Restructure existing `<rules>` blocks in `prompts.yaml` to use `<rules tier="critical">`, `<rules tier="firm">`, `<rules tier="coherence">` XML tags
- Add missing rules per the subtask list: `no-metagame` (critical, all agents), `output-format` (critical, per agent), `genre-truth` (firm, narrator/npc), `mechanical-grounding` (firm, combat/world_state), `living-world` (firm, narrator — already exists), `sensory-grounding` (coherence, narrator), `brevity` (coherence, combat/world_state)
- Add `<before-you-respond>` self-check block that references critical rules by name
- Update `compose_prompt()` in each agent module to assemble the taxonomy from genre extension data
- Ensure genre packs can add/override rules at any tier without modifying agent code

**Out of scope:**
- Prompt injection hardening (19-19) — that story adds XML delimiters around player input, not rule taxonomy
- Image prompt composition (`media/prompt_composer.py`)
- Runtime context building (`_build_agent_context`)
- Changes to `PromptExtensions` that would break existing genre pack loading
- Orchestrator changes beyond what's strictly necessary for wiring

## AC Context

### AC1: Define rule schema in prompts.yaml

**What:** Each agent section in `prompts.yaml` uses tiered `<rules>` blocks instead of a single flat `<rules>` block.

**Testable detail:**
- Parse `prompts.yaml` and verify each agent section contains `<rules tier="critical">`, `<rules tier="firm">`, and `<rules tier="coherence">` blocks
- Critical tier must appear before firm, firm before coherence (ordering enforces priority)
- Each `<rule>` within a tier block has a `name` attribute (e.g., `<rule name="agency">`)
- The existing `agency` and `self-check` rules move into `critical` tier
- The existing `living-world` rule moves into `firm` tier
- The existing `detail-weight` rule moves into `coherence` tier

**Edge cases:**
- A genre pack that only defines `critical` rules (no firm/coherence) — `compose_prompt` should not inject empty tier blocks
- A genre pack with the old flat `<rules>` format — decide: error, or treat as `firm` tier? Recommend: treat as `firm` for backward compatibility

### AC2: Add critical rules for all agents (agency, output-format, no-metagame)

**What:** Every agent gets three critical rules.

**Testable detail:**
- `agency` — "NEVER write the player character acting..." (already exists in all four agents)
- `no-metagame` — agent must never reference game mechanics in a meta way (e.g., narrator should not say "roll a d20"), except combat agent which explicitly uses mechanics
- `output-format` — per-agent output constraint: narrator returns pure narrative, combat returns narrative+rolls, npc returns dialogue+stage-directions, world_state returns JSON only
- All four agents have all three critical rules present
- `no-metagame` for combat agent should be adapted: "embed mechanics in narrative, never break character to explain rules"

**Edge cases:**
- Combat agent's `no-metagame` differs from narrator's — test that the combat variant mentions embedding mechanics
- World state agent's `output-format` must mention JSON-only output

### AC3: Add firm rules per agent (living-world, genre-truth, mechanical-grounding)

**What:** Agent-specific rules in the `firm` tier.

**Testable detail:**
- Narrator: `living-world` (already exists — NPCs act between scenes), `genre-truth` (narration consistent with genre tone)
- Combat: `mechanical-grounding` (D&D 5e rules applied correctly)
- NPC: `genre-truth` (NPC behaviour consistent with genre setting)
- World state: `mechanical-grounding` (state patches must be schema-valid)

**Edge cases:**
- Firm rules are genre-specific — a different genre pack might replace `living-world` with different firm rules
- Test that firm rules can be overridden by genre extension without duplicating critical rules

### AC4: Add coherence guidelines (detail-weight, brevity, sensory-grounding)

**What:** Soft guidelines in the `coherence` tier.

**Testable detail:**
- Narrator: `detail-weight` (already exists), `sensory-grounding` (use sensory detail)
- Combat: `brevity` (keep combat descriptions punchy, not novels)
- NPC: (genre pack may add coherence rules, but no required defaults)
- World state: `brevity` (minimal JSON, only changed keys)

**Edge cases:**
- Coherence rules should be additive — genre pack coherence rules append to defaults, not replace

### AC5: Implement `<before-you-respond>` self-check block assembly

**What:** Each assembled prompt ends with a `<before-you-respond>` block that enumerates critical rules as a checklist.

**Testable detail:**
- `compose_prompt()` output ends with a `<before-you-respond>` block
- The block references each critical rule by name: "Check: did I violate the {rule_name} rule?"
- The existing `self-check` rule content is absorbed into this block (it currently says "Before returning: if your response includes the player character doing something the player did not ask to do, cut it")
- The `<before-you-respond>` block appears after all `<rules>` blocks, as the last section before the message format instructions

**Edge cases:**
- If a genre pack adds a new critical rule, the self-check block must automatically include it
- The block should not duplicate rules — if `self-check` is now part of `<before-you-respond>`, remove it from the critical rules tier to avoid saying the same thing twice
- When no genre extension is provided (no genre pack), base prompts should still work — `compose_prompt` returns base unchanged, and the self-check in the base prompt is the existing inline text

## Assumptions

- **`prompts.yaml` is the source of truth for genre-specific rules.** The base system prompt constants in agent modules contain general instructions. Genre-specific rules come from the YAML and are assembled by `compose_prompt()`.
- **The three-tier taxonomy is enforced by convention, not runtime validation.** The tiers are XML tags that structure the prompt for the LLM. There is no runtime system that treats critical rules differently from coherence rules — the structure tells the LLM which rules are non-negotiable vs. guidelines.
- **`compose_prompt()` signature stays stable.** The genre extension string from `PromptExtensions` is the vehicle. If structured rule data is needed, it can be serialized into the extension string by the genre loader, or `compose_prompt` can parse XML structure from the extension.
- **Backward compatibility matters.** A genre pack with the old flat `<rules>` format should still work (degrade gracefully or be treated as `firm` tier).
- **Story 19-10 is already done.** All four agents already have `agency` and `self-check` rules in `prompts.yaml`. This story restructures them into the taxonomy rather than adding them from scratch.
- **The `<before-you-respond>` pattern is inspired by constitutional AI self-checks.** It's a prompt engineering technique, not a separate agent or tool call.
- **19-19 (injection hardening) depends on this story.** The structured taxonomy provides anchor points for XML delimiters that 19-19 will add around player input.
