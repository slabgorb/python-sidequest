# Step 5: Corpus Generation

<purpose>
Generate or source the Romanized text corpora that power Markov chain name generation for each culture. Each corpus needs 300+ words to produce varied, natural-sounding output.
</purpose>

<instructions>
1. Read cultures.yaml to identify required corpus files
2. For each required corpus, check if it already exists in another genre pack
3. For existing corpora: copy from the source pack
4. For new corpora: generate Romanized word lists using LLM
5. Write each corpus to `genre_packs/{slug}/corpus/{name}.txt`
6. Test Markov chain output for each culture by running the name generator
7. Iterate on corpora that produce poor results
</instructions>

<output>
- All required corpus files written to `genre_packs/{slug}/corpus/`
- Each corpus has 300+ words
- Markov chain output tested and producing genre-appropriate names
- Name samples documented for user review
</output>

## What Is a Corpus?

A corpus file is a plain text file containing Romanized words, one per line, that define the phonemic character of a culture's names. The Markov chain reads these words to learn letter/syllable patterns, then generates new words that "sound like" the source language.

## Existing Corpora (Reusable)

These corpus files already exist and can be copied:

**From low_fantasy:**
- `english.txt`, `french.txt`, `finnish.txt`, `hungarian.txt`, `polish.txt`, `swedish.txt`

**From elemental_harmony:**
- `hindi_sanskrit.txt`, `korean.txt`, `thai_khmer.txt`, `vietnamese.txt`, `punjabi_urdu.txt`
- `fire_nation.txt`, `earth_kingdom.txt`, `water_tribe.txt`, `air_nomad.txt`

**From mutant_wasteland:**
- `english.txt`, `french.txt`, `finnish.txt`, `german.txt`, `hungarian.txt`, `polish.txt`, `swedish.txt`

## Generating New Corpora

For languages not already represented, use LLM generation:

### Prompt Template for Corpus Generation

```
Generate a list of 350 common words in Romanized {language}. Include:
- 100 common given names (mix of male and female)
- 50 family/clan names
- 50 place names or geographic terms
- 50 common nouns
- 50 adjectives
- 50 verbs (infinitive form)

Output one word per line, Romanized (Latin alphabet), no diacritics.
Strip any particles, prefixes, or grammatical markers.
Only include the root word.
```

### Corpus Quality Guidelines

- **Minimum 300 words** per corpus file
- **Romanized only** — no non-Latin characters
- **One word per line** — no phrases or sentences
- **No duplicates** — each word appears once
- **No diacritics** — strip accents (e.g., "cafe" not "cafe")
- **Lowercase** — all words in lowercase

### Language-Specific Tips

| Language Family | Notes |
|----------------|-------|
| East Asian (Japanese, Chinese, Korean) | Use Romanization systems: romaji, pinyin, revised romanization |
| Arabic/Persian | Use simplified transliteration, drop hamza/ain marks |
| Hindi/Sanskrit | Use IAST without diacritics |
| African languages (Swahili, Yoruba, Zulu) | Already Latin-script, just strip tonal marks |
| Constructed | Generate from phonemic rules you define |

## Process

### Step 1: Identify What Is Needed

Read `genre_packs/{slug}/cultures.yaml` and list every unique corpus file referenced.

```bash
# Check what corpora are referenced
grep "corpus:" genre_packs/{slug}/cultures.yaml
```

### Step 2: Copy Existing Corpora

```bash
mkdir -p genre_packs/{slug}/corpus/
# For each reusable corpus:
cp genre_packs/low_fantasy/corpus/{lang}.txt genre_packs/{slug}/corpus/
```

### Step 3: Generate New Corpora

For each new language, generate the word list and write it:

```bash
# Write corpus file
# One word per line, 300+ words, Romanized, lowercase, no duplicates
```

### Step 4: Test Name Generation

Run the name generator to produce sample names:

```bash
python -c "
from sidequest.game.name_generator import NameGenerator
gen = NameGenerator('genre_packs/{slug}')
for culture in gen.cultures:
    print(f'\\n=== {culture} ===')
    for _ in range(10):
        print(gen.generate_person(culture))
    print('Places:')
    for _ in range(5):
        print(gen.generate_place(culture))
"
```

If the name generator is not available, test manually by examining corpus content and predicting Markov output quality.

### Step 5: Iterate

Common problems and fixes:
- **Names too short** — Increase lookback from 2 to 3, or add longer words to corpus
- **Names too long** — Decrease lookback, or add more short words
- **Names sound wrong** — Adjust corpus weights in cultures.yaml, or blend in a different secondary corpus
- **Names all sound the same** — Add more variety to corpus, or lower the lookback
- **Unpronounceable consonant clusters** — Add more vowel-heavy words, or filter source words

## Output

Present 10 sample person names and 5 sample place names per culture for user review:

```
=== {Culture Name} ===
Person names:
  1. {name}
  2. {name}
  ...
Place names:
  1. {name}
  2. {name}
  ...
```

All corpus files written to: `genre_packs/{slug}/corpus/`

## SUCCESS CRITERIA

- Every corpus file referenced in cultures.yaml exists
- Each corpus has 300+ words
- No non-Latin characters in any corpus
- Sample names sound appropriate for each culture
- No two cultures produce indistinguishable names
- User approves sample output

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-archetypes" next="step-06-archetypes">
    Names look good — continue to NPC Archetypes
  </case>
  <case value="regenerate-corpus" next="LOOP">
    Regenerate — some names sound wrong
  </case>
  <case value="back-to-cultures" next="step-04-cultures">
    Back — I want to change a culture's phonemic source
  </case>
</switch>
