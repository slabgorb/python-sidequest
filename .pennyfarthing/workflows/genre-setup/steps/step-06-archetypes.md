# Step 6: NPC Archetypes

<purpose>
Define 6-8 NPC archetype templates that serve as building blocks for procedurally generated NPCs. Each archetype defines personality, typical stats, inventory, and dialogue style.
</purpose>

<instructions>
1. Review genre vision, rules, and cultures from prior steps
2. Elicit 6-8 NPC archetypes that feel genre-native
3. For each archetype: define personality, classes, races, stats, inventory, dialogue quirks
4. Set disposition defaults (how NPCs feel about strangers)
5. Write archetypes.yaml to `genre_packs/{slug}/archetypes.yaml`
</instructions>

<output>
- 6-8 NPC archetypes defined with full detail
- Each archetype has personality traits, stat ranges, inventory hints, and dialogue quirks
- Archetypes cover a range of social roles and dispositions
- `genre_packs/{slug}/archetypes.yaml` written
</output>

## How Archetypes Work

NPC archetypes are templates the NPC agent uses to generate populated characters. When the system needs a blacksmith, merchant, or guard, it selects an appropriate archetype and personalizes it with culture-specific naming, inventory from the item catalog, and situational context.

Each archetype defines:
- **personality_traits** — 3 adjectives that guide NPC behavior
- **typical_classes** — which character classes this archetype usually has
- **typical_races** — which races/origins this archetype usually appears as
- **stat_ranges** — min/max for relevant stats (only the stats that matter for this role)
- **catalog_items** — item IDs from inventory.yaml that this archetype carries
- **inventory_hints** — freeform items that add flavor but are not catalog items
- **dialogue_quirks** — 2 specific behavioral notes for how this NPC talks
- **disposition_default** — initial attitude toward strangers (-100 to +100)

## Reference: low_fantasy archetypes.yaml

```yaml
- name: Grizzled Veteran
  description: >-
    A former soldier who survived the civil war and now scrapes by on
    odd jobs and old debts...
  personality_traits:
    - stoic
    - pragmatic
    - haunted by past violence
  typical_classes:
    - Fighter
  typical_races:
    - Human
    - Dwarf
  stat_ranges:
    strength: [14, 18]
    constitution: [12, 16]
  catalog_items:
    - sword_iron
    - leather_armor_worn
  inventory_hints:
    - flask of cheap spirits
  dialogue_quirks:
    - speaks in short, clipped sentences
    - pauses before answering, as if weighing whether you are worth the breath
  disposition_default: 5

- name: Zealous Inquisitor
  description: >-
    A member of the Order of the Ashen Veil tasked with rooting out
    arcane corruption...
  personality_traits:
    - fanatical
    - incorruptible
    - terrifyingly calm
  typical_classes:
    - Cleric
    - Fighter
  typical_races:
    - Human
  stat_ranges:
    wisdom: [14, 18]
    charisma: [12, 16]
  inventory_hints:
    - holy symbol of the Pale Fire
    - manacles
    - sealed writs of inquisition
  dialogue_quirks:
    - frames every statement as a gentle question that is not actually optional
    - quotes scripture before and after threatening you
  disposition_default: -20
```

## Elicitation Questions

### 1. Archetype Roster

> List 6-8 NPC archetypes that populate this genre's world. Think about the people players will meet most often: merchants, guards, leaders, outcasts, specialists.
>
> For each, give:
> - **Name** — a descriptive title (e.g., "Grizzled Veteran", not just "Fighter")
> - **One-sentence concept** — who is this person?

### 2. For Each Archetype

Go through each archetype and ask:

> **{Archetype Name}:**
>
> - **Description** — 2-3 sentences. Who is this person? What is their deal?
> - **Personality** — 3 traits (adjectives or short phrases)
> - **Typical classes** — which 1-2 classes from rules.yaml?
> - **Typical races/origins** — which 1-3 races from rules.yaml?
> - **Key stats** — which 1-2 stats are high? What range? (format: [min, max])
> - **Inventory** — what do they carry? (2-4 items, can be freeform)
> - **Dialogue quirks** — 2 specific notes about how they talk or behave in conversation
> - **Disposition** — how do they feel about armed strangers? (-100 hostile to +100 friendly)

### 3. Coverage Check

Verify the archetype roster covers these roles:
- Someone who **sells things**
- Someone who **knows things**
- Someone who **fights**
- Someone who **governs or enforces rules**
- Someone **on the margins** (outcast, criminal, mystic)
- Someone **ordinary** (innkeeper, farmer, worker)

Not every role needs its own archetype, but the set should not have blind spots.

## Output: archetypes.yaml

```yaml
- name: {Archetype Name}
  description: >-
    {2-3 sentences}
  personality_traits:
    - {trait1}
    - {trait2}
    - {trait3}
  typical_classes:
    - {Class}
  typical_races:
    - {Race}
  stat_ranges:
    {stat}: [{min}, {max}]
  catalog_items:
    - {item_id}  # from inventory.yaml, if applicable
  inventory_hints:
    - {freeform item description}
  dialogue_quirks:
    - {specific behavioral note}
    - {specific behavioral note}
  disposition_default: {-100 to 100}
```

Save to: `genre_packs/{slug}/archetypes.yaml`

## Archetype Design Tips

- **Disposition matters** — a -20 means the NPC starts suspicious. A +15 means they are warm. Zero is neutral.
- **Quirks are the secret sauce** — generic traits like "friendly" are boring. "Wipes the same spot on the bar while talking" is memorable.
- **Stat ranges should be narrow** — [14, 18] is good. [8, 18] means nothing.
- **Keep catalog_items minimal** — 1-2 items from the actual catalog. Use inventory_hints for flavor items.

## SUCCESS CRITERIA

- 6-8 archetypes defined with full detail
- Every archetype has 2 specific dialogue quirks (not generic)
- Stat ranges are narrow and meaningful
- Dispositions range from hostile to friendly
- Archetypes feel genre-native (not transplanted from D&D)
- archetypes.yaml written and valid YAML

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-char-creation" next="step-07-char-creation">
    Archetypes locked in — continue to Character Creation
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to adjust an archetype
  </case>
  <case value="back-to-corpora" next="step-05-corpora">
    Back — I want to adjust the naming first
  </case>
</switch>
