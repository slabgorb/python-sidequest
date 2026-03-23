---
story_id: "55-4"
jira_key: "none"
epic: "55"
workflow: "tdd"
---

# Story 55-4: Pull quotes — narrator-tagged dramatic lines styled as decorative callouts

## Story Details

- **ID:** 55-4
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking

**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-23T16:27:26Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T16:26:50Z | 2026-03-23T16:27:26Z | 36s |
| red | 2026-03-23T16:27:26Z | - | - |

## Story Summary

Pull quotes are dramatic narrator lines rendered as centered, styled callouts using genre-themed typography. The narrator uses standard markdown blockquote syntax (`> `) to mark pull quotes. The rendering layer extends `simpleMarkdown()` to parse blockquotes and apply genre-themed CSS styling.

**Context:** Epic 55 (Illustrated Book Polish) adds visual polish to narrative output. Stories 55-3 (GenreTheme), 55-1 (Drop caps), and 55-2 (Dinkus ornaments) are completed. This story adds pull quote styling.

## Acceptance Criteria

### AC1: Blockquote syntax renders as pull quote
When narrator output contains markdown blockquote syntax (`> text`), it renders as a styled pull quote — centered, larger font, with genre-themed accent.

### AC2: Multi-line blockquotes
Consecutive `> ` lines render as a single pull quote block.

### AC3: Genre-themed styling
Pull quote border color, quote mark glyph, and font size are driven by genre theme (accent color, font preferences).

### AC4: Pull quotes don't nest inside narration blocks
A pull quote is its own visual block — it breaks out of paragraph flow, centered, with spacing above and below. Not inline.

### AC5: Graceful handling of edge cases
Empty or single-character blockquotes (`> ` or `> x`) render without error.

## Key Files to Modify

- `sidequest/client/narrative_view.py` — Extend `simpleMarkdown()` JS to style `> ` blockquote syntax
- `sidequest/ui/theme.py` — Add `.pull-quote` CSS rules using genre theme colors
- `genre_packs/*/theme.yaml` — Optional `pull_quote` config (quote mark glyph, style)

## Technical Guardrails

- **Markdown standard:** Use standard `> ` blockquote syntax. No new tagging system needed. Narrator naturally outputs markdown.
- **CSS-only:** No NarrationSegment.tags needed. Pull quotes are detected in rendered markdown, not at segment level.
- **Genre-themed:** Quote mark glyphs, border color, font styling follow genre theme.

## Scope

**In:** blockquote parsing, genre-themed CSS, configurable quote marks, multi-line support
**Out:** automatic detection, images/decorative borders, retroactive quotes, whisper block integration

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

No deviations recorded yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

## Sm Assessment

Story 55-4 setup complete. Session file created, feature branch `feat/55-4-pull-quotes` established. Builds on completed 55-1 (drop caps), 55-2 (dinkus ornaments), and 55-3 (GenreTheme). CSS-only approach using standard markdown blockquote syntax. Ready for RED phase handoff to TEA.