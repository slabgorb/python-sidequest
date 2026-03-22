---
parent: context-epic-33.md
workflow: tdd
---

# Story 33-13: Emotion analysis on audio — lightweight sentiment classifier alongside Whisper to detect player tone

## Business Context

Leonard's party mode idea: when a player says "I carefully open the chest" in a nervous voice, the Narrator could respond to the *tone* as well as the words. "Your hands tremble slightly as you reach for the latch..." — because the player's voice actually was trembling. Whisper throws away this emotional information; a parallel classifier preserves it.

This is post-MVP polish that makes the AI Narrator feel eerily perceptive — reading the table's emotional state like a great DM does.

## Technical Guardrails

### Key files to create

| File | Role |
|------|------|
| `sidequest/discord/emotion_classifier.py` | Lightweight audio emotion/sentiment classifier |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/discord/whisper_transcriber.py` | (33-2) Emotion classifier runs in parallel with Whisper on the same audio buffer |
| `sidequest/discord/transcript_router.py` | (33-4) Emotion tags are attached to the transcript before routing to the orchestrator |

### Research needed (during implementation)

- **Model selection:** Evaluate lightweight emotion classifiers that run on Apple Silicon:
  - `speechbrain` emotion recognition models
  - `transformers` audio classification pipeline
  - Custom classifier on audio features (pitch variance, speaking rate, energy)
- **Emotion categories:** Map to game-useful emotions: nervous/cautious, excited/eager, angry/aggressive, sad/somber, confident, uncertain
- **Memory footprint:** Must be lightweight (<500MB) to coexist with Whisper, XTTS, and SDXL

### Patterns to follow

- **Parallel with Whisper, not sequential.** Run emotion classification concurrently with transcription on the same audio buffer. Both use `run_in_executor`.
- **Attach to Transcript model.** Extend `Transcript` (from 33-2) with optional `emotion: str | None` and `emotion_confidence: float | None` fields.
- **Inject into narrator prompt.** The orchestrator prompt includes emotion context: `"[Player tone: nervous, confidence: 0.8]"`. The narrator decides whether and how to use it.
- **Graceful degradation.** If the emotion classifier fails or is too slow, the transcript proceeds without emotion data. Emotion is enrichment, not a dependency.

### What NOT to touch

- `sidequest/orchestrator.py` — Emotion context is injected via the transcript text, not orchestrator changes
- Whisper transcription (33-2) — runs in parallel, independent
- Voice pipeline (33-1, 33-3, 33-4)

## Scope Boundaries

### In scope

- Create `EmotionClassifier` with `classify(audio: np.ndarray) -> EmotionResult`
- Define `EmotionResult` model (emotion label, confidence score)
- Run in parallel with Whisper transcription
- Attach emotion data to `Transcript` model
- Inject emotion context into the narrator prompt
- Warm-up / shutdown lifecycle
- Graceful degradation on failure

### Out of scope

- Training custom models
- Visual emotion indicators in Discord
- Per-player emotion history/tracking over time
- Emotion-based music selection (future enhancement — feed to MusicDirector)

## AC Context

- **AC1:** `EmotionClassifier` accepts an audio numpy array and returns an emotion label + confidence score
- **AC2:** Emotion classification runs concurrently with Whisper transcription (does not add latency)
- **AC3:** `Transcript` model includes optional `emotion` and `emotion_confidence` fields
- **AC4:** The narrator prompt includes emotion context when available
- **AC5:** If emotion classification fails, the transcript proceeds without emotion data (no error to the player)
- **AC6:** Emotion classifier uses < 500MB of GPU/RAM
- **AC7:** Unit tests verify emotion result model and graceful degradation

## Assumptions

- A suitable pre-trained emotion classifier exists for Apple Silicon with acceptable accuracy
- The M3 Max can run Whisper + emotion classifier + XTTS + SDXL concurrently without memory pressure
- Emotion labels are useful to the narrator prompt (may need prompt engineering to get good results)
