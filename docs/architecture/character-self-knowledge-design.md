# Architecture Design: Character Self-Knowledge

**Author:** Architect (Leonard of Quirm)
**Date:** 2026-03-25
**Brief:** `docs/briefs/character-self-knowledge.md`
**Status:** Design Complete — Ready for Story Breakdown

## Design Philosophy: Reuse First

The character model already stores hooks, backstory, known_abilities, relationships, personality, lore_anchors, and progression. The narrator already formats character context via `format_character_context()` and `format_hooks_context()`. The problem is threefold:

1. **Abilities are opaque** — `known_abilities` is a `list[str]` of bare names (e.g., "Root Bond"). No descriptions, no experiential framing, no limits.
2. **Narrator doesn't proactively use character knowledge** — it receives character context but treats abilities as inventory, not as lenses that shape perception.
3. **No player-facing reference** — the server exposes `abilities` in the character endpoint but there's no narrative-voiced character sheet.

## Existing Infrastructure Audit

| Component | What It Does Now | Gap |
|-----------|-----------------|-----|
| `Character.known_abilities` | `list[str]` of ability names | No descriptions, no experiential framing, no limits |
| `Character.hooks` | `list[NarrativeHook]` — player-authored facts with type/source | Hooks are narrator-only context; not surfaced to player as self-knowledge |
| `format_character_context()` | Formats abilities as bullet list of names | Narrator sees "Root Bond" but nothing about what it feels like |
| `format_hooks_context()` | Lists authorized backstory facts | Used for narrator authorization, not ability-aware narration |
| `format_ability_failure_instructions()` | Tells narrator how to narrate failed attempts | Already exists — good, but only covers failure, not proactive use |
| `ProgressionConfig.affinities` | Affinities with tiers, thresholds, triggers | Affinities track advancement but don't describe experiential effects |
| `AffinityDefinition.unlocks` | `tier_N.abilities: list[str]` | Just names. No descriptions. |
| `power_tiers.yaml` | Per-class visual descriptions at each level range | Rich prose for *appearance* but nothing for *abilities* |
| Server `/character` endpoint | Returns abilities list | Raw data, no narrative framing |
| `CharacterBuilder.build()` | Produces Character with hooks and lore_anchors | Hooks capture *backstory*, not *ability experience* |

## Architecture: Four Extensions

### Extension 1: Ability Descriptions in Genre Pack (Schema Enhancement)

**What changes:** `AffinityDefinition.unlocks` gains experiential descriptions alongside ability names.

**Current schema (progression.yaml):**
```yaml
affinities:
  - name: "Iron"
    description: "Combat prowess, physical dominance, martial skill"
    unlocks:
      tier_0:
        abilities: ["Shield Bash", "Riposte"]
      tier_1:
        abilities: ["Battle Cry", "Armor Break"]
```

**New schema:**
```yaml
affinities:
  - name: "Iron"
    description: "Combat prowess, physical dominance, martial skill"
    unlocks:
      tier_0:
        abilities:
          - name: "Shield Bash"
            experience: >-
              The weight of the shield becomes an extension of your arm.
              When you drive it forward, you feel the impact travel through
              your shoulder like a bell being struck. You've learned to read
              the moment when an enemy overcommits — that's when you push.
            limits: >-
              Heavy armor slows the recovery. After a bash, your shield arm
              drops for a heartbeat. Against something truly massive, you
              feel the shock reverberate — your teeth ache, your grip wavers.
          - name: "Riposte"
            experience: >-
              Time slows when someone swings at you. Not literally — but your
              body reads the arc before your mind catches up. The counterstrike
              comes from the same place as breathing. You don't decide to
              riposte. Your sword simply answers.
            limits: >-
              It only works when you can see the attack coming. From behind,
              from ambush, from an unseen archer — your body has nothing to
              read, and the riposte instinct stays silent.
```

**Backward compatibility:** If `abilities` contains plain strings, treat as current behavior (name only, no description). If it contains dicts with `name`/`experience`/`limits`, use the rich format. The Pydantic model handles both.

**For genre packs without progression.yaml** (like mutant_wasteland): Add a new `abilities.yaml` file that defines class-specific abilities with experiential descriptions. The loader checks for progression unlocks first, falls back to abilities.yaml.

**Implementation surface:**
- `sidequest/genre/models.py` — new `AbilityDefinition` model (name, experience, limits); update unlock schema
- Genre pack YAML files — enrich existing ability entries
- `sidequest/game/progression.py` — `resolve_abilities()` returns `AbilityDefinition` objects, not bare strings
- `sidequest/game/character.py` — `known_abilities` becomes `list[AbilityDefinition]` (or a new `known_ability_details` field for backward compat)

### Extension 2: Ability-Aware Narrator Prompt (Narrator Enhancement)

**What changes:** The narrator receives ability descriptions as perception lenses, not inventory items.

**Current format in narrator prompt:**
```
### Abilities
- Shield Bash
- Riposte
```

