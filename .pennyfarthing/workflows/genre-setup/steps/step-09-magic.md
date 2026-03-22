# Step 9: Magic/Powers System

<purpose>
Define this genre's equivalent of magic: what it is, how it works narratively, what the limits are, and what is forbidden. This shapes how the narrator and NPC agents handle supernatural elements.
</purpose>

<instructions>
1. Review genre vision, rules (magic_level), and combat design from prior steps
2. Determine what the genre's supernatural system IS (or if there is none)
3. Define how it works narratively (not mechanically — that is progression.yaml)
4. Establish limits, costs, and taboos
5. Draft the magic-related prompt sections for use in step 12
</instructions>

<output>
- Supernatural system defined or confirmed absent
- Narrative rules for magic/powers established
- Limits, costs, and forbidden practices documented
- Draft prompt sections for narrator and NPC agents
- Design notes recorded for steps 10 (progression) and 12 (prompts)
</output>

## Why This Step Exists

Even if `magic_level: none`, this step matters. A "no magic" genre still needs to define:
- What happens if a player tries to use magic?
- Does the supernatural exist at all, even if not usable?
- Are there things that SEEM magical but have mundane explanations?

For genres WITH magic, this step defines the narrative rules that make the system feel genre-specific rather than generic spellcasting.

## The Spectrum of Supernatural Systems

| magic_level | Examples | What This Means |
|-------------|----------|-----------------|
| none | Mutant Wasteland | No magic. Period. Mutations are biological, not mystical. |
| low | Low Fantasy | Magic exists but is rare, feared, and costs something |
| medium | Standard D&D | Known specialists use it; common people are aware of it |
| high | Elemental Harmony | Central to the setting; most people interact with it |
| extreme | High Fantasy | Everything is magical; the world runs on it |

## Elicitation Questions

### 1. What Is It Called?

> What is this genre's term for supernatural power? Every genre rebrands magic:
> - **Channeling** (elemental_harmony) — controlling natural elements
> - **Sorcery** (low_fantasy) — feared and forbidden arcane arts
> - **Mutations** (mutant_wasteland) — biological changes, not magic
> - **Psionics** — mental powers
> - **Technology** — sufficiently advanced tech as "magic"
> - **Faith/Prayer** — divine intervention
> - **None** — no supernatural at all
>
> What is it called in your genre?

### 2. How Does It Work (Narratively)?

> Describe how this power works from the perspective of someone IN the world. Not game mechanics — narrative description.
>
> - Where does the power come from? (Inside the person? The world? Gods? Technology?)
> - What does it look like when someone uses it?
> - What does it feel like to the user?
> - Can anyone learn it, or only some people?

### 3. What Are the Limits?

> Every power system needs limits. What constrains it?
>
> - **Physical cost** — exhaustion, pain, injury
> - **Resource cost** — consumes materials, fuel, life force
> - **Knowledge gate** — must be taught, studied, practiced
> - **Social cost** — stigma, fear, persecution
> - **Moral cost** — using it changes you, corrupts you
> - **Environmental constraint** — only works in certain places/conditions
>
> What are the limits in your genre?

### 4. What Is Forbidden?

> Most power systems have a dark side. What is explicitly forbidden or taboo?
>
> - Is there a practice everyone fears?
> - What happens if someone goes too far?
> - Is there a point of no return?
>
> Examples:
> - Blood channeling in elemental_harmony — control another's body
> - Necromancy in low_fantasy — brings Inquisition attention
> - Overchanneling — risk of burning out permanently

### 5. How Do NPCs React?

> How do ordinary people react when they see supernatural power used?
>
> - Fear? Awe? Indifference? Religious reverence?
> - Does the reaction differ by culture?
> - Are there organizations that regulate, hunt, or worship practitioners?

### 6. If magic_level Is "none"

> Even without magic:
> - Are there superstitions? (Things people BELIEVE are magical?)
> - Are there phenomena that seem supernatural?
> - What happens when a player says "I cast a spell"?
> - Is the supernatural explicitly impossible, or just absent so far?

## Output

### Magic/Powers Design Document

```markdown
## System Name
{What is it called?}

## Source
{Where does the power come from?}

## Appearance
{What does it look like when used?}

## Access
{Who can use it? How do they learn?}

## Limits
- {limit 1}
- {limit 2}
- ...

## Forbidden Practices
- {taboo 1}: {why it is forbidden, what happens}
- ...

## NPC Reactions
{How ordinary people respond}

## Draft Narrator Instructions
{3-5 sentences that will feed into the narrator prompt in step 12}

## Draft NPC Instructions
{2-3 sentences about how NPCs should discuss/react to powers}
```

Save these notes — they feed into step 10 (progression) and step 12 (prompts).

## SUCCESS CRITERIA

- Supernatural system is clearly defined OR explicitly absent
- Narrative rules are consistent with magic_level from rules.yaml
- Limits and costs make the system interesting (no unlimited power)
- Forbidden practices create narrative tension
- NPC reactions are genre-appropriate
- Draft prompt sections written

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-progression" next="step-10-progression">
    Magic/powers design locked in — continue to Progression
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to revise the magic system
  </case>
  <case value="back-to-combat" next="step-08-combat">
    Back — the magic system changes how I think about combat
  </case>
</switch>
