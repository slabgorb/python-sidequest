---
parent: context-epic-27.md
workflow: tdd
---

# Story 27-4: Orchestrator integration

## Business Context

The orchestrator currently assembles all agent prompts through ad-hoc string concatenation at L329-372. This design has three core problems that 27-4 solves:

1. **Scattered responsibility**: Prompt composition is split across the orchestrator (genre extensions) and four agent modules (identical `compose_prompt()` functions in narrator, combat, npc, world_state). Each module independently appends `[GENRE CONTEXT]` the same way.

2. **Opaque lore injection**: Lore, geography, and factions are concatenated inline in the orchestrator with `+=` operations. No visibility into what the model sees, no attention awareness, no structured placement.

3. **No single source of truth**: The `GamePromptComposer` (built in 27-2) already exists but the orchestrator ignores it. After this story, `GamePromptComposer.compose_system_prompt()` becomes the single assembly point for all agent prompts, with attention-zone placement and section registry.

**What changes:** Replace L329-372 orchestrator prompt assembly with composer-driven composition. Remove four identical `compose_prompt()` functions. The composer owns all prompt construction; agents stay dumb about their prompts.

**Why now:** 27-2 (GamePromptComposer core) ships complete system prompt assembly. This story wires that into the orchestrator and removes the dead code paths.

## Technical Guardrails

### HIGH-RISK Refactor — Snapshot Tests Required

This is a **prompt refactor**. Any change to how prompts assemble risks silent failures:
- Model behavior shifts without test visibility
- Agency rules or genre tone could drift in ways tests don't catch
- Attention placement changes (reordering sections) could degrade quality

**Mitigation:**
- Write snapshot tests comparing old (current) prompts with new (composer-generated) prompts
- Snapshot must verify **exact string equality** for each agent's system prompt before and after refactor
- Run snapshot tests against production genre pack (low_fantasy)
- If snapshots diverge, understand why and document the change (e.g., "lore now under XML section tags")
- This is a blocker: do not merge without snapshot parity

### Dependency Chain

- **Depends on 27-2**: `GamePromptComposer` class, `compose_system_prompt(agent_name, game_state)` method, section registry
- **Must precede 27-5**: 27-5 (agency deduplication) assumes composers are in place and removes duplicate rules from prompts.yaml
- **Prerequisite for 27-6**: 27-6 (per-turn messages) builds on the composer's lore/state/trope sections

### What Stays Untouched

- Agent `*_SYSTEM_PROMPT` constants: keep these as-is — they define the agent identity (role, guidelines, agency rules). The composer wraps them in a primacy-zone section.
- Agent `format_*_context()` functions: these build per-turn context blocks (character, combat, NPC, world state). 27-6 moves them into `compose_turn_message()`.
- Genre pack `prompts.yaml` structure: no changes needed — composer reads the same `genre_pack.prompts.{agent}` strings.
- Orchestrator's `_build_agent_context()` method: unchanged for 27-4. 27-6 refactors this into composer's `compose_turn_message()`.

## Scope Boundaries

### In Scope

1. **Create `self.composer`** in Orchestrator.__init__: instantiate `GamePromptComposer(genre_pack)` after `self.genre_pack` is set
2. **Replace L329-372 prompt assembly** with:
   ```python
   if genre_pack:
       for agent_name in prompts:
           prompts[agent_name] = self.composer.compose_system_prompt(agent_name, self.state)
   else:
       # No genre pack: use base prompts as-is
       pass
   ```
3. **Remove four `compose_prompt()` functions**:
   - `sidequest/agents/narrator.py::compose_prompt`
   - `sidequest/agents/combat.py::compose_prompt`
   - `sidequest/agents/npc.py::compose_prompt`
   - `sidequest/agents/world_state.py::compose_prompt`
4. **Remove imports** of four `compose_*` functions from orchestrator.py (L48, 54, 59, 64)
5. **Remove imports** of `format_lore_context` and `format_factions_context` from orchestrator.py — the composer now owns lore/faction injection
6. **Update Orchestrator.__init__ docstring** or comments to reflect composer ownership of prompts

### Out of Scope

- Changing agent base prompts (NARRATOR_SYSTEM_PROMPT, etc.)
- Refactoring `_build_agent_context()` — that's 27-6
- Modifying genre pack data or prompts.yaml format
- Changing how agents are executed (ClaudeAgent, tmux vs headless)
- Heatmap tooling or prompt manifest — that's 27-7

## AC Context

### Before This Story

**File: sidequest/orchestrator.py (L329-370)**
```python
prompts: dict[str, str] = {
    "narrator": NARRATOR_SYSTEM_PROMPT,
    "combat": COMBAT_SYSTEM_PROMPT,
    "npc": NPC_SYSTEM_PROMPT,
    "world_state": WORLD_STATE_SYSTEM_PROMPT,
}

compose_fns = {
    "narrator": narrator_compose,
    "combat": combat_compose,
    "npc": npc_compose,
    "world_state": ws_compose,
}

if genre_pack:
    genre_extensions = {
        "narrator": genre_pack.prompts.narrator,
        "combat": genre_pack.prompts.combat,
        "npc": genre_pack.prompts.npc,
        "world_state": genre_pack.prompts.world_state,
    }
    for agent_name in prompts:
        prompts[agent_name] = compose_fns[agent_name](
            prompts[agent_name], genre_extensions[agent_name]
        )

    # Inject lore sections into agent prompts
    lore = genre_pack.lore
    for agent_name in prompts:
        if not self._lore_enabled(agent_name):
            continue

        lore_text = format_lore_context(lore)
        prompts[agent_name] += f"\n\n{lore_text}"

        # NPC agent gets a dedicated [FACTIONS] section
        if agent_name == "npc" and lore.factions:
            factions_text = format_factions_context(lore.factions)
            prompts[agent_name] += f"\n\n{factions_text}"
```

