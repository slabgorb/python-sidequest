---
parent: 18-context.md
workflow: tdd
---
# Story 18-2: Personality extraction from creation conversation

## Business Context

Character creation is a rich conversation — the player makes choices about faction, origin, traits, and goals across multiple scenes. The CharacterBuilder captures mechanical data (stats, abilities, hooks) but the *personality* that emerges from these choices is reduced to a single comma-joined string: `personality: "bold, curious, distrustful of authority"`. The narrator receives this thin personality signal and must improvise the rest.

This story extracts richer personality data from the creation conversation: speech patterns, emotional tendencies, value hierarchies, contradictions. A character who chose the underdog faction, picked a wound hook about betrayal, and selected a goal of revenge has a personality that's more than three adjectives — they're driven, wounded, and dangerous. The narrator should know that.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/game/character_builder.py` | Extend personality extraction — synthesize personality from accumulated hooks, choices, and scene responses |
| `sidequest/game/character.py` | Expand personality representation: `personality_traits: list[str]`, `tone_preference: str`, `backstory_elements: list[str]` or structured alternative |
| `sidequest/agents/narrator.py` | Expand `format_personality()` to use richer personality data in system prompt |

### Existing State

- `CharacterBuilder.personality_fragments: list[str]` — collects per-scene personality keywords
- `Character.personality: str` — joined from fragments: `", ".join(personality_fragments)`
- `Character.hooks: list[NarrativeHook]` — typed hooks (TRAIT, ORIGIN, WOUND, GOAL, etc.) with source_scene tracking
- `format_personality(character.personality)` → `[PERSONALITY: ...]` block in narrator prompt
- `format_hooks_context(character)` → `[CHARACTER HOOKS — AUTHORIZED BACKSTORY]` block
- `HookRefiner` — optional LLM refinement of hooks during build (uses claude -p)

### Personality Synthesis Approach

The data is already there in hooks — the gap is synthesis. A character with:
- `HookType.ORIGIN: "Raised in the Wastes, learned to fight before learned to read"`
- `HookType.WOUND: "Betrayed by a mentor who sold out the clan"`
- `HookType.GOAL: "Find the mentor and make them answer for it"`
- `HookType.TRAIT: "bold", "distrustful"`

...has a personality that can be synthesized into: "A self-taught survivor driven by betrayal. Bold in action but distrustful of authority figures. Speaks bluntly — formal language feels foreign. Motivated by justice-as-revenge."

### Patterns to Follow

- **Hook-driven synthesis:** Use `NarrativeHook` types as personality dimensions, not just `personality_fragments`
- **LLM synthesis:** Use Claude subprocess (like `HookRefiner`) to synthesize a personality paragraph from hooks + fragments
- **Backward compatibility:** `Character.personality` (the string) must still work for existing code. Add richer fields alongside it, not replacing it
- **Authorization boundary:** The narrator's system prompt rule "Reference ONLY hooks listed in CHARACTER HOOKS block" still applies. Personality synthesis feeds the narrator's tone, not new facts

### What NOT to Touch

- `CharacterBuilder` scene flow — don't change what scenes exist or how choices work
- `HookRefiner` — it already works; this story adds a parallel `PersonalitySynthesizer`
- Combat agent personality handling — it already reads `character.personality` for fighting style
- World state agent — personality data is narrator-facing, not world-state-facing

## Scope Boundaries

**In scope:**
- Personality synthesis from hooks + fragments during `CharacterBuilder.build()`
- Richer personality fields on Character model (backward-compatible)
- Updated `format_personality()` in narrator.py to use synthesized data
- Personality data persisted in character save
- Test coverage for synthesis from diverse hook combinations

**Out of scope:**
- Changing character creation scenes or flow
- Multi-session personality evolution (personality is set at creation, refined in future stories)
- NPC personality synthesis (NPCs are defined in genre packs)
- Combat personality bonuses (combat reads personality for flavor, not mechanics)

## AC Context

1. **Creation produces personality data:** After completing character creation with hooks of types ORIGIN, WOUND, GOAL, and TRAIT, `character.personality` contains a synthesized paragraph (not just comma-separated adjectives).

2. **Personality persists:** After save and reload, `character.personality` retains the full synthesized content.

3. **Narrator prompt includes personality:** `format_personality(character.personality)` produces a `[PERSONALITY]` block that the narrator can use to match narration voice to the character.

4. **Narration matches character:** Given a character with personality synthesized from "betrayal wound + revenge goal + bold trait," narrator output for that character references their driven, distrustful nature in how it describes their reactions and speech.

## Assumptions

- `HookRefiner` pattern (Claude subprocess for synthesis) is the right approach for personality synthesis
- Personality synthesis happens once during `build()`, not incrementally during each scene
- The existing `personality_fragments` list provides useful input but hooks are the primary signal
- Backward compatibility: code that reads `character.personality` as a string still works — the field just contains richer content