**New format:**
```
### Character Perception (ability-driven)
This character has abilities that shape how they perceive the world.
When the scene contains elements that interact with these abilities,
describe what the CHARACTER senses — not what a generic observer would see.

ABILITY: Root Bond
The character feels root networks the way you feel heat — proximity,
intensity, direction. When roots are near, their skin prickles. When
roots are active (growing, signaling), they hear a low hum only they
can perceive.
LIMITS: Overwhelming networks (deep forest, Greenfolk territory)
become noise — like trying to hear a conversation in a stadium.
Pushing through the noise causes nosebleeds and migraine.

ABILITY: Scrap Sense
The character can feel pre-war tech through walls — a metallic taste
at the back of the tongue, stronger for powered devices.
LIMITS: Range is about 30 feet. Radiation sources create false
positives. Fatigues after extended use (hands shake).
```

**Narrator instruction addition:**
```
[CHARACTER PERCEPTION]
When a CHARACTER PERCEPTION block is present, the character's abilities
shape what they notice. A root-bonder near roots FEELS them without
trying. A synth near pre-war tech TASTES metal. These are involuntary
perceptions — the character doesn't activate them. Their body just knows.

Describe these perceptions naturally in your narration. Do not announce
them as ability activations. The character doesn't think "my Root Bond
ability is detecting roots." They think "my skin is prickling again."

When a player establishes a personal ritual or physical tell for using
an ability (crossing eyes to focus telepathy, humming to amplify
vibrations), remember and reference it in future narration.
```

**Implementation surface:**
- `sidequest/agents/narrator.py` — new `format_ability_perception()` function, replaces current bare bullet list
- `sidequest/prompt_builder.py` — use new formatter in `_build_narrator_context()`
- No new state. Uses ability descriptions from Extension 1.

### Extension 3: Player-Facing Character Sheet (Client Integration)

**What changes:** Players can access a genre-voiced character sheet via command.

**Server side:** The `/character` endpoint already returns character data. Extend it with a `narrative_sheet` field that renders the character's profile in genre-appropriate voice.

**How the narrative sheet is generated:**

Option A (preferred): **Template-based, per genre pack.** Each genre pack includes a `sheet_template.md` (or equivalent) that defines how to present character data narratively. The template uses Jinja-style variables:

```yaml
# genre_packs/mutant_wasteland/sheet_voice.yaml
sheet_style: "wasteland journal"
sections:
  identity: >-
    {{ name }}. {{ race }}. {{ class }} — tier: {{ power_tier_label }}.
    {{ description }}
  abilities: >-
    What you can do — and what it costs you:
    {% for ability in abilities %}
    {{ ability.name }}: {{ ability.experience }}
    The limit: {{ ability.limits }}
    {% endfor %}
  knowledge: >-
    What you know:
    {% for hook in hooks %}
    {% if hook.type in ['ORIGIN', 'RELATIONSHIP', 'GOAL'] %}
    - {{ hook.text }}
    {% endif %}
    {% endfor %}
  relationships: >-
    People who matter:
    {% for rel in relationships %}
    - {{ rel.name }}: {{ rel.description }}
    {% endfor %}
```

Option B: **LLM-generated on demand.** When player requests `/sheet`, pass character data to a one-shot Claude call with genre tone instructions. More flexible but slower and costs a call.

**Recommendation:** Option A for structured data (abilities, stats, relationships). Option B as an optional enrichment for the backstory section, cached after first generation.

**Client side:** The React client renders the narrative sheet. Could be a slide-out panel, a dedicated `/sheet` route, or a context-sensitive overlay. UX design is Adora Belle's problem.

**Implementation surface:**
- Genre pack addition: `sheet_voice.yaml` or section in `prompts.yaml`
- `sidequest/server/app.py` — extend character endpoint with `narrative_sheet` field
- `sidequest/game/character.py` — `to_narrative_sheet(genre_pack)` method
- Client: new component (React, deferred to client epic)

### Extension 4: Knowledge Accumulation (Play-Derived Knowledge)

**What changes:** Characters accumulate knowledge during play, and the narrator accounts for it.

**Current state:** Characters have hooks (from chargen), lore_anchors (from chargen), and narrative_log entries (from world_state agent). But there's no structured "what does this character know?" state.

**New field on Character:**

```python
class KnownFact(BaseModel):
    """Something the character has learned during play."""
    fact: str                          # "The Syndicate is moving crates at night"
    source: str                        # "Overheard at the market"
    session_acquired: int | None = None  # When learned
    category: str = "observation"      # observation | secret | lore | relationship

known_facts: list[KnownFact] = Field(default_factory=list)
```

**How facts accumulate:**

The **world_state agent** already processes each turn and emits structured patches. Add a new patch field:

```python
# In WorldStatePatch
character_knowledge: list[dict[str, str]] | None = None
# e.g., [{"character": "Kael", "fact": "The Syndicate is moving crates", "source": "Overheard at market"}]
```

