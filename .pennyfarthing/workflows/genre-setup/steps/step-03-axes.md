# Step 3: Tone Axes & Presets

<purpose>
Define the 3 tone axes that control narrative mood, plus named presets that let players quickly set a table vibe. Axes are sliders from 0.0 to 1.0 between two poles.
</purpose>

<instructions>
1. Review the genre vision from step 1
2. Present existing axes.yaml files as reference
3. Elicit 3 tone axes with two named poles each
4. For each axis: write the modifier text for each pole (narrator instructions)
5. Define default values that match the genre's core vibe
6. Create 3-4 named presets inspired by specific authors/works
7. Write axes.yaml to `genre_packs/{slug}/axes.yaml`
</instructions>

<output>
- 3 tone axes defined with poles and defaults
- Modifier text written for each pole (narrator instructions)
- 3-4 named presets with values and descriptions
- `genre_packs/{slug}/axes.yaml` written
</output>

## How Axes Work

Axes are runtime sliders that modify the narrator's behavior. Each axis has:
- **Two poles** (e.g., "serious" vs "comedic") mapped to 0.0 and 1.0
- **A default value** that defines the genre's baseline
- **Modifier text** for each pole — actual prompt instructions injected into the narrator

Players can adjust axes at session start or use a **preset** to set all axes at once.

## Reference: low_fantasy axes.yaml

```yaml
definitions:
  - id: comedy
    name: Comedy
    description: >-
      How much humor pervades the narrative...
    poles:
      - serious
      - comedic
    default: 0.3

  - id: gravity
    name: Gravity
    description: >-
      The weight of consequences and stakes...
    poles:
      - light
      - heavy
    default: 0.6

  - id: outlook
    name: Outlook
    description: >-
      The prevailing mood of the world...
    poles:
      - bleak
      - hopeful
    default: 0.4

modifiers:
  comedy:
    serious: >-
      Keep the tone grounded and earnest. Avoid jokes...
    comedic: >-
      Lean into dry humor, irony, and the absurd...
  gravity:
    light: >-
      Consequences are mild and recoverable...
    heavy: >-
      Every choice has weight. Wounds take time to heal...
  outlook:
    bleak: >-
      The world is weary and worn. Power corrupts...
    hopeful: >-
      Good faith efforts pay off more often than not...

presets:
  - name: Pratchett
    description: >-
      Sharp wit layered over genuine humanity...
    values:
      comedy: 0.85
      gravity: 0.3
      outlook: 0.7

  - name: Abercrombie
    description: >-
      Dark, gritty, and unsparing...
    values:
      comedy: 0.15
      gravity: 0.9
      outlook: 0.15

  - name: Balanced
    description: >-
      A middle-ground tone suitable for most tables...
    values:
      comedy: 0.4
      gravity: 0.5
      outlook: 0.5
```

## Elicitation Questions

### 1. Choose 3 Axes

> Every genre needs exactly 3 tone axes. The low_fantasy axes (comedy, gravity, outlook) are common defaults, but your genre may need different ones.
>
> Some ideas for genre-specific axes:
> - **Weirdness** (grounded <-> surreal) — for cosmic horror, psychedelia
> - **Technology** (lo-fi <-> hi-tech) — for sci-fi settings
> - **Honor** (pragmatic <-> idealistic) — for samurai, chivalric genres
> - **Isolation** (connected <-> alone) — for survival, horror
> - **Pace** (contemplative <-> frantic) — for action vs. introspective genres
>
> What 3 axes define the tonal range of your genre? For each, name the two poles.

### 2. Default Values

> For each axis, what is the default? This defines the genre's "out of the box" feel.
> - 0.0 = fully first pole
> - 0.5 = balanced
> - 1.0 = fully second pole

### 3. Modifier Text

For each pole, write 2-4 sentences of narrator instructions. These get injected into the system prompt when the axis is near that pole.

> For each axis, describe what the narrator should do at each extreme.

### 4. Presets

> Create 3-4 named presets. Each preset should be inspired by a specific author, work, or playstyle. Include:
> - Name (an author, show, or evocative label)
> - Description (1-2 sentences)
> - Values for all 3 axes
>
> Every genre pack should include a "Balanced" preset as the middle option.

## Output: axes.yaml

```yaml
definitions:
  - id: {axis_id}
    name: {Axis Name}
    description: >-
      {What this axis controls, 2-3 sentences}
    poles:
      - {pole_a}
      - {pole_b}
    default: {0.0-1.0}

modifiers:
  {axis_id}:
    {pole_a}: >-
      {Narrator instructions for this pole, 2-4 sentences}
    {pole_b}: >-
      {Narrator instructions for this pole, 2-4 sentences}

presets:
  - name: {Preset Name}
    description: >-
      {1-2 sentences}
    values:
      {axis1}: {value}
      {axis2}: {value}
      {axis3}: {value}
```

Save to: `genre_packs/{slug}/axes.yaml`

## SUCCESS CRITERIA

- Exactly 3 axes defined
- Each axis has two named poles and a default value
- Modifier text is actionable narrator instruction (not vague vibes)
- At least 3 presets including one named "Balanced"
- Presets feel distinct from each other
- axes.yaml written and valid YAML

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-cultures" next="step-04-cultures">
    Axes locked in — continue to Cultures & Naming
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to adjust an axis or preset
  </case>
  <case value="back-to-rules" next="step-02-rules">
    Back — the tone axes made me rethink the rules
  </case>
</switch>
