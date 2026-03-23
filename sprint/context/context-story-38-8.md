---
parent: context-epic-38.md
workflow: tdd
---
# Story 38-8: Scene interpreter must distill visual descriptions, not pass narrative text as render prompts

## Business Context

The narrator writes prose: *"The ancient door groaned open, revealing a vast cavern where stalactites dripped amber light onto the stone floor. 'We shouldn't be here,' whispered Kael."* The SceneInterpreter extracts a subject from this, but the extraction is still too literary — dialogue fragments, emotional language, and abstract concepts leak into the Flux prompt. Flux renders what it reads literally: it tries to paint "shouldn't be here" as visual content, producing confused images.

The fix: distill narrative prose into purely visual descriptions before they reach PromptComposer. The subject should be "vast cavern, stalactites, amber light, stone floor" — what a painter would see, stripped of everything a painter wouldn't.

This is the highest-priority remaining render pipeline fix (P1). It addresses the root cause that made renders feel "off" during the 2026-03-22 playtest.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/scene_interpreter.py` | Strengthen regex subject extraction to strip dialogue, emotions, abstractions |
| `sidequest/media/subject_extractor.py` | Make LLM distillation the primary path, not optional; tighten prompt for visual-only output |
| `sidequest/media/prompt_composer.py` | Validate that composed prompts contain no dialogue or emotional language |

### Current Pipeline

```
Narrator prose (3-8 sentences, literary, includes dialogue)
    │
    ▼
SceneInterpreter._extract_*_subject() — regex cleanup
    │ ├── _strip_mechanics() — removes [HP], dice, turn markers
    │ ├── _extract_location_subject() — pulls location noun phrases
    │ └── truncate to 350 chars
    │
    ▼
(Optional) SubjectExtractor — LLM via claude -p (Sonnet)
    │ └── Prompt: "Extract ONLY what a painter would see"
    │
    ▼
StageCue.subject — still contains prose fragments
```

### Target Pipeline

```
Narrator prose
    │
    ▼
SceneInterpreter._extract_*_subject() — regex cleanup (improved)
    │ ├── _strip_mechanics() — existing
    │ ├── _strip_dialogue() — NEW: remove all quoted speech
    │ ├── _strip_abstractions() — NEW: remove emotional/abstract language
    │ └── _extract_visual_nouns() — NEW: keep only concrete visual nouns + adjectives
    │
    ▼
SubjectExtractor — LLM distillation (promoted to default when available)
    │ └── Enhanced prompt: visual nouns only, max 100 chars, no verbs/emotions
    │
    ▼
StageCue.subject — clean visual description
```

### Patterns to Follow

- **Regex pattern libraries:** Follow existing `_LOCATION_PATTERNS`, `_COMBAT_PATTERNS` style — compiled regex at module level
- **SubjectExtractor prompt pattern:** Already uses Claude subprocess (`claude -p`). Tighten the extraction prompt to enforce visual-only output
- **Truncation:** Subject must stay under 350 chars for T5-XXL token budget (100 chars is ideal for distilled output)
- **Graceful fallback:** If SubjectExtractor fails (timeout, parse error), regex-cleaned subject is used — never raw prose

### What NOT to Touch

- `PromptComposer` token budget logic — it already handles truncation correctly
- `RenderQueue` or `BeatFilter` — this story is about WHAT gets rendered, not WHEN
- `FluxWorker` — the worker renders whatever prompt it receives; the fix is upstream
- `StageCue` model — no field additions needed

## Scope Boundaries

**In scope:**
- Dialogue stripping in regex extraction (remove all `"..."` and `'...'` quoted speech)
- Abstract/emotional language filtering (remove words like "whispered," "felt," "seemed," "darkness of the soul")
- Visual noun/adjective extraction (keep concrete, paintable terms)
- SubjectExtractor promotion to default path (when LLM is available)
- SubjectExtractor prompt tightening (100 char max, visual nouns only)
- Test suite with diverse narrator outputs verifying clean distillation

**Out of scope:**
- New render tiers or tier routing changes
- Beat filter adjustments (done in 38-2)
- Genre art style changes (done in 38-1, 38-5)
- Image timing changes (done in 38-4)

## AC Context

1. **Dialogue stripped from subjects:** Given narrator text containing `"We shouldn't be here," whispered Kael`, the extracted subject contains no quoted speech and no dialogue attribution verbs (whispered, said, muttered).

2. **Emotional/abstract language filtered:** Given narrator text containing "a sense of dread filled the cavern" or "the darkness seemed alive," the extracted subject contains only concrete visual elements — "cavern" yes, "sense of dread" no, "darkness seemed alive" no.

3. **Visual nouns preserved:** Given narrator text "A vast cavern where stalactites dripped amber light onto the stone floor," the extracted subject retains "vast cavern, stalactites, amber light, stone floor."

4. **SubjectExtractor is default when available:** When `SubjectExtractor` is initialized (LLM available), `SceneInterpreter.interpret()` always attempts LLM distillation before falling back to regex.

5. **Regex fallback produces clean output:** When SubjectExtractor is unavailable or times out, the regex-only path still strips dialogue and emotional language. The result is less refined but never contains raw prose.

6. **100-char target for distilled subjects:** SubjectExtractor's prompt enforces a maximum of 100 characters for the distilled visual description. Regex fallback truncates to 350 chars (existing behavior, acceptable as fallback).

7. **Diverse narrator styles handled:** Test suite includes at least 5 narrator output samples covering: pure action, dialogue-heavy, atmospheric/mood, combat description, and mixed narration. All produce clean visual subjects.

## Assumptions

- `SubjectExtractor` already works correctly when invoked — this story promotes it to default, not rewrites it
- The Claude subprocess pattern (`claude -p`) is available at game runtime (Claude Max subscription)
- Regex-based filtering is a defense-in-depth layer, not the primary distillation — LLM extraction produces better results but regex ensures a minimum quality floor
- The 30-second timeout on SubjectExtractor is acceptable; if it fails, regex fallback is instant