World state agent instruction addition:
```
[CHARACTER KNOWLEDGE]
When the narrative reveals information to a specific character — through
conversation, observation, discovery, or deduction — record it:
{
  "character_knowledge": [
    {"character": "Kael", "fact": "The Syndicate is moving sealed crates after dark", "source": "Observed in the market district"}
  ]
}

Only record facts the CHARACTER would know — not player meta-knowledge.
A character who was elsewhere during a conversation doesn't learn what was said.
```

**How the narrator uses accumulated knowledge:**

`format_ability_perception()` (from Extension 2) also includes a `KNOWN FACTS` section — a compact list of what this character has learned. The narrator can reference these facts proactively: "You remember the crates from last night. These look the same."

**Implementation surface:**
- `sidequest/game/character.py` — add `KnownFact` model, `known_facts` field
- `sidequest/agents/world_state.py` — add `character_knowledge` to WorldStatePatch, add prompt instructions
- `sidequest/game/state.py` — `apply_patch()` handles `character_knowledge`
- `sidequest/agents/narrator.py` — include known facts in character perception block
- Session persistence — known_facts serialize/deserialize with Character (Pydantic handles it)

### Bonus: Ability Tell Persistence

**What changes:** When a player establishes a physical tell for using an ability (crossing eyes for telepathy), it becomes permanent character knowledge.

**This is a special case of Extension 4.** The world_state agent can detect ability-use patterns and record them:

```python
# New KnownFact category
category: "ability_tell"
# e.g., fact: "Crosses eyes to focus telepathy", source: "Self-discovered, session 3"
```

The narrator prompt includes ability tells alongside ability descriptions:
```
ABILITY: Telepathy
[experience description]
YOUR TELL: You cross your eyes to focus. It's become instinct.
```

**Implementation:** No new infrastructure. Uses KnownFact with `category="ability_tell"`. World state agent prompt includes instruction to detect and record ability tells.

## Data Flow

```
Genre Pack                          Play Session
    │                                    │
    ├── progression.yaml                 ├── World State Agent
    │   (ability definitions             │   (detects knowledge,
    │    with experience/limits)         │    ability tells)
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

## What We're NOT Building

- **No knowledge graph.** Known facts are a flat list, not a relational database. Simple is right for now.
- **No AI memory system.** Facts are structured data in game state, not RAG embeddings. The lore retriever already handles semantic search for world lore.
- **No ability simulation.** We don't model ability mechanics — we describe how they *feel*. The genre rulebook stays behind the screen.
- **No tutorial system.** The character sheet and ability-aware narration replace the need for tutorials.

## Risk Assessment

| Risk | Mitigation |
|------|-----------|
| Ability descriptions are prose-heavy, bloating narrator prompt | Budget: max 100 tokens per ability. 4 abilities = 400 tokens. Manageable. |
| World state agent generates too many KnownFacts | Rate limit: instruction says "significant information only." Can also cap list and prune old facts. |
| Genre pack authors struggle to write experiential ability descriptions | Provide examples. Can also use LLM to draft descriptions from ability names + genre tone. |
| Narrative sheet feels static | Cache-invalidate on level-up, new relationships, new discoveries. Option B (LLM enrichment) adds freshness. |
| Ability tells overwhelm narrator context | Limit to 1 tell per ability. Recent/most-used only if many. |

## Story Breakdown Recommendation

| Story | Scope | Points | Dependencies |
|-------|-------|--------|-------------|
| AbilityDefinition model + schema | models.py, progression.py | 2 | None |
| Ability perception narrator format | narrator.py, prompt_builder.py | 3 | Story 1 |
| Ability experience/limits for low_fantasy | progression.yaml | 2 | Story 1 |
| Ability experience/limits for mutant_wasteland | abilities.yaml (new) | 2 | Story 1 |
| KnownFact model + world state integration | character.py, world_state.py, state.py | 3 | None |
| Known facts in narrator prompt | narrator.py | 2 | Stories 2 + 5 |
| Narrative character sheet (server) | character.py, server/app.py, sheet_voice.yaml | 3 | Story 1 |
| Narrative character sheet (client) | React component | 3 | Story 7 + client epic |
| Ability tell persistence | world_state.py prompt, KnownFact | 1 | Story 5 |

Stories 1, 5 can be parallelized. Story 2 depends on 1. Stories 3, 4 depend on 1. Story 6 depends on 2 + 5. Story 7 depends on 1. Story 8 depends on 7. Story 9 depends on 5.

## Shared Design Surface with Active World Pacing

Both designs modify `PromptBuilder._build_narrator_context()`. The zone ordering should be:

1. Corrections block (existing)
2. Active character block (existing, expanded with ability perception)
3. **Scene directive** (from Active World Pacing)
4. World state block (existing)
5. Other party members (existing)
6. Lore retrieval (existing)
7. Quests + ability failure instructions (existing)

Character perception goes with the character. Scene directive goes after character — the player sees the world through their ability-shaped eyes, then the world does things.
