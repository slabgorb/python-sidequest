---
parent: context-epic-55.md
workflow: tdd
---

# Story 55-4: Pull quotes — narrator-tagged dramatic text with genre-styled emphasis

## Business Context

When a sensei imparts wisdom, when a villain delivers an ultimatum, when a prophecy is spoken — those words should look different. Pull quotes are a standard book device: a key passage rendered larger, centered, in a distinct style that says "this matters." The narrator already makes editorial decisions about what to emphasize. This gives it a typographic tool to do so.

Pull quotes also serve as memorable anchors players can scroll back to find. "What did the oracle say again?" — it's the big centered text.

## Technical Guardrails

### Key Files to Modify/Extend

| File | Change |
|------|--------|
| `sidequest/client/narrative_view.py` | Extend `simpleMarkdown()` JS to style `> ` blockquote syntax as pull quotes |
| `sidequest/ui/theme.py` | Add `.pull-quote` CSS rules using genre theme colors |
| `genre_packs/*/theme.yaml` | Optional `pull_quote` config (quote mark glyph, style) |

### Patterns to Follow

- **Narrator markdown** — the narrator already outputs markdown (bold, italic, headings). Blockquote `> ` syntax is standard markdown. No new tagging system needed — the narrator just uses `> ` when it wants emphasis.
- **No NarrationSegment.tags needed** — unlike drop caps/dinkuses, pull quotes are detected in the rendered markdown, not tagged at the segment level. This is a pure rendering-layer feature.
- **Genre-themed** — quotation mark glyphs, border color, and font styling should follow the genre theme. Low fantasy: elegant serif quotes. Neon dystopia: angled brackets or no quotes, just a glowing left border.

### What NOT to Touch

- Narrator system prompt — don't add explicit "use blockquotes for dramatic text" instructions. The narrator naturally uses markdown emphasis. If it doesn't blockquote enough, that's a prompt tuning issue, not a code issue.
- NarrationSegment model — this is CSS-only, no model changes

## Scope Boundaries

**In scope:**
- `simpleMarkdown()` extension to parse `> ` blockquote syntax
- Genre-themed pull quote CSS (centered, larger font, accent-colored border or quote marks)
- Configurable quote mark glyph per genre in theme.yaml
- Multi-line blockquote support (consecutive `> ` lines)

**Out of scope:**
- Automatic pull quote detection (narrator decides, not a classifier)
- Pull quote images or decorative borders (pure typography)
- Retroactive pull quotes from past sessions
- Pull quotes in whisper blocks (whispers already have distinct styling)

## AC Context

### AC1: Blockquote syntax renders as pull quote

When narrator output contains markdown blockquote syntax (`> text`), it renders as a styled pull quote — centered, larger font, with genre-themed accent.

**Test:** Input narration containing `> The river does not push. It flows.` → verify rendered HTML contains a styled blockquote element with pull-quote class, not a plain `<blockquote>`.

### AC2: Multi-line blockquotes

Consecutive `> ` lines render as a single pull quote block.

**Test:** Input:
```
> The river does not push.
> It flows. And in flowing,
> it arrives.
```
Verify: single pull-quote element with all three lines.

### AC3: Genre-themed styling

Pull quote border color, quote mark glyph, and font size are driven by genre theme.

**Test:** Low fantasy pull quote uses `accent` color (#CD853F) for left border. Neon dystopia uses `accent` color (#39FF14).

### AC4: Pull quotes don't nest inside narration blocks

A pull quote is its own visual block — it breaks out of the paragraph flow, centered, with spacing above and below. It is not inline.

**Test:** Narration with a paragraph, then a blockquote, then another paragraph → three distinct visual blocks with the pull quote visually separated.

### AC5: Graceful handling of empty or single-character blockquotes

Edge cases don't crash the renderer.

**Test:** `> ` (empty), `> x` (single char) → render without error, even if visually minimal.

## Assumptions

- The narrator will naturally use `> ` syntax for dramatic moments when it fits the narrative voice — no prompt engineering required for V1
- `simpleMarkdown()` in the NarrativeView JS can be extended to handle blockquote syntax without conflicting with existing parsing
- QWebEngineView renders CSS `blockquote` styling correctly (standard HTML, low risk)

## Visual Constraints

- Font size: ~1.2em (larger than body, not huge)
- Text alignment: centered or left-aligned with generous margins (genre-configurable)
- Left border: 3-4px in genre accent color (similar to whisper blocks but distinct)
- Quote marks: optional decorative glyphs above/below, genre-specific (e.g., `"` for low fantasy, `>` for neon dystopia, none for elemental harmony)
- Spacing: 20-24px above and below
- Max-width: ~80% of panel width to create visual indent
