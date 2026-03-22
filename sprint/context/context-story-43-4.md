---
parent: 43-context.md
workflow: tdd
---
# Story 43-4: Inline scene illustration display

## Business Context

Illustrations are the "illustrated" in Illustrated Primer. When the `RenderQueue` generates a scene image on the server, every player's book should show it inline with the narration — not as a separate attachment, not as a pop-up, but flowing naturally between paragraphs exactly where the scene was narrated.

This story wires the `IMAGE` message (already delivered by E41-5) to `NarrativeView.append_image()` (already implemented in E42-2). The remaining work is the client-side `IMAGE` handler dispatch, ensuring correct placement in the narrative flow, and handling the loading state gracefully.

## Technical Guardrails

- **Modify:** `sidequest/client/connection.py` — add `IMAGE` handler in `GameClient` dispatch. Call `narrative_view.append_image(payload["url"], payload["description"])`.
- **`append_image()` already exists** in `NarrativeView` from E42-2. Verify its HTML output:
  ```html
  <div class="image-block">
    <img class="scene-image" src="{url}" alt="{alt}" loading="lazy">
    <p class="image-caption">{alt}</p>
  </div>
  ```
  Add `loading="lazy"` attribute if not already present. Add caption display — the `description` field should render as a small italic caption below the image.
- **Image placement:** Images should appear at the bottom of the current narrative content — after the most recent narration block. The server sends `IMAGE` messages after the corresponding `NARRATION` message in the same turn, so order of receipt is already correct.
- **Loading state:** While the image loads (async by the Chromium engine), the space is empty or shows a subtle placeholder. No progress spinner needed — Chromium handles this.
- **Failure state:** If an image fails to load (server URL unreachable), the `<img>` tag's `alt` text shows. Add a CSS rule: `.scene-image[src=""] { display: none; }` to hide broken-image icons entirely.
- **Character portrait delivery:** When a new character is created and a portrait is generated, the server sends an `IMAGE` message targeted at all clients (same mechanism as scene illustrations). Additionally, store the portrait URL on the `Character` object server-side so it can be included in `PARTY_STATUS` messages for the sidebar. This cross-cutting concern — portrait arrives as IMAGE, used in sidebar — must be tracked: client receives IMAGE, sidebar handler also needs to update the portrait for the relevant character.
- **Per-player image variants (future):** For MVP, all `IMAGE` messages are broadcast to all clients. The client does not need to filter — it just renders whatever IMAGE arrives. Silent asymmetry for illustrations is post-MVP.

## Scope Boundaries

**In scope:**
- `IMAGE` handler in `GameClient` dispatch → `narrative_view.append_image()`
- Caption rendering below image (`<p class="image-caption">`)
- `loading="lazy"` attribute
- Failure state CSS (hide broken image icon)
- On character portrait IMAGE: notify `PartyPanel` to update portrait for the character (via a side-channel callback or signal)

**Out of scope:**
- Per-player image variants (perception-altered illustrations — future)
- Image zoom / lightbox on click
- Image caching on client disk
- Progress indicator during image generation on server

## AC Context

1. **IMAGE message triggers append_image:** When `GameMessage(type=IMAGE, payload={"url": "http://...", "description": "A foggy tavern"})` arrives, `narrative_view.append_image()` is called with those arguments.

2. **Image appears inline:** The image is rendered inside `#narrative` as a `div.image-block` containing an `<img>` tag with the correct `src`.

3. **Caption rendered:** The `description` text appears as a `<p class="image-caption">` below the image.

4. **Broken image hidden:** When an image URL returns 404, no broken-image icon appears — the space is empty.

5. **Portrait updates sidebar:** When an `IMAGE` message arrives for a character portrait (identified by description matching `"Portrait: {name}"` or a `character_id` field in the payload), `PartyPanel` updates the corresponding character's portrait thumbnail.

6. **Images appear after narration:** In a sequence of `NARRATION` then `IMAGE` messages from the same turn, the image appears below the narration text in the narrative panel.

## Assumptions

- `QWebEngineView` fetches the image URL automatically via its network stack — no manual HTTP request needed on the client
- The server URL is accessible from the client machine (same host, or via tunnel)
- Portrait images can be distinguished from scene illustrations either by a `character_id` field in the `IMAGE` payload, or by convention in the `description` field — decide server-side and document it
- `NarrativeView.append_image()` from E42-2 is fully implemented; this story adds the dispatch handler and caption feature only
