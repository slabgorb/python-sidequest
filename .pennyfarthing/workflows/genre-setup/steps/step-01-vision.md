# Step 1: Genre Vision & Inspirations

<purpose>
Establish the creative foundation for the genre pack: name, identity, source inspirations, and the core emotional tone that distinguishes it from everything else.
</purpose>

<instructions>
1. Ask the user for the genre name and a URL-safe slug (e.g., "Low Fantasy" -> "low_fantasy")
2. Ask for a 1-2 sentence description that captures the genre's essence
3. Elicit 3-5 source inspirations (games, books, films, TV, manga, etc.)
4. Ask: "What makes this genre DIFFERENT from standard fantasy?"
5. Ask: "What is the core emotional tone in one sentence?"
6. Ask: "What is the core vibe — the feeling a player should have in the first 10 minutes?"
7. Compile answers into the pack.yaml format
8. Write pack.yaml to `genre_packs/{slug}/pack.yaml`
</instructions>

<output>
- Genre name, slug, and description confirmed
- Source inspirations documented
- Core vibe and emotional tone captured
- `genre_packs/{slug}/pack.yaml` written
- Creative direction established for all subsequent steps
</output>

## Context

Every genre pack starts with vision. This step captures the creative DNA that every subsequent step will reference. The vision answers: "Why would someone choose THIS genre over the others?"

## Existing Packs for Reference

Show the user what already exists so they can differentiate:

- **low_fantasy** — "A gritty, low-magic world where steel matters more than spells. Inspired by the mud-and-blood realism of sword-and-sorcery fiction."
- **mutant_wasteland** — Post-apocalyptic survival in a radiation-scarred world. Mutations, scavenging, and tribal politics.
- **elemental_harmony** — Avatar-inspired elemental channeling. Balance, martial arts, and spiritual growth.

## Elicitation Questions

Ask these in order. Let the user respond before moving on.

### 1. Name & Slug

> What is the genre called? Give me a name (e.g., "Cosmic Horror", "Samurai Drama", "Solarpunk") and a slug (lowercase, underscored, e.g., "cosmic_horror").

### 2. Description

> In 1-3 sentences, describe this genre's world. What does a player need to know before character creation?

### 3. Inspirations

> Name 3-5 specific works (books, films, games, shows) that define this genre's tone and feel. For each, say what element you want to borrow.
>
> Example from low_fantasy:
> - Joe Abercrombie's First Law — gritty consequences, morally grey characters
> - The Witcher (games) — monster hunting in a politically complex world
> - Game of Thrones (S1-4) — political intrigue, sudden death, no safety net

### 4. Differentiation

> What makes this genre DIFFERENT from standard fantasy/sci-fi? What tropes does it reject? What does it embrace that others don't?

### 5. Core Vibe

> Describe the feeling a player should have in the first 10 minutes of play, in one sentence.

### 6. Emotional Tone

> What is the prevailing emotional register? (Examples: dread, wonder, melancholy, defiance, absurdist humor, quiet determination)

## Output: pack.yaml

Write the file using this structure:

```yaml
name: {Genre Name}
version: "1.0.0"
description: >-
  {2-3 sentence description}
min_sidequest_version: "0.1.0"
refine_hooks: false
```

Save to: `genre_packs/{slug}/pack.yaml`

## SUCCESS CRITERIA

- Genre has a clear identity distinct from existing packs
- Name and slug are confirmed
- At least 3 inspirations documented
- Core vibe can be stated in one sentence
- pack.yaml written and valid

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-rules" next="step-02-rules">
    Vision locked in — continue to Rules & Mechanics
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to revise something
  </case>
  <case value="start-over" next="LOOP">
    Start over — this is not the genre I want
  </case>
</switch>
