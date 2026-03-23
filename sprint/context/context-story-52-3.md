---
parent: context-epic-52.md
workflow: tdd
---

# Story 52-3: Action framing classifier — SPEECH/ACTION/EMOTE/META tags on player input

## Business Context

Players submit raw transcribed voice input. Without framing context, the narrator treats "I hate this dungeon" the same as "I run through the dungeon" — but one is in-character speech, the other is a physical action. Getting this wrong produces narration that sounds off: the narrator might narrate a speech act as movement, or turn a question about the rules into a dramatic in-world event.

Framing tags give the narrator the minimal semantic signal it needs to handle each input correctly. A `SPEECH` tag signals in-world dialogue; an `ACTION` tag signals physical behavior; `EMOTE` signals body language; `META` signals a rules or out-of-character question that should receive a mechanical answer, not narration. The tag travels with the action into the narrator prompt so the narrator can incorporate it naturally.

Rule-based classification handles the obvious cases fast (dictated commands, quoted speech, question marks) with zero latency. The haiku LLM fallback handles ambiguous inputs that pattern matching cannot resolve, keeping classification cost low.

## Technical Guardrails

- **New file:** `sidequest/game/framing_classifier.py`
  - `FrameTag` enum: `SPEECH`, `ACTION`, `EMOTE`, `META`
  - `FramedAction` dataclass: `action: str`, `tag: FrameTag`, `confidence: float` (0.0–1.0)
  - `FramingClassifier` class with method `async def classify(self, text: str) -> FramedAction`
  - Rule engine runs synchronously first; if confidence < threshold (0.7), falls back to LLM

- **Rule patterns (implement in order of priority):**
  - `SPEECH`: starts with a quotation mark (`"`, `'`, `"`), or starts with `I say`, `I tell`, `I shout`, `I whisper`, `I ask` (case-insensitive). Confidence 0.95.
  - `META`: contains `?` anywhere, or starts with known meta prefixes: `how does`, `what is`, `can I`, `is it possible`, `what are the rules`. Confidence 0.90 for `?`, 0.85 for prefix match.
  - `EMOTE`: starts with `*` or ends with `*`, or starts with `I shrug`, `I nod`, `I smile`, `I frown`, `I laugh`, `I wince`. Confidence 0.90.
  - `ACTION`: everything else that is not classified above, or any sentence starting with a first-person verb that is not in the speech/emote lists. Confidence 0.75 (rule-based default).
  - `SPEECH` also matches if the entire input is wrapped in `*` (common IRC/tabletop emote convention — treat as `EMOTE` not `SPEECH` when wrapped in asterisks).

- **LLM fallback:** Only invoke if highest rule confidence < 0.7. Use the `claude` CLI subprocess pattern (`claude -p` with `--model claude-haiku-*`). Prompt: one-shot classification request, return JSON `{"tag": "ACTION", "confidence": 0.85}`. Parse and return. On parse failure or subprocess error, default to `FrameTag.ACTION` with confidence 0.5.

- **Integration point:** `CollectWindow.submit` (52-2) or `GameServer._handle_action` calls `await classifier.classify(action)` and stores `frame_tag` on the `PendingAction`. The narrator prompt builder reads `frame_tag` and prepends the appropriate framing to the action text.

- **Narrator prompt injection:** The `frame_tag` is passed to `Orchestrator._build_agent_context` as metadata. The context builder prepends a tag line:
  - `SPEECH`: `[Player speaks in-character]: {action}`
  - `ACTION`: `[Player attempts an action]: {action}`
  - `EMOTE`: `[Player's body language]: {action}`
  - `META`: `[Out-of-character question — answer mechanically, do not narrate]: {action}`

- **Do NOT touch:**
  - `Orchestrator.handle_player_input` signature — tag injection happens in context building, not the method signature
  - `MultiplayerSession` — it passes text through; framing is resolved before batching
  - Any audio or render pipelines

