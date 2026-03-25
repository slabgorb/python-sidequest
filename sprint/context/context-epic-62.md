# Epic 62: Character Self-Knowledge

## Overview

Players create rich characters during character generation — backstory, abilities, mutations/magic, relationships — and then have no way to access that information during play. The result is gameplay amnesia: players constantly ask "what can I do?" and "what do I know?" The narrator *can* deliver ability-aware narration but doesn't do it unprompted — during playtesting, a player had to physically cross their character's eyes (an in-character trick) to get the narrator to describe how their telepathy works.

This epic adds four extensions to existing systems:
1. **AbilityDefinition model** — abilities gain experiential descriptions and limits in genre voice
2. **Ability-aware narrator** — the narrator proactively uses character abilities as perception lenses
3. **Knowledge accumulation** — characters learn things during play and the narrator accounts for it
4. **Narrative character sheet** — players can access a genre-voiced character reference

**Priority:** P1
**Repo:** sidequest (standalone)
**Stories:** 10 (23 points)

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **Product Brief** (`docs/briefs/character-self-knowledge.md`) | Problem statement, R1-R4 requirements, eye-crossing example, SOUL alignment |
| **Architecture Design** (`docs/architecture/character-self-knowledge-design.md`) | Extensions 1-4, data flow, story breakdown, ability tell persistence |
| **SOUL.md** | Agency, Diamonds and Coal, Tabletop First Then Better |
| **Brainstorm Results** (in conversation history) | 17 ideas generated, 4 selected for action, clustering by theme |

## Background

### The Playtesting Problem

During mutant_wasteland playtesting, the player repeatedly said "I review my knowledge about..." — asking the system to replay information from chargen. They had mental abilities but couldn't determine what those abilities enabled them to do. The genre rulebook exists behind the screen, but nothing communicates ability boundaries to the player in narrative terms.

**The eye-crossing hack:** The player made their character cross their eyes to "focus on other people's thoughts." This was a trick to get the narrator to describe how the telepathy works. Without the trick — vague or no response. With it — rich sensory detail about thought-shapes and pressure. The narrator *can* do this; it just doesn't do it *unprompted*.

### What Exists Now

- **`Character.known_abilities`** (`list[str]`): Bare ability names (e.g., "Root Bond", "Shield Bash"). No descriptions.
- **`format_character_context()`**: Formats abilities as a bare bullet list of names. No experiential framing.
- **`format_ability_failure_instructions()`**: Already tells narrator how to narrate failed attempts in-fiction. Good pattern, but only covers failure.
- **`ProgressionConfig.affinities`**: Affinities with tiers, thresholds, triggers, unlocks. Unlocks contain bare ability names.
- **`power_tiers.yaml`**: Rich prose for character *appearance* at each power level. No equivalent for *abilities*.
- **`NarrativeHook`**: Player-authored backstory facts with typed categories. Narrator-only context.
- **Server `/character` endpoint**: Returns abilities as a raw list. No narrative framing.
- **`CharacterBuilder.build()`**: Produces Character with hooks and lore_anchors but no ability descriptions.

### Key Design Decisions

1. **Genre rulebook stays behind the screen.** Players never see "Telepathy Rank 2: DC 15, range 30ft." They experience "I can feel the shape of someone's thoughts — pressure, not words."
2. **Abilities are perception lenses.** The narrator doesn't just list what you can do — it shows you the world *through* your abilities. A root-bonder near roots *feels* them. A synth near pre-war tech *tastes* metal.
3. **Knowledge grows with play.** What you know at session 5 is more than session 1. The world_state agent records discoveries as `KnownFact` entries.
4. **Ability tells become permanent.** When a player establishes a ritual for using an ability (crossing eyes for telepathy), it becomes permanent character knowledge the narrator references automatically.
5. **Backward compatible.** If `abilities` contains plain strings, treat as current behavior. Rich format is opt-in per genre pack.

## Technical Architecture

### Data Flow

```
Genre Pack                          Play Session
    │                                    │
    ├── progression.yaml                 ├── World State Agent
    │   (AbilityDefinition with          │   (detects knowledge,
    │    experience + limits)            │    ability tells)
    │                                    │
    ▼                                    ▼
AbilityDefinition models            KnownFact models
    │                                    │
    ▼                                    ▼
format_ability_perception() ◄────────────┘
    │
    ├── CHARACTER PERCEPTION block (narrator prompt)
    │   (abilities as sensory lenses + known facts)
    │
    ├── to_narrative_sheet() (player-facing)
    │   (genre-voiced character reference)
    │
    ▼
Narrator responds with ability-aware narration
```

### Shared Surface with Epic 61

Both epics modify `PromptBuilder._build_narrator_context()`. Zone ordering:

1. Corrections block (existing)
2. Active character block (existing, expanded with **ability perception** — Epic 62)
3. **Scene directive** (Epic 61)
4. World state block (existing)
5. Other party members (existing)
6. Lore retrieval (existing)
7. Quests + ability failure instructions (existing)

Character perception goes with the character. Scene directive goes after — the player sees the world through their ability-shaped eyes, then the world does things.

## Story Dependencies

```
62-1 (AbilityDefinition model)  ──┬──► 62-2 (narrator format)
                                   ├──► 62-3 (low_fantasy content)
                                   ├──► 62-4 (mutant_wasteland content)
                                   └──► 62-7 (narrative sheet)

62-5 (KnownFact model)  ──┬──► 62-6 (known facts in narrator)
                            └──► 62-8 (ability tell persistence)

62-2 + 62-5 ──► 62-6 (both feed narrator prompt)
```

Stories 62-1 and 62-5 can be parallelized. Content stories (62-3, 62-4) depend on 62-1. Story 62-6 depends on both 62-2 and 62-5. 62-9 (end-to-end wiring) requires 62-1 + 62-2 + 62-5 + 62-6. 62-10 (React client) requires 62-7.
