---
parent: 44-context.md
workflow: tdd
---
# Story 44-3: Whisper text blocks in narrative panel (inline accent-border styling)

## Business Context

The Primer metaphor requires whisper narration to feel like a marginal note — private, intimate, visually distinct from the shared narration but part of the same reading flow. A whisper block that appears in a separate panel, a toast notification, or a DM sidebar breaks the illustrated-book experience. This story makes whisper segments render inline within the `QWebEngineView` narrative panel, styled with a left accent border in the genre's accent color. Only the recipient sees it; the rendering mechanism is purely client-side (the server has already ensured non-recipients never receive the segment).

## Technical Guardrails

- **Modify:** `sidequest/client/narrative_view.py` — `NarrativeView.append_narration()`. When the incoming `NARRATION` message payload contains a `segments` list (Story 44-2 format), render each segment according to its `segment_type`. Shared segments use `div.narration-block`. Whisper segments use `div.narration-block.whisper`.
- **Modify:** `sidequest/ui/web_theme.py` — `generate_web_theme_css()`. The `.whisper` CSS rule is already sketched in the ADR:
  ```css
  .whisper {
      border-left: 3px solid var(--accent);
      padding-left: 1em;
      font-style: italic;
  }
  ```
  Ensure this rule is present in the generated CSS and that `--accent` is always defined (fallback: `#8b7355`).
- **HTML injection pattern:** `NarrativeView.append_narration()` calls `self._page.runJavaScript()` to append blocks. For whisper segments, the injected HTML is `<div class="narration-block whisper">{escaped_text}</div>`. Escape HTML entities in the text before injection to prevent XSS from Narrator output.
- **Accessibility:** Whisper blocks must carry `role="note"` and `aria-label="Private observation from the Narrator"` as specified in the UX design document.
- **Do not modify:** `PerceptionRewriter`, `NarrationParser`, server delivery. Client rendering is fully downstream.
- **Pattern:** Follow the existing `append_narration` and `append_image` patterns in `narrative_view.py` (E42). JavaScript injection via `runJavaScript` with escaped content.

## Scope Boundaries

**In scope:**
- Rendering `segment_type="whisper"` segments with `.whisper` CSS class
- `.whisper` CSS rule in `generate_web_theme_css()`
- ARIA `role="note"` and `aria-label` on whisper blocks
- HTML entity escaping for all injected text content
- Test verifying that the injected HTML differs for `shared` vs `whisper` segments

**Out of scope:**
- Whisper TTS playback (Story 44-4)
- Rendering `segment_type="perception_altered"` (not yet produced by the server)
- Any rendering on non-recipient clients (the server ensures they never receive whisper segments)
- Animated reveal or transition effects (keep the block simple and clean)

## AC Context

1. **Whisper segment renders with `.whisper` class:** Given a `NARRATION` payload where one segment has `segment_type="whisper"`, `NarrativeView.append_narration()` injects `<div class="narration-block whisper">...</div>` into the `#narrative` element.

2. **Shared segment renders without `.whisper` class:** Given a `NARRATION` payload where a segment has `segment_type="shared"`, the injected HTML is `<div class="narration-block">...</div>` — no `whisper` class.

3. **Whisper block is styled:** The `generate_web_theme_css()` output contains a `.whisper` rule with `border-left`, `padding-left`, and `font-style: italic`. The `--accent` CSS variable is defined in `:root`.

4. **ARIA annotation:** The whisper block HTML includes `role="note"` and `aria-label="Private observation from the Narrator"`.

5. **HTML entities escaped:** If the whisper text contains `<`, `>`, or `&` characters, they are escaped to `&lt;`, `&gt;`, and `&amp;` before injection. The rendered text displays the literal characters, not broken HTML.

6. **Non-whisper client unaffected:** When a `NARRATION` message contains no whisper segments (all `shared`), the narrative panel output is identical to pre-44-3 behavior. No regression.

## Assumptions

- Story 44-2 is complete: `NARRATION` payloads include a `segments` list
- `NarrativeView` exists with `append_narration()` and `runJavaScript()` from E42
- `generate_web_theme_css()` exists in `sidequest/ui/web_theme.py` from E43
- Genre themes always define an `accent` color (validated at genre pack load time)