**Four identical compose_prompt() functions** (example from narrator.py L70-74):
```python
def compose_prompt(base: str, genre_extension: str) -> str:
    """Append genre-specific context to the base system prompt."""
    if not genre_extension or not genre_extension.strip():
        return base
    return f"{base}\n\n[GENRE CONTEXT]\n{genre_extension}"
```

### After This Story

**File: sidequest/orchestrator.py (L329-336 becomes composer-driven)**
```python
# Initialize composer with genre pack
self.composer = GamePromptComposer(genre_pack) if genre_pack else None

# Compose prompts — composer owns assembly logic
prompts: dict[str, str] = {}
if self.composer:
    for agent_name in ["narrator", "combat", "npc", "world_state"]:
        prompts[agent_name] = self.composer.compose_system_prompt(agent_name, self.state)
else:
    # No genre pack: use base prompts as-is
    prompts = {
        "narrator": NARRATOR_SYSTEM_PROMPT,
        "combat": COMBAT_SYSTEM_PROMPT,
        "npc": NPC_SYSTEM_PROMPT,
        "world_state": WORLD_STATE_SYSTEM_PROMPT,
    }
```

**Removed files/functions:**
- `narr.compose_prompt()`, `combat.compose_prompt()`, `npc.compose_prompt()`, `ws.compose_prompt()` — all deleted
- Imports of `narrator_compose`, `combat_compose`, `npc_compose`, `ws_compose` from orchestrator.py — removed
- Imports of `format_lore_context`, `format_factions_context` from orchestrator.py — removed (composer owns them)

### Test Assertions (Snapshot)

Create `tests/test_orchestrator_composer_parity.py`:

```python
def test_narrator_prompt_parity(genre_pack_low_fantasy, game_state):
    """Snapshot: narrator system prompt unchanged by refactor."""
    composer = GamePromptComposer(genre_pack_low_fantasy)
    new_prompt = composer.compose_system_prompt("narrator", game_state)

    # Old way (before composer)
    base = NARRATOR_SYSTEM_PROMPT
    ext = genre_pack_low_fantasy.prompts.narrator
    old_prompt = narrator_compose(base, ext)
    lore_text = format_lore_context(genre_pack_low_fantasy.lore)
    old_prompt += f"\n\n{lore_text}"

    assert new_prompt == old_prompt, "Narrator prompt changed — snapshot mismatch"

def test_npc_prompt_parity_with_factions(genre_pack_low_fantasy, game_state):
    """Snapshot: NPC prompt includes factions section unchanged."""
    composer = GamePromptComposer(genre_pack_low_fantasy)
    new_prompt = composer.compose_system_prompt("npc", game_state)

    # Old way
    base = NPC_SYSTEM_PROMPT
    ext = genre_pack_low_fantasy.prompts.npc
    old_prompt = npc_compose(base, ext)
    lore_text = format_lore_context(genre_pack_low_fantasy.lore)
    old_prompt += f"\n\n{lore_text}"
    if genre_pack_low_fantasy.lore.factions:
        factions_text = format_factions_context(genre_pack_low_fantasy.lore.factions)
        old_prompt += f"\n\n{factions_text}"

    assert new_prompt == old_prompt, "NPC prompt changed — snapshot mismatch"

def test_composer_removes_dead_code():
    """Verify that removed compose_prompt() functions no longer exist."""
    from sidequest.agents import narrator, combat, npc, world_state

    assert not hasattr(narrator, 'compose_prompt'), "narrator.compose_prompt() not removed"
    assert not hasattr(combat, 'compose_prompt'), "combat.compose_prompt() not removed"
    assert not hasattr(npc, 'compose_prompt'), "npc.compose_prompt() not removed"
    assert not hasattr(world_state, 'compose_prompt'), "world_state.compose_prompt() not removed"
```

### Acceptance Criteria

- [ ] `GamePromptComposer` is instantiated in `Orchestrator.__init__` (line ~330)
- [ ] All four agent system prompts are composed via `self.composer.compose_system_prompt()`
- [ ] Four `compose_prompt()` functions are deleted from agent modules
- [ ] Imports of `narrator_compose`, `combat_compose`, `npc_compose`, `ws_compose` are removed from orchestrator.py
- [ ] Imports of `format_lore_context` and `format_factions_context` are removed from orchestrator.py
- [ ] Snapshot tests pass: old and new prompts are byte-identical for all four agents with low_fantasy genre pack
- [ ] Orchestrator flow still works end-to-end (session init, agent dispatch, state sync)
- [ ] No changes to agent base prompts, genre pack structure, or `_build_agent_context()` method
- [ ] Code review sign-off that prompt changes are intentional (if any diffs exist)

## Known Risks

1. **Prompt drift**: If composer output differs from old concatenation, agents behave differently. Snapshot tests catch this, but understand the delta before merging.

2. **Section tag changes**: Composer wraps sections in XML tags (`<section name="lore">...`). This might appear different to the model if it sees the tags. Check if tags are semantically equivalent.

3. **Genre pack without composer**: Code path for `genre_pack is None` must still work — agents use base prompts only. Test this scenario.

4. **Lore config**: `_lore_enabled()` method in orchestrator determines which agents see lore. Composer must respect this (check the implementation in 27-2).
