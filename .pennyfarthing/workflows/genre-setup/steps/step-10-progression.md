# Step 10: Progression & Affinities

<purpose>
Design the affinity/progression system: what players improve at, how growth happens, what unlocks at each tier, and how different paths interact. This is the deepest design step in the workflow.
</purpose>

<instructions>
1. Review all prior steps: vision, rules, magic/powers design
2. Define affinity categories (4-8 growth tracks)
3. For each affinity: name, description, triggers, tier thresholds
4. For genres with magic: define per-tier unlocks and sub-paths
5. Define synergies between affinities
6. Set milestone categories, levels, and wealth tiers
7. Write progression.yaml to `genre_packs/{slug}/progression.yaml`
</instructions>

<output>
- 4-8 affinities defined with triggers and tier thresholds
- Per-tier unlocks for genres with supernatural powers
- Sub-paths and synergies for complex systems
- Milestone categories and level structure
- Wealth tiers defined
- `genre_packs/{slug}/progression.yaml` written
</output>

## How Progression Works

Sidequest uses an **affinity-based progression system** instead of XP:

- **Affinities** are growth tracks that increase when players DO things related to them
- **Triggers** are the actions/behaviors that increase an affinity
- **Tier thresholds** gate unlocks at different levels of mastery
- **Milestones** are narrative achievements that drive level advancement
- **Sub-paths** are specializations within an affinity
- **Synergies** are cross-affinity combinations that unlock unique abilities

## Reference: Two Complexity Levels

### Simple (low_fantasy) — No Per-Tier Unlocks

```yaml
affinities:
  - name: "Iron"
    description: "Combat prowess, physical dominance, martial skill"
    triggers:
      - "melee combat"
      - "weapon training"
      - "physical feats of strength"
      - "defending allies in battle"
    tier_thresholds: [5, 12, 25]

  - name: "Shadow"
    description: "Stealth, deception, subterfuge"
    triggers:
      - "sneaking past guards"
      - "picking locks or pockets"
      - "setting ambushes"
    tier_thresholds: [5, 12, 25]

milestone_categories:
  - "survival"
  - "discovery"
  - "connection"

milestones_per_level: 3
max_level: 10
```

### Complex (elemental_harmony) — Full Tier Unlocks, Sub-Paths, Synergies

```yaml
affinities:
  - name: "Fire"
    description: "Will, ambition, creation and destruction."
    triggers:
      - "aggressive channeling"
      - "striking first in combat"
      - "pushing through pain or fear"
    tier_thresholds: [6, 15, 30]
    unlocks:
      tier_0:
        name: "Ember"
        description: "Basic fire forms — sparks, warmth, simple flame."
        abilities:
          - "Produce flame from breath or fist"
          - "Heat objects by touch"
      tier_1:
        name: "Blaze"
        description: "Sustained fire channeling — combat-viable."
        abilities:
          - "Fire stream (sustained attack)"
          - "Fire shield (defensive wall)"
      tier_2:
        name: "Inferno"
        description: "Advanced fire mastery — area control."
        abilities:
          - "Fire vortex (area denial)"
          - "Forge channeling (shape metal with bare hands)"
      tier_3:
        name: "Corona"
        description: "Transcendent fire — lightning, blue flame."
        abilities:
          - "Lightning generation"
          - "Blue flame"
    sub_paths:
      - name: "Lightning Path"
        requirement: "tier_2 Fire + tier_1 Harmony"
        description: "Lightning is pure will without emotion."
      - name: "Forge Path"
        requirement: "tier_2 Fire + tier_1 Earth"
        description: "Shape metal with bare hands."

synergies:
  - elements: ["Fire", "Earth"]
    name: "Magma"
    requirement: "tier_2 in both"
    description: "Liquify stone into lava."
    unlocks: ["Lava flow", "Obsidian wall"]

milestone_categories:
  - mastery
  - compassion
  - courage
  - wisdom
  - sacrifice
  - balance

milestones_per_level: 2
max_level: 5
```

## Elicitation Questions

### 1. Complexity Level

> How complex should progression be?
>
> - **Simple** — Like low_fantasy. Affinities with triggers and thresholds, no per-tier unlocks. Good for mundane/realistic genres.
> - **Complex** — Like elemental_harmony. Full tier unlocks with named abilities, sub-paths, and synergies. Good for genres with supernatural powers.

### 2. Affinity Categories

> What are the 4-8 growth tracks? Each affinity represents a domain of skill or power that improves with use.
>
> For each affinity:
> - **Name** — evocative, genre-flavored
> - **Description** — one sentence
> - **Triggers** — 4-5 player actions that grow this affinity
> - **Tier thresholds** — 3 numbers (typically [5-10, 12-22, 25-40])

### 3. Per-Tier Unlocks (Complex Only)

> For each affinity, define what unlocks at each tier:
> - **tier_0** — basic abilities available from the start
> - **tier_1** — intermediate abilities (sustained, combat-viable)
> - **tier_2** — advanced abilities (area control, precision)
> - **tier_3** — transcendent abilities (the pinnacle)
>
> Each tier needs:
> - A name (e.g., "Ember", "Blaze", "Inferno", "Corona")
> - A description (one sentence)
> - 2-4 abilities (short descriptions)

### 4. Sub-Paths (Complex Only)

> Within each affinity, are there specializations?
> - What is the sub-path called?
> - What is the requirement? (e.g., "tier_2 Fire + tier_1 Earth")
> - What does it unlock?

### 5. Synergies (Complex Only)

> Do affinities combine? Define cross-affinity synergies:
> - Which two affinities combine?
> - What is the synergy called?
> - What tier is required in each?
> - What abilities unlock?

### 6. Milestone Categories

> What kinds of achievements drive level advancement? List 4-6 categories.
>
> Examples: mastery, compassion, courage, wisdom, sacrifice, survival, discovery, connection, triumph

### 7. Level Structure

> - **milestones_per_level** — how many milestones to level up? (2-3)
> - **max_level** — highest level achievable? (5-10)
> - **level_bonuses** — what does each level grant?

### 8. Wealth Tiers

> Define 4-7 named wealth tiers:
> ```yaml
> wealth_tiers:
>   - max_gold: 50
>     label: "Wanderer"
>   - max_gold: 200
>     label: "Established"
>   - max_gold: null
>     label: "Master"
> ```

## Output: progression.yaml

Write the full progression file matching the complexity level chosen.

Save to: `genre_packs/{slug}/progression.yaml`

## SUCCESS CRITERIA

- 4-8 affinities defined with genre-native names
- Every affinity has at least 4 triggers
- Tier thresholds are balanced (not too easy, not too grindy)
- For complex systems: sub-paths and synergies create interesting choices
- Milestone categories match the genre's values
- Wealth tiers are genre-appropriate
- progression.yaml written and valid YAML

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-inventory" next="step-11-inventory">
    Progression locked in — continue to Inventory & Currency
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to adjust affinities or unlocks
  </case>
  <case value="back-to-magic" next="step-09-magic">
    Back — progression design changes the magic system
  </case>
</switch>
