# Step 4: Cultures & Naming

<purpose>
Define the cultures that populate the genre's world, including naming conventions, phonemic inspirations, and Markov chain corpus configuration for procedural name generation.
</purpose>

<instructions>
1. Review the genre vision and rules from prior steps
2. Elicit 3-8 cultures with names and descriptions
3. For each culture: identify real-world language phonemics as inspiration
4. Define naming slots (given_name, family_name, clan_name, etc.)
5. Configure corpus weights and lookback for each slot
6. Define person_patterns and place_patterns
7. Write cultures.yaml to `genre_packs/{slug}/cultures.yaml`
</instructions>

<output>
- 3-8 cultures defined with descriptions
- Language phonemic sources identified per culture
- Naming slots and patterns configured
- Corpus file requirements identified (for step 5)
- `genre_packs/{slug}/cultures.yaml` written
</output>

## How Naming Works

Sidequest uses **Markov chain text generation** for procedural names. Each culture defines:

- **Slots** — named components (given_name, family_name, clan_name, etc.)
- **Corpora** — source text files that define the phonemic flavor, with weights
- **Lookback** — Markov chain order (2 = bigram, 3 = trigram; higher = more realistic, less novel)
- **Word lists** — static lists for non-generated components (place nouns, adjectives)
- **Patterns** — templates that combine slots into full names

## Reference: low_fantasy cultures.yaml

```yaml
- name: Brevonne
  description: "Franco-Celtic river kingdom culture — smooth, elegant names"
  slots:
    given_name:
      corpora:
        - corpus: french.txt
          weight: 0.7
        - corpus: english.txt
          weight: 0.3
      lookback: 3
    family_name:
      corpora:
        - corpus: french.txt
          weight: 1.0
      lookback: 2
    place_noun:
      word_list: [hollow, ford, crossing, vale, ridge, keep, bridge, mire]
    adjective:
      word_list: [grey, silver, dark, old, high, fallen, quiet, lost]
  person_patterns:
    - "{given_name} {family_name}"
    - "{given_name} de {family_name}"
    - "{given_name} le {family_name}"
  place_patterns:
    - "{adjective} {place_noun}"
    - "{given_name}'s {place_noun}"

- name: Nordmark
  description: "Nordic-influenced highland clan culture — harder consonants, patronymics"
  slots:
    given_name:
      corpora:
        - corpus: swedish.txt
          weight: 0.6
        - corpus: finnish.txt
          weight: 0.4
      lookback: 2
    patronymic:
      corpora:
        - corpus: swedish.txt
          weight: 1.0
      lookback: 2
    place_noun:
      word_list: [heim, stead, fell, mark, hold, garth, thorpe, vik]
    adjective:
      word_list: [iron, frost, stone, black, winter, storm, grey, old]
  person_patterns:
    - "{given_name} {patronymic}son"
    - "{given_name} {patronymic}dottir"
    - "{given_name} the {adjective}"
  place_patterns:
    - "{adjective}{place_noun}"
    - "{patronymic}{place_noun}"
```

## Elicitation Questions

### 1. How Many Cultures?

> How many distinct cultures exist in this genre's world? (3-8 is the sweet spot.) Each culture gets its own naming conventions and phonemic identity.
>
> Remember: cultures map to races/origins from rules.yaml, but the relationship does not have to be 1:1. Multiple races can share a culture, or one race can span multiple cultures.

### 2. For Each Culture

For each culture, ask:

> **{Culture Name}:**
> - What is this culture's identity in 1-2 sentences?
> - What real-world language(s) should inspire the names? (e.g., Japanese, Swahili, Welsh, Arabic, Hindi)
> - What naming patterns do they use? (patronymics? clan prefixes? honorific suffixes? single names?)
> - What kinds of place names fit this culture? (list 6-8 nouns and 6-8 adjectives)

### 3. Corpus Mapping

After cultures are defined, map each to corpus files:

> For each culture, I will create corpus files from the languages you specified. Confirm the mapping:
>
> | Culture | Primary Corpus | Secondary Corpus | Lookback |
> |---------|---------------|-----------------|----------|
> | {name}  | {lang}.txt    | {lang}.txt      | {2-3}    |

**Lookback guidance:**
- **2** — More novel/alien names, higher variety, less recognizable
- **3** — More natural-sounding, closer to source language
- Use 2 for alien/invented cultures, 3 for cultures based on recognizable languages

### 4. Naming Slots

Common slot types:
- `given_name` — personal name (Markov-generated)
- `family_name` — surname (Markov-generated)
- `clan_name` — clan/tribe name (Markov-generated)
- `patronymic` — father's name for patronymic systems
- `title` — word_list of honorifics or titles
- `place_noun` — word_list of geographic features
- `adjective` — word_list of descriptors

### 5. Patterns

Person patterns combine slots:
- `"{given_name} {family_name}"` — Western standard
- `"{family_name} {given_name}"` — East Asian order
- `"{given_name} {patronymic}son"` — Patronymic
- `"{clan_name} {given_name}"` — Clan-first
- `"{title} {given_name}"` — Title system

Place patterns:
- `"{adjective} {place_noun}"` — "Grey Hollow"
- `"{given_name}'s {place_noun}"` — "Aldric's Ford"
- `"{adjective}{place_noun}"` — "Ironheim" (compound)

## Output: cultures.yaml

Write one entry per culture:

```yaml
- name: {Culture Name}
  description: "{1-2 sentence description}"
  slots:
    given_name:
      corpora:
        - corpus: {lang}.txt
          weight: {0.0-1.0}
      lookback: {2-3}
    {other_slots}:
      ...
    place_noun:
      word_list: [{nouns}]
    adjective:
      word_list: [{adjectives}]
  person_patterns:
    - "{pattern}"
  place_patterns:
    - "{pattern}"
```

Save to: `genre_packs/{slug}/cultures.yaml`

**Also note which corpus files need to be created in step 5.** List them:
```
Corpus files needed:
- corpus/{lang1}.txt
- corpus/{lang2}.txt
- ...
```

## SUCCESS CRITERIA

- 3-8 cultures defined, each with distinct phonemic identity
- No two cultures share the exact same corpus blend
- Naming patterns feel genre-native
- Place names produce evocative results
- All required corpus files identified
- cultures.yaml written and valid YAML

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-corpora" next="step-05-corpora">
    Cultures locked in — continue to Corpus Generation
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to adjust a culture
  </case>
  <case value="back-to-axes" next="step-03-axes">
    Back — the cultures made me rethink the tone
  </case>
</switch>
