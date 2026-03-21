# Step 2: Rules & Mechanics Foundation

<purpose>
Define the mechanical backbone of the genre: stats, classes, races/origins, lethality, magic level, stat generation, and HP formula. This drives character creation and combat.
</purpose>

<instructions>
1. Review the genre vision from step 1 (read pack.yaml)
2. Present existing rules.yaml files as reference points
3. Elicit stat names (ability scores)
4. Elicit classes/archetypes and races/origins
5. Determine magic level, lethality, and stat generation method
6. Define HP formula and class HP bases
7. Set default character values
8. Define encounter tension levels
9. Write rules.yaml to `genre_packs/{slug}/rules.yaml`
</instructions>

<output>
- Ability score names defined
- Classes and races/origins listed
- Magic level and lethality calibrated
- Stat generation method chosen
- HP formula and class bases set
- Default values configured
- `genre_packs/{slug}/rules.yaml` written
</output>

## Reference: Existing rules.yaml Files

### low_fantasy (D&D-adjacent, gritty)
```yaml
stat_generation: point_buy
point_buy_budget: 27
magic_level: low
ability_score_names: [STR, DEX, CON, INT, WIS, CHA]
allowed_classes: [Fighter, Ranger, Rogue, Cleric, Druid, Bard, Barbarian, Monk, Wizard]
allowed_races: [Human, Dwarf, Elf, Halfling]
hp_formula: "class_base * level"
custom_rules:
  rest_variant: gritty_realism
  encumbrance: variant
  injuries: lingering
```

### elemental_harmony (Avatar-inspired, elemental)
```yaml
stat_generation: point_buy
point_buy_budget: 24
magic_level: high
ability_score_names: [Vigor, Agility, Resilience, Insight, Attunement, Presence]
allowed_classes: [Firebender, Earthbender, Waterbender, Airbender, Non-Bender, Spirit-Touched]
allowed_races: [Fire Nation, Earth Kingdom, Water Tribe, Air Nomad, Spirit-Touched]
```

### mutant_wasteland (post-apocalyptic, survival)
```yaml
stat_generation: roll
magic_level: none
ability_score_names: [Brawn, Reflex, Grit, Savvy, Instinct, Presence]
allowed_classes: [Scavenger, Enforcer, Medic, Tinker, Mutant, Scout]
allowed_races: [Pure Human, Mutant, Ghoul-Touched, Synth-Raised, Tribal]
```

## Elicitation Questions

### 1. Ability Scores

> What are the core stats in this genre? Standard D&D uses STR/DEX/CON/INT/WIS/CHA. Other genres rename them to fit their flavor.
>
> How many stats? (Typically 4-6.) What are they called?

### 2. Classes / Archetypes

> What roles can a player character fill? List 4-9 classes or archetypes. These should feel genre-native, not D&D imports (unless the genre IS D&D-adjacent).

### 3. Races / Origins

> What are the playable races, species, or origins? These can be biological (Elf, Mutant) or cultural (Fire Nation, Tribal). List 3-6.

### 4. Magic Level

> How much magic/supernatural power exists in this world?
> - **none** — No magic. Period.
> - **low** — Magic exists but is rare, feared, and dangerous
> - **medium** — Magic is known but not common; specialists wield it
> - **high** — Magic is widespread and central to the setting
> - **extreme** — Everything is magical; the world runs on it

### 5. Lethality

> How deadly is the world?
> - **forgiving** — Hard to die, easy to recover
> - **moderate** — Death is possible with bad decisions
> - **gritty** — Wounds linger, resources scarce, death is real
> - **lethal** — One bad fight can kill you

### 6. Stat Generation

> How are stats determined at character creation?
> - **point_buy** — Spend a budget (most balanced, budget typically 20-30)
> - **roll** — Random generation (more swingy, more fun for some)
> - **array** — Choose from a fixed set of values
> - **narrative** — Stats emerge from character creation choices

### 7. HP Formula

> How is health calculated? Common formulas:
> - `class_base * level` — Simple scaling (low_fantasy)
> - `class_base + (con_mod * level)` — CON matters
> - `flat` — Fixed HP, no scaling (very lethal)

### 8. Defaults

> What does a blank/default character look like?
> - Default class, race, HP, AC/defense
> - Default starting location and time of day

### 9. Custom Rules

> Any genre-specific rule tweaks? Examples:
> - Rest variant (gritty_realism, standard, heroic)
> - Encumbrance (strict, variant, none)
> - Injury system (lingering, temporary, none)
> - Mutation system, corruption system, etc.

## Output: rules.yaml

Write using the full structure. Example:

```yaml
stat_generation: {method}
point_buy_budget: {N}  # if point_buy
magic_level: {none|low|medium|high|extreme}

allowed_classes:
  - {Class1}
  - {Class2}

allowed_races:
  - {Race1}
  - {Race2}

hp_formula: "{formula}"

ability_score_names:
  - {STAT1}
  - {STAT2}

stat_display_fields:
  - hp
  - max_hp
  - ac

class_hp_bases:
  {Class1}: {N}
  {Class2}: {N}

default_class: {Class}
default_race: {Race}
default_hp: {N}
default_ac: {N}
default_location: "{description}"
default_time_of_day: {time}

custom_rules:
  {rule}: {value}

encounter_base_tension:
  random: 0.10
  ambush: 0.30
  boss: 0.40
  final: 0.50
```

Save to: `genre_packs/{slug}/rules.yaml`

## SUCCESS CRITERIA

- All ability scores named and consistent with genre flavor
- Classes feel genre-native (not copy-pasted from D&D)
- Magic level matches the vision from step 1
- HP formula and defaults are internally consistent
- rules.yaml written and valid YAML

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-axes" next="step-03-axes">
    Rules locked in — continue to Tone Axes
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to change something
  </case>
  <case value="back-to-vision" next="step-01-vision">
    Back — the rules made me rethink the vision
  </case>
</switch>
