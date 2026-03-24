# 57-34: Action Preprocessor — Haiku Cleans Speech Input, Reframes Perspective Per Viewer

## Summary

Players speak casually into a microphone. STT produces raw transcripts full of disfluencies, false starts, and first-person framing. A haiku-class LLM preprocessor cleans the transcript and produces perspective-appropriate versions for display and narrator consumption.

This is a **preprocessor**, not just a display layer. The narrator receives the cleaned output, saving it from parsing speech artifacts.

## Architecture

```
Player speaks → STT → raw transcript
                         |
                   [haiku preprocessor]
                         |
                   clean action text
                  /      |       \
              2nd-p    3rd-p    neutral
              "You"   "{Name}"  (clean intent)
                |        |         |
             → actor  → others  → narrator
```

Three outputs from one call:
- **you**: Second-person version displayed to the acting player ("You approach the rocks")
- **named**: Third-person version displayed to other players ("Aberu Kisu approaches the rocks")
- **intent**: Neutral cleaned version fed to the narrator as input

## Design Decisions

### Mixed mode input (action + dialogue)
Players will freely mix actions and dialogue in a single utterance: "I walk over to the bartender and I'm like dude where's the sword and then I look around." The preprocessor must handle both in sequence.

**Rule for dialogue:** Clean the framing ("I'm like" → says), but **preserve the character's actual words exactly**. "Dude, where's the sword" stays as-is. That's the character's voice.

### No embellishment (SOUL agency compliance)
The preprocessor must NEVER add details not present in the input. No adjectives, adverbs, emotions, or tactical details. If the player said it plainly, it stays plain. "I go to the door" → "You approach the door" (OK). "You approach the door cautiously" (VIOLATION).

The rewrite should be boring. If it reads like a novelist wrote it, haiku tried too hard.

### Synonym parity
Word substitutions must match the energy and specificity of the original. "I hit him" → "You strike him" (OK, same energy). "You unleash a devastating blow" (VIOLATION, escalation).

### No genre tone
Do NOT instruct haiku to match genre tone. That invites creativity. Plain and simple. The narrator adds flavor.

### Latency tolerance
This is a tabletop RPG, not a twitch game. A DM doesn't fire off instant responses. 2-5 seconds for preprocessing is perfectly acceptable. Images, audio, and spinners keep attention during processing. No timeout fallback needed.

### Haiku or nothing
If the prompt can't work reliably on haiku, kill the feature. The value proposition is cheap and fast. If tuning proves haiku insufficient, Sonnet is acceptable since this replaces work the narrator would do anyway — the cost just moves earlier in the pipeline.

## Prompt Design (starting point)

```
You are a transcript cleaner for a tabletop RPG. You receive raw speech-to-text of a player action and their character name.

Rules:
- Remove filler words (uh, um, like, you know, I guess)
- Remove false starts and repetitions
- Convert to complete sentences
- Handle mixed action and dialogue: wrap spoken words in quotes, clean framing verbs ("I'm like" → says)
- Preserve dialogue words EXACTLY — do not clean up what the character says in-character
- Do NOT add any detail not in the original
- Do NOT add adjectives, adverbs, or emotions
- Do NOT interpret or elaborate
- Keep it plain and short

Output JSON:
{"you": "You ...", "named": "{name} ...", "intent": "..."}
```

## Acceptance Criteria

- [ ] Single haiku call produces three versions (you, named, intent) as JSON
- [ ] Disfluencies removed (uh, um, like, false starts, repetitions)
- [ ] Actions reframed to 2nd and 3rd person correctly
- [ ] Mixed action/dialogue handled — dialogue preserved verbatim in quotes
- [ ] No embellishment — output contains no adjectives/adverbs/details absent from input
- [ ] Synonym parity — substitutions match original energy level
- [ ] SOUL agency compliance — no attributed emotions, intentions, or manner
- [ ] Narrator receives cleaned intent version, not raw transcript
- [ ] Graceful handling of ambiguous dialogue boundaries ("I walk up and hey man")
- [ ] Fire-and-forget — no player confirmation step required (see stretch goal)

## Stretch Goal (DO NOT IMPLEMENT until proven necessary)

**Approval flow:** Send the cleaned version back to the player for review before submission. Player sees "Here's what I think you said:" with an edit box, confirms or modifies, then that becomes the canonical submission. Only pursue this if playtesting reveals frequent misinterpretation by the preprocessor.

## Testing Strategy

- Output contract: valid JSON, correct keys, `named` starts with character name
- Length check: output not longer than 2x input (prevents hallucinated additions)
- Embellishment detection: regex check that output contains no adverbs/adjectives absent from input
- Dialogue preservation: verify quoted text matches input dialogue verbatim
- Speech artifact removal: verify common fillers are stripped

## References

- SOUL.md agency rule: "The player controls their character — actions, thoughts, feelings"
- Existing per-player message routing via web server
- STT pipeline (upstream dependency)
