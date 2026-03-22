---
parent: context-epic-33.md
workflow: tdd
---

# Story 33-7: Three-tier utterance classification — LLM classifies game action vs meta-reaction vs off-topic

## Business Context

Players chat, react, and play simultaneously in the voice channel. Not everything they say is a game action. "That was awesome!" is a meta-reaction. "Pass the chips" is off-topic. "I search the altar" is a game action. Without classification, the Narrator would try to respond to everything — including pizza orders.

The three-tier system lets the Narrator respond only to game actions, log meta-reactions as engagement signals (useful for narrator-initiated engagement in 33-12), and silently discard off-topic speech.

## Technical Guardrails

### Key files to create

| File | Role |
|------|------|
| `sidequest/discord/utterance_classifier.py` | LLM-based three-tier classification of voice transcripts |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/agents/intent_router.py` | `IntentRouter` — the existing intent classification system. It routes player input to narrator/combat/NPC/world_state agents. The utterance classifier is a *pre-filter* that runs before the intent router — it decides whether the input is game-relevant at all |
| `sidequest/agents/music_director.py` | Reference for `_call_claude()` pattern — calling Claude CLI subprocess for classification |
| `sidequest/discord/transcript_router.py` | (From 33-4) The classifier integrates here — transcripts are classified before being routed to the orchestrator |

### Patterns to follow

- **Claude CLI subprocess for classification.** Use the same `claude -p` pattern as `MusicDirector._call_claude()`. Send a prompt with the transcript batch and game context, asking Claude to classify each utterance.
- **Batch classification.** Classify the entire debounce batch in a single LLM call — not one call per utterance. The prompt includes all transcripts with character names and asks for a JSON response classifying each.
- **Enum for tiers.** `UtteranceTier.GAME_ACTION`, `UtteranceTier.META_REACTION`, `UtteranceTier.OFF_TOPIC`
- **Fallback to GAME_ACTION.** If classification fails or is ambiguous, default to treating the utterance as a game action. Better to respond to table chatter than to ignore a game action.

### Prompt design

```
You are an AI Dungeon Master's assistant. Given a batch of player utterances
from a tabletop RPG session, classify each as:
- GAME_ACTION: A player directing their character to do something in the game
- META_REACTION: A player reacting to the game experience (excitement, comments about visuals, etc.)
- OFF_TOPIC: Conversation unrelated to the game

Current game context: {brief scene summary}

Utterances:
1. Thorin: "I want to search the altar for hidden compartments"
2. Elara: "Oh man, that picture was amazing"
3. Keith: "Should we order pizza?"

Respond with JSON: [{"index": 1, "tier": "GAME_ACTION"}, ...]
```

### What NOT to touch

- `sidequest/agents/intent_router.py` — The intent router runs AFTER utterance classification, on game actions only
- `sidequest/orchestrator.py` — No changes
- Audio pipeline (33-1, 33-2, 33-3)

## Scope Boundaries

### In scope

- Create `UtteranceClassifier` with `classify(transcripts: list[Transcript], game_context: str) -> list[ClassifiedUtterance]`
- Define `UtteranceTier` enum (GAME_ACTION, META_REACTION, OFF_TOPIC)
- Use Claude CLI subprocess for classification
- Batch classification (one LLM call per debounce batch)
- Integrate into `TranscriptRouter` — only GAME_ACTION utterances proceed to the orchestrator
- META_REACTION utterances are logged (for future 33-12 narrator engagement)
- OFF_TOPIC utterances are discarded
- Fallback: classification failure defaults to GAME_ACTION

### Out of scope

- Wake word detection (future enhancement)
- Engagement tracking metrics (33-12 will consume the logged meta-reactions)
- Modifying the intent router
- Custom fine-tuned classifier (LLM is sufficient for 4-player sessions)

## AC Context

- **AC1:** `UtteranceClassifier` correctly classifies "I search the altar" as GAME_ACTION
- **AC2:** "That was awesome" and "Great picture" are classified as META_REACTION
- **AC3:** "Pass the chips" and "What time is it" are classified as OFF_TOPIC
- **AC4:** Only GAME_ACTION utterances are routed to the orchestrator
- **AC5:** META_REACTION utterances are logged with user ID and text for downstream engagement tracking
- **AC6:** Classification failure (LLM error, timeout) defaults to GAME_ACTION
- **AC7:** Batch of 4 utterances is classified in a single LLM call
- **AC8:** Unit tests verify classification with mocked Claude CLI responses
