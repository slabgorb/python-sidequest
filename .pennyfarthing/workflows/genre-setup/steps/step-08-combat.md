# Step 8: Combat System

<purpose>
Define how combat feels and works in this genre. What makes fighting in this world different from generic D&D combat? This shapes the combat agent's system prompt and the narrator's combat descriptions.
</purpose>

<instructions>
1. Review genre vision, rules, and archetypes from prior steps
2. Elicit the combat philosophy: how does violence work in this genre?
3. Identify unique combat elements: weapons, fighting styles, environmental factors
4. Define what makes combat DIFFERENT from standard fantasy combat
5. Draft the combat section of prompts.yaml
6. Document combat-specific rules or mechanics
</instructions>

<output>
- Combat philosophy articulated
- Unique combat elements identified
- Combat prompt section drafted (for prompts.yaml in step 12)
- Combat-specific mechanics documented
- Design decisions recorded for step 12 (prompts.yaml)
</output>

## Why This Step Matters

The combat prompt tells the AI how to narrate and resolve fights. A generic "roll to hit, deal damage" prompt produces generic combat. A genre-specific prompt produces combat that FEELS like this genre.

Compare:
- **low_fantasy:** "Combat is brutal, fast, and consequential. Wounds fester, armor dents, and blades dull."
- **elemental_harmony:** "Combat is a dance of elements. Each technique flows into the next. The environment is your weapon."
- **mutant_wasteland:** "Combat is desperate and dirty. Use the terrain. Conserve ammo. Run when you can."

## Reference: Existing Combat Prompts

### low_fantasy
```
Combat is brutal, fast, and consequential. Wounds fester, armor dents,
and blades dull. Magic in combat is rare and terrifying — when it appears,
it should feel wrong, like a violation of natural law. Describe the
physicality of violence: the shock of impact, the stumble on uneven ground,
the panic of being outnumbered. Retreat is always a valid tactic. Death is
always a possibility.
```

## Elicitation Questions

### 1. Combat Philosophy

> In one sentence, what is combat in this genre? Not the mechanics — the FEEL.
>
> Examples:
> - "A deadly chess match where every move costs something"
> - "An elemental dance where the environment fights with you"
> - "Desperate survival where running is usually the smart play"
> - "Ritual dueling governed by strict codes of honor"

### 2. Weapons & Fighting Styles

> What weapons and fighting styles exist in this genre? List the distinctive ones — not every weapon, but the ones that DEFINE how combat looks and feels.
>
> For each, note what makes it genre-specific:
> - What weapons are iconic?
> - What fighting styles exist?
> - Are there ranged options? How common?
> - Is there unarmed combat? How does it work?

### 3. Environmental Combat

> How does the environment factor into combat?
> - Can terrain be used as a weapon?
> - Do weather conditions matter?
> - Are there genre-specific environmental hazards?
> - Can the environment be reshaped during combat?

### 4. Magic/Powers in Combat

> If magic or special powers exist (from rules.yaml magic_level), how do they interact with combat?
> - How common is it?
> - How is it perceived? (Normal? Feared? Sacred?)
> - What does it look like when used in a fight?
> - What are the costs/risks?

### 5. Lethality & Consequences

> What happens when you get hit?
> - How quickly can someone die?
> - Do wounds have lasting effects?
> - Can armor be damaged?
> - Is retreat socially acceptable?
> - What happens to the loser of a fight? (Death? Capture? Dishonor?)

### 6. What Makes This Combat DIFFERENT?

> If a player has fought in D&D, what will feel different about combat in your genre?
> - What tropes do you REJECT? (e.g., no hit point sponges, no healing surges)
> - What tropes do you EMBRACE? (e.g., one-hit kills, environmental destruction)

## Output

This step produces NOTES for the combat section of prompts.yaml (written in step 12). Document the following:

### Combat Design Document

```markdown
## Combat Philosophy
{1-2 sentences}

## Distinctive Elements
- {weapon/style}: {what makes it genre-specific}
- ...

## Environmental Factors
- {factor}: {how it affects combat}
- ...

## Magic/Powers in Combat
{how supernatural abilities interact with fighting}

## Lethality
- Death risk: {low/medium/high/extreme}
- Wound persistence: {heal quickly / linger / permanent}
- Retreat: {always valid / situational / dishonorable}

## Anti-Patterns (what to AVOID)
- {trope to reject}
- ...

## Draft Combat Prompt
{3-5 sentences that will become the combat section of prompts.yaml}
```

Save these notes — they will be used in step 12 when writing prompts.yaml.

## SUCCESS CRITERIA

- Combat philosophy is distinct from generic D&D
- Unique weapons/styles identified
- Environmental combat addressed
- Lethality level matches rules.yaml and genre vision
- Draft combat prompt written (genre-flavored, not generic)
- Anti-patterns clearly stated

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-magic" next="step-09-magic">
    Combat design locked in — continue to Magic/Powers
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to revise the combat feel
  </case>
  <case value="back-to-char-creation" next="step-07-char-creation">
    Back — combat design changes my view of character creation
  </case>
</switch>
