---
parent: 18-context.md
workflow: tdd
---
# Story 18-13: Guided creation agent — conversational character building

## Business Context

The tweaker player wants to co-create — not pick from a menu, not write a manifesto, but have a conversation. The system proposes, the player reacts, and the character emerges from the dialogue. "I'm picturing someone from the borderlands..." "Yeah, but she's fascinated by city folk, not suspicious."

This mode is the most complex to get right because it needs to feel natural while still mapping to the same mechanical choices the other modes use. The genre pack defines what's mechanically possible; the conversation is how the player navigates it.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/agents/guided_creation.py` | **New.** `GuidedCreationAgent` — Claude subprocess driving conversational creation |
| `sidequest/game/character_builder.py` | Add `guided_step()` method for per-turn conversation processing |

### Agent Design

The `GuidedCreationAgent` manages a multi-turn conversation:

1. **Opening:** Agent proposes a starting concept based on the first scene's options (e.g., faction choice presented as a character sketch, not a menu)
2. **Refinement:** Player reacts — accepts, modifies, or redirects. Agent adjusts the concept and moves to the next scene's decision space
3. **Convergence:** After covering all required scenes conversationally, agent presents a summary for confirmation
4. **Build:** Confirmed concept maps to `CharacterBuilder.choose()` calls for each scene

### Conversation-to-Choice Mapping

The agent's system prompt includes the full `CharCreationScene` list with choices and `mechanical_effects`. As the conversation progresses, the agent internally tracks which scene choice best matches the player's stated preferences:

```
Scene: faction
Player said: "fascinated by city folk, joined militia to get out"
Best match: Thornweave Circle (curiosity, seeking)
Confidence: 0.8 (militia background suggests Ironbound overlap)
→ Present as: "scholars and seekers rather than warriors — want to lean in?"
```

The agent never shows numbered choices. Instead, it narrates the decision space and lets the player's natural language drive selection.

### Patterns to Follow

- **Claude subprocess:** Multi-turn via conversation history passed to each `claude -p` call. Each turn includes full conversation history + system prompt with scene data
- **Scene coverage tracking:** Agent tracks which scenes have been "covered" by the conversation. All required scenes must be addressed before build
- **Personality extraction:** Guided mode naturally produces rich personality data — the conversation itself is personality. Connect to 18-2 for extraction
- **Conlang names:** If the player doesn't provide a name, the agent suggests genre-appropriate names using culture naming patterns

### What NOT to Touch

- `CharCreationScene` model — guided mode reads scenes as background context, not as UI elements
- Freeform agent (18-12) — different pattern (single-turn concept mapping vs multi-turn conversation)
- Other agents — they receive the Character, not the creation conversation

## Scope Boundaries

**In scope:**
- `GuidedCreationAgent` with multi-turn Claude subprocess
- `CharacterBuilder.guided_step(player_input)` method
- Scene coverage tracking (all required scenes addressed)
- Conversation → choice mapping logic
- Summary presentation before final build
- Tests for diverse conversation paths

**Out of scope:**
- Freeform mode (18-12)
- Lore hook weaving (18-14) — guided mode produces hooks naturally, but the validation gate is 18-14's concern
- World-shaping (18-15) — guided mode can surface inventions, but canonization is 18-15
- Conversation UI (Rich TUI or PySide6 chat rendering) — agent produces text, client renders it

## AC Context

1. **Conversational flow covers all scenes:** A guided creation session addresses every required `CharCreationScene` through natural conversation, without presenting numbered menus.

2. **Player reactions adjust mapping:** When the player modifies the agent's proposal ("not suspicious of city folk — fascinated"), the agent's internal scene-choice mapping updates accordingly.

3. **Summary before build:** Before finalizing, the agent presents a character summary showing all derived hooks, stats, and personality for the player to confirm or adjust.

4. **Maps to valid Character:** The guided conversation produces a mechanically valid `Character` with the same fields as Quick Start mode — stats, abilities, hooks, personality.

5. **Conversation length bounded:** The agent converges within 8-12 exchanges. After covering all scenes, it moves to summary regardless of whether the player continues adding details.

6. **Rich personality data:** The conversation transcript feeds into personality extraction (18-2), producing richer personality data than menu-driven fragments.

## Assumptions

- Multi-turn conversation via Claude subprocess is feasible — each turn sends full history (character creation conversations are short, ~2K tokens total)
- The agent can reliably map natural language preferences to the closest scene choice — edge cases fall back to explicit clarification ("Would you say you're more drawn to magic or martial training?")
- 8-12 exchanges is enough to cover 4-6 scenes conversationally
- The guided agent's personality is the Narrator voice from the genre pack — it should feel like the game world is getting to know you
