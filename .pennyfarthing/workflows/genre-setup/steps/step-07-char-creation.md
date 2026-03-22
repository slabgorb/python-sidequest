# Step 7: Character Creation Scenes

<purpose>
Design 4-5 interactive narrative scenes that guide players through character creation. Each scene presents choices with mechanical effects, building the character through storytelling rather than spreadsheets.
</purpose>

<instructions>
1. Review genre vision, rules, cultures, and archetypes from prior steps
2. Design 4-5 scenes that flow as a narrative conversation
3. For each scene: write narration text, choices with descriptions, and mechanical effects
4. Ensure choices map to races/origins, classes, personality traits, and goals
5. The final scene should be a confirmation/summary with no choices
6. Write char_creation.yaml to `genre_packs/{slug}/char_creation.yaml`
</instructions>

<output>
- 4-5 character creation scenes with narration and choices
- Each choice has mechanical_effects that map to rules.yaml values
- Scenes flow as a coherent narrative
- Final scene is a confirmation/summary
- `genre_packs/{slug}/char_creation.yaml` written
</output>

## How Character Creation Works

Character creation is a **state machine** driven by the CharacterBuilder. Each scene:
1. Displays narration text (immersive, genre-flavored prose)
2. Presents 3-4 choices (each with a label, description, and mechanical_effects)
3. Optionally allows freeform input (`allows_freeform: true`)
4. Records the player's choice and applies mechanical effects
5. Advances to the next scene

The narration should feel like a conversation or experience, NOT a character sheet form.

## Reference: low_fantasy char_creation.yaml

```yaml
- id: origins
  title: Where Do You Come From?
  narration: |
    The fire has burned low in the hearth of the waystation. Rain drums
    against the shuttered windows...
    "Tell me, where did you come from before the road found you?"
  choices:
    - label: The Hearthlands
      description: >-
        You grew up among the rolling farmsteads and market towns...
      mechanical_effects:
        race_hint: Human
        background: Farmer
    - label: The Stone Halls
      description: >-
        You were raised beneath the mountain...
      mechanical_effects:
        race_hint: Dwarf
        background: Smith
  allows_freeform: true

- id: confirmation
  title: The Story So Far
  narration: |
    And so it is that {name}, a {race} {class}, steps out into the night...
  choices: []
  allows_freeform: false
```

## Scene Structure

The standard 5-scene structure:

### Scene 1: Origins (race/origin selection)
- **Purpose:** Establish where the character comes from
- **Mechanical effect:** `race_hint` and `background`
- **Narration:** Set the scene for the genre. This is the player's first impression.

### Scene 2: Crucible (class/specialization selection)
- **Purpose:** Define what shaped the character
- **Mechanical effect:** `class_hint` and `personality_trait`
- **Narration:** What event or training defined who they became?

### Scene 3: Connection (relationship/companion)
- **Purpose:** Establish a key relationship
- **Mechanical effect:** `relationship` and `personality_trait`
- **Narration:** Who matters to this character? Mentor, rival, companion, ghost?

### Scene 4: Drive (motivation/goal)
- **Purpose:** Define what the character wants
- **Mechanical effect:** `goals` and `emotional_state`
- **Narration:** What drives them forward? What are they seeking or fleeing?

### Scene 5: Confirmation (summary, no choices)
- **Purpose:** Recap the character and launch into the game
- **Mechanical effect:** None
- **Narration:** Use `{name}`, `{race}`, `{class}` template variables

## Elicitation Questions

### 1. Setting the Scene

> Where does character creation take place in this genre? The low_fantasy pack uses a waystation with an old woman asking questions by firelight. What is the equivalent for your genre?
>
> Examples:
> - A meditation chamber where a spirit guide speaks to you
> - A wrecked shuttle pod where your cryo-sleep memories surface
> - A campfire in the wasteland where a tribal elder reads your scars
> - A dojo where your sensei tests you one final time

### 2. Scene-by-Scene Design

For each of the 5 scenes, ask:

> **Scene {N}: {Title}**
> - What question is being asked? (in character)
> - What are the 3-4 choices? For each:
>   - Label (short, evocative)
>   - Description (1-2 sentences, in second person)
>   - What mechanical effect does this choice have?
> - Should freeform input be allowed? (usually yes for scenes 1-4, no for scene 5)

### 3. Narration Voice

> Who is the narrator of character creation? An old woman? A spirit? A computer terminal? The character's own memory?
>
> Write the narration in that voice. 2-3 paragraphs per scene. Use sensory detail. End with a question.

### 4. Mechanical Effects

Valid mechanical_effects keys:
- `race_hint` — suggests a race from allowed_races
- `class_hint` — suggests a class from allowed_classes
- `background` — freeform background label
- `personality_trait` — a single trait word
- `relationship` — relationship type (sworn_companion, lost_mentor, rival, etc.)
- `goals` — motivation key (settle_a_debt, find_belonging, etc.)
- `emotional_state` — current emotional register

## Output: char_creation.yaml

```yaml
- id: {scene_id}
  title: {Scene Title}
  narration: |
    {2-3 paragraphs of immersive narration ending with a question}
  choices:
    - label: {Choice Label}
      description: >-
        {1-2 sentences in second person}
      mechanical_effects:
        {key}: {value}
    - label: {Choice Label}
      description: >-
        {1-2 sentences}
      mechanical_effects:
        {key}: {value}
  allows_freeform: true
```

Save to: `genre_packs/{slug}/char_creation.yaml`

## Writing Tips

- **Narration should be atmospheric**, not instructional. "Pick your race" is bad. "Where did you come from?" is good.
- **Choices should be evocative**, not mechanical. "The Stone Halls" is better than "Dwarf origin."
- **Each scene should advance the narrative**, not just collect data.
- **The confirmation scene should feel like a launch**, not a summary screen.
- **Use `{name}`, `{race}`, `{class}` template variables** in the confirmation scene.

## SUCCESS CRITERIA

- 4-5 scenes with a coherent narrative flow
- Each scene (except confirmation) has 3-4 choices
- Every choice has mechanical_effects that map to rules.yaml
- Narration is genre-flavored and immersive
- Confirmation scene uses template variables
- char_creation.yaml written and valid YAML

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-combat" next="step-08-combat">
    Character creation locked in — continue to Combat System
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to revise a scene
  </case>
  <case value="back-to-archetypes" next="step-06-archetypes">
    Back — I want to adjust archetypes first
  </case>
</switch>
