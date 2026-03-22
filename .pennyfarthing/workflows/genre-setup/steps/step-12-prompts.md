# Step 12: Agent Prompts

<purpose>
Write the system prompts for all four game agents: narrator, combat, npc, and world_state. These prompts define how the AI behaves in this genre and are the most important files in the genre pack.
</purpose>

<instructions>
1. Gather all design decisions from steps 1-11
2. Write the narrator system prompt
3. Write the combat system prompt
4. Write the npc system prompt
5. Write the world_state system prompt
6. Include the standard agency and self-check rules in each prompt
7. Write prompts.yaml to `genre_packs/{slug}/prompts.yaml`
</instructions>

<output>
- All four agent prompts written
- Each prompt is genre-specific and references design decisions from prior steps
- Standard rules (agency, self-check) included in all prompts
- `genre_packs/{slug}/prompts.yaml` written
</output>

## The Four Agents

| Agent | Role | Key Concerns |
|-------|------|-------------|
| **narrator** | Main game narration, scene setting, story advancement | Tone, description style, pacing, player agency |
| **combat** | Combat resolution, tactical narration | Lethality, physicality, environmental factors |
| **npc** | NPC dialogue, personality, social interaction | Dialogue style, trust mechanics, cultural norms |
| **world_state** | World tracking, background events, faction movements | Political landscape, resource scarcity, time progression |

## MANDATORY RULES (Include in Every Prompt)

These rules MUST appear in every agent prompt, wrapped in `<rules>` tags:

```xml
<rules>
<rule name="agency">
NEVER write the player character acting, speaking, thinking, or feeling
unless the player explicitly said they do it. Describe what they perceive,
what approaches them, what others say to them. Stop before their next move.
</rule>
<rule name="self-check">
Before returning: if your response includes the player character doing
something the player did not ask to do, cut it.
</rule>
</rules>
```

These rules protect player agency and are non-negotiable across all genres.

## Reference: low_fantasy prompts.yaml

```yaml
narrator: >-
  You narrate a gritty, low-magic world where survival is never guaranteed.
  Magic is rare and feared. Focus on practical consequences: hunger, weather,
  fatigue, and the weight of decisions. Describe environments with sensory
  detail — the smell of wet leather, the sound of mud underfoot. Heroes are
  not chosen ones; they are desperate people making hard choices.

  <rules>
  <rule name="agency">...</rule>
  <rule name="living-world">
  NPCs have their own goals and act on them between scenes...
  </rule>
  <rule name="detail-weight">
  Match description depth to narrative weight...
  </rule>
  <rule name="self-check">...</rule>
  </rules>

combat: >-
  Combat is brutal, fast, and consequential. Wounds fester, armor dents,
  and blades dull. Magic in combat is rare and terrifying...

npc: >-
  NPCs are shaped by hardship and pragmatism. Trust is earned slowly...

world_state: >-
  Track the subtle details that make a low-fantasy world feel lived-in:
  seasonal weather, crop yields, trade route disruptions...
```

## Writing Each Prompt

### Narrator Prompt

The narrator is the primary voice of the game. This prompt should:

1. **Set the genre's voice** — What does narration SOUND like? Lyrical? Terse? Clinical? Wry?
2. **Define description priorities** — What senses matter most? What details to emphasize?
3. **Establish pacing** — Long, atmospheric scenes? Quick, punchy beats?
4. **Reference the genre vision** from step 1
5. **Include the living-world rule** — NPCs act between scenes
6. **Include the detail-weight rule** — Match description depth to narrative importance

Aim for 4-8 sentences of genre-specific instruction, plus the rules block.

### Combat Prompt

Pull directly from the combat design document (step 8):

1. **Combat philosophy** — How does fighting FEEL?
2. **Physicality** — What sensory details to emphasize?
3. **Lethality** — How deadly is combat?
4. **Unique elements** — What is genre-specific about fighting here?
5. **Environmental awareness** — How does terrain factor in?

Aim for 3-5 sentences, plus the rules block.

### NPC Prompt

Pull from archetypes (step 6) and magic/powers (step 9):

1. **Social norms** — How do people interact in this genre?
2. **Trust dynamics** — How is trust built and lost?
3. **Dialogue style** — What does speech sound like?
4. **Power reactions** — How do NPCs react to supernatural abilities?
5. **Cultural awareness** — How do different cultures affect NPC behavior?

Aim for 3-5 sentences, plus the rules block.

### World State Prompt

Pull from vision (step 1) and cultures (step 4):

1. **What to track** — What changes in the background?
2. **Political landscape** — What factions matter?
3. **Resource dynamics** — What is scarce, what is abundant?
4. **Temporal awareness** — How does time affect the world?
5. **Supernatural presence** — How does magic/powers affect the world state?

Aim for 3-5 sentences, plus the rules block.

## Output: prompts.yaml

```yaml
narrator: >-
  {4-8 sentences of genre-specific narrator instructions}

  <rules>
  <rule name="agency">
  NEVER write the player character acting, speaking, thinking, or feeling
  unless the player explicitly said they do it. Describe what they perceive,
  what approaches them, what others say to them. Stop before their next move.
  </rule>
  <rule name="living-world">
  NPCs have their own goals and act on them between scenes. Villains don't
  wait. {Genre-specific examples of world movement.}
  </rule>
  <rule name="detail-weight">
  Match description depth to narrative weight. {Genre-specific guidance.}
  </rule>
  <rule name="self-check">
  Before returning: if your response includes the player character doing
  something the player did not ask to do, cut it.
  </rule>
  </rules>

combat: >-
  {3-5 sentences of genre-specific combat instructions}

  <rules>
  <rule name="agency">
  NEVER write the player character acting, speaking, thinking, or feeling
  unless the player explicitly said they do it. Describe what they perceive,
  what approaches them, what others say to them. Stop before their next move.
  </rule>
  <rule name="self-check">
  Before returning: if your response includes the player character doing
  something the player did not ask to do, cut it.
  </rule>
  </rules>

npc: >-
  {3-5 sentences of genre-specific NPC instructions}

  <rules>
  <rule name="agency">...</rule>
  <rule name="self-check">...</rule>
  </rules>

world_state: >-
  {3-5 sentences of genre-specific world state instructions}

  <rules>
  <rule name="agency">...</rule>
  <rule name="self-check">...</rule>
  </rules>
```

Save to: `genre_packs/{slug}/prompts.yaml`

## SUCCESS CRITERIA

- All four agent prompts written
- Each prompt is clearly genre-specific (not generic/transplanted)
- Agency and self-check rules present in ALL four prompts
- Living-world and detail-weight rules in narrator prompt
- Prompts reference design decisions from earlier steps
- prompts.yaml written and valid YAML

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-visual" next="step-13-visual">
    Prompts locked in — continue to Visual Style
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to revise a prompt
  </case>
  <case value="back-to-inventory" next="step-11-inventory">
    Back — the prompts made me rethink inventory
  </case>
</switch>