- **No Anthropic SDK:** The LLM fallback must use `asyncio.create_subprocess_exec("claude", "-p", ...)` per the project-wide rule. See `_send_headless` in `orchestrator.py` for the canonical pattern.

## Scope Boundaries

**In scope:**
- `sidequest/game/framing_classifier.py` — `FrameTag`, `FramedAction`, `FramingClassifier`
- Rule-based classification for all four tags
- LLM haiku fallback for low-confidence inputs
- Integration into `PendingAction` (add `frame_tag: FrameTag` field in 52-2's dataclass, or extend it here)
- Narrator prompt injection via `_build_agent_context`
- Tests: each rule pattern fires correctly, LLM fallback invoked only when confidence < 0.7, narrator prompt contains correct tag prefix

**Out of scope:**
- Per-player framing memory (remembering that this player tends to speak in-character)
- Framing confidence display in the client UI
- Multi-tag inputs (one tag per action — pick the highest confidence tag)
- Detecting when a `META` question is actually part of in-world dialogue (edge case, not required)
- Any changes to the TUI input path

## AC Context

1. **SPEECH — quoted text:** `classify('"I am no thief," she said')` returns `FrameTag.SPEECH` with confidence >= 0.9. Test: direct call with quoted string.

2. **SPEECH — verb prefix:** `classify("I say to the guard: we mean no harm")` returns `FrameTag.SPEECH`. Test: case-insensitive prefix match.

3. **META — question mark:** `classify("Can I pick the lock?")` returns `FrameTag.META` with confidence >= 0.85. Test: question mark anywhere in text.

4. **META — prefix match:** `classify("How does the poisoning mechanic work")` returns `FrameTag.META` even without `?`. Test: `how does` prefix, case-insensitive.

5. **EMOTE — asterisk wrapping:** `classify("*looks nervously at the door*")` returns `FrameTag.EMOTE`. Test: starts and ends with `*`.

6. **ACTION — default:** `classify("I run toward the castle gate")` returns `FrameTag.ACTION`. Test: no speech/emote/meta signals present.

7. **LLM fallback not called for high-confidence:** When rule confidence >= 0.7, no subprocess is spawned. Test: mock subprocess; assert not called for a clear SPEECH input.

8. **LLM fallback called for ambiguous:** When all rules produce confidence < 0.7 (e.g., `"continue"`), the subprocess is invoked. Test: mock subprocess returning `{"tag": "ACTION", "confidence": 0.80}`; assert `FramedAction.tag == FrameTag.ACTION`.

9. **LLM parse failure → ACTION default:** If the subprocess returns malformed JSON, `classify` returns `FrameTag.ACTION` with confidence 0.5 without raising. Test: mock subprocess returning `"not json"`.

10. **Narrator prompt injection:** After classification, `_build_agent_context` for the narrator includes `[Player attempts an action]:` prefix when `frame_tag == ACTION`. Test: inspect the composed context string.

## Assumptions

- `claude haiku` is available in the installed CLI; if it is not, the subprocess will fail and the ACTION default will apply
- Framing classification is called per-action, before the collect window batches actions — this means classification happens on each individual player submission, not on the composed batch prompt
- The `PendingAction.frame_tag` field added here is also consumed by 52-4's `ACTION_QUEUE` broadcast, which shows players the tag alongside each pending action
- Voice-transcribed input may have unusual capitalization and lack punctuation — all rule matches must be case-insensitive and should not rely on terminal punctuation

## Interaction Patterns

**Classifier → narrator flow:**
```
Player says: "I attack the orc"
  → FramingClassifier.classify("I attack the orc")
  → FramedAction(action="I attack the orc", tag=ACTION, confidence=0.75)

Narrator prompt context includes:
  "[Player attempts an action]: I attack the orc"
```

**META query path:**
```
Player says: "how many hit points do I have?"
  → FrameTag.META, confidence=0.90

Narrator prompt context includes:
  "[Out-of-character question — answer mechanically, do not narrate]: how many hit points do I have?"
```
