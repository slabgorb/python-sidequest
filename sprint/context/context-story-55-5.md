---
parent: context-epic-55.md
workflow: tdd
---

# Story 55-5: Session opener — cinematic entry via recap, cold open, or wisdom quote

## Business Context

How a session begins sets the tone for everything that follows. Currently, session resume dumps a "Previously On" recap as plain narration — functional but not cinematic. Real storytelling uses different entry techniques depending on what serves the moment:

- **Recap:** "Previously on..." — orienting, when the last session ended mid-arc
- **Cold open:** Drop the player into action, then catch up — when momentum matters more than context
- **Wisdom quote:** A memorable line from the last session as an epigraph — when a theme or character moment carries forward

The narrator should choose the format that fits, and it should be visually distinct from regular narration — this is the title card before the episode starts.

## Technical Guardrails

### Key Files to Modify/Extend

| File | Change |
|------|--------|
| `sidequest/game/session.py` | Session resume logic — provide last-session context to narrator for opener selection |
| `sidequest/agents/narrator.py` | Opener generation — system prompt guidance for choosing recap/cold-open/quote format |
| `sidequest/client/narrative_view.py` | New `append_session_opener()` method with distinct styling |
| `sidequest/ui/theme.py` | Add `.session-opener` CSS rules |
| `sidequest/server/app.py` | Wire opener as a distinct message type before regular narration begins |

### Patterns to Follow

- **Narrator decides format** — this is a narrative decision, not a rules engine decision. The narrator sees the last session's ending state and chooses the right entry. It's the same kind of editorial judgment as choosing when to use a pull quote.
- **Distinct message type** — the opener is not regular narration. It should arrive as its own message type (e.g., `SESSION_OPENER`) so the client can style it differently. Same pattern as `NARRATION_CHUNK` vs system messages.
- **Cinematic language** — think about what we're cutting FROM. The player closed the game after a cliffhanger? Cold open into the resolution. Quiet session end? Wisdom quote as epigraph. Long gap between sessions? Full recap. The narrator has the context to make this call.

### What NOT to Touch

- The existing "Previously On" recap generation — don't remove it, the opener may USE it as one of its formats
- Session persistence / save-load mechanics — this is purely a presentation layer change
- Game state — the opener is read-only narration, it doesn't modify state

## Scope Boundaries

**In scope:**
- Narrator prompt additions for session opener format selection (recap, cold open, wisdom quote)
- `SESSION_OPENER` message type in the server → client pipeline
- `append_session_opener()` in NarrativeView with distinct visual treatment
- CSS styling for session opener (full-width, genre-themed, visually elevated)
- Drop cap integration — session openers are diamond moments, they get a drop cap

**Out of scope:**
- Pre-generated title card images (keep it typographic for V1)
- Player choice of opener format (narrator decides)
- Opener for brand-new sessions (first session has no "previously on" — it starts with character creation or scene-setting)
- Animated transitions or fade-ins

## AC Context

### AC1: Session resume triggers a styled opener

When a player resumes a saved session, the narrator generates a session opener that renders with distinct styling before regular narration begins.

**Test:** Resume a session with prior narrative history. Verify a `SESSION_OPENER` message is emitted and renders in the `.session-opener` CSS class, visually distinct from regular narration blocks.

### AC2: Narrator selects appropriate format

The narrator chooses between recap, cold open, and wisdom quote based on the prior session's ending context.

**Test:** Given a session that ended mid-combat → narrator generates a cold open that drops into the action.

**Test:** Given a session that ended with a significant NPC speech → narrator generates a wisdom quote epigraph.

**Test:** Given a session with a long narrative arc and multiple scenes → narrator generates a recap.

(Note: exact format selection is LLM judgment — tests verify the output IS one of the three formats, not which one was chosen.)

### AC3: Opener integrates with drop caps

Session openers are diamond moments. If drop caps are enabled and the opener has a renderable first letter, it gets a drop cap.

**Test:** Session opener with drop caps enabled → first letter gets drop cap treatment.

### AC4: Opener does not fire on new sessions

Brand-new sessions (no prior save) skip the opener entirely and go straight to scene-setting or character creation.

**Test:** Start a new session with no save file → no `SESSION_OPENER` message emitted.

### AC5: Opener is visually elevated

The session opener has distinct visual treatment: larger text, genre-themed styling, spacing that separates it from the narration that follows.

**Test:** Verify `.session-opener` CSS has larger font-size, distinct margins, and uses genre accent color.

## Assumptions

- The narrator can reliably select an appropriate opener format given sufficient context about the prior session's ending state (last 3-5 narration segments + game state summary)
- The existing session resume flow provides enough context to the narrator to make this decision
- A single LLM call for the opener is acceptable latency — this happens once per session, not per turn
- The client can handle a new message type (`SESSION_OPENER`) without architectural changes to the WebSocket protocol

## Visual Constraints

- Full width of narrative panel (no float, no sidebar)
- Font size: 1.1-1.3em (slightly elevated, not overwhelming)
- Genre accent color for any decorative elements (borders, rules)
- Generous vertical spacing: 32px+ below the opener before regular narration begins
- For wisdom quotes: pull quote styling (story 55-4) reused, possibly with attribution line ("— Sensei Takeda, Session 12")
- For recaps: italic body text with a "Previously..." header in small caps
- For cold opens: regular narration styling but with the drop cap — the lack of ceremony IS the cinematic choice
