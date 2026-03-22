---
parent: 43-context.md
workflow: tdd
---
# Story 43-5: Map, character sheet, and inventory views

## Business Context

Players occasionally need reference views: where are we on the map, what does my character look like on paper, what am I carrying? These views should feel like pages in the book — not dashboards, not separate windows.

This story implements the three reference views as HTML overlays in the `QWebEngineView`. They share the genre CSS already applied to the narrative panel, so they look and feel like part of the same book.

## Technical Guardrails

- **Overlay pattern:** The `QWebEngineView` hosts both the narrative content and these reference views. Implement a simple show/hide system using JavaScript: the base HTML gets a `<div id="overlay-view" style="display:none">` alongside `<div id="narrative">`. Showing a view injects HTML into `#overlay-view` and sets `display:block`; hiding restores `#narrative` visibility.
- **Create:** `sidequest/client/overlay_views.py` — `OverlayViewManager`: methods `show_map()`, `show_character_sheet()`, `show_inventory()`, `hide()`. Each method calls `narrative_view.show_overlay(html_content)`.
- **Modify:** `sidequest/client/narrative_view.py` — add `show_overlay(html: str)`, `hide_overlay()` methods. `show_overlay` injects into `#overlay-view`, hides `#narrative`, shows `#overlay-view`. `hide_overlay` reverses.
- **Keyboard shortcuts:** M → map, C → character sheet, I → inventory, Escape → close overlay. Use `QShortcut` in the main window.
- **Map view:** HTML that displays the world map image if available (`GameState.world_map_url` or an IMAGE message keyed to the map). Show "No map available" if not set. Add a brief text description of the current location.
- **Character sheet view:** HTML table showing name, class, level, HP, stats, traits, and active status effects. Data comes from the most recent `PARTY_STATUS` message (the current player's entry). Format as an in-fiction document: "Field Report on {name}" or genre equivalent.
- **Inventory view:** HTML list of items, each showing name, description, and quantity. Data from `PARTY_STATUS` payload (extend the `character` entry to include `inventory: [{"name": str, "description": str, "quantity": int}]`).
- **Back button / keyboard close:** Each overlay has a visible "← Back to story" button that calls `hide_overlay()` plus the Escape shortcut.
- **Genre CSS applies:** Overlays inherit the genre CSS already injected into `#genre-theme`. No additional CSS injection needed.
- **`MAP_UPDATE` message:** When `MAP_UPDATE` arrives from the server (Story 41-2 stub), store it and update the map view if it's currently displayed.

## Scope Boundaries

**In scope:**
- `OverlayViewManager` with `show_map()`, `show_character_sheet()`, `show_inventory()`, `hide()`
- `NarrativeView.show_overlay()` and `hide_overlay()` methods
- Keyboard shortcuts (M, C, I, Escape)
- "← Back to story" button in each overlay
- Map view (image + current location text, or "No map available")
- Character sheet view (stats, traits, status effects)
- Inventory view (item list)
- `PARTY_STATUS` extended with `inventory` field

**Out of scope:**
- Interactive map (click to move, fog of war) — future feature
- Per-item actions from inventory view (use, equip) — future feature
- Quest log view (not in this story's scope; the PRD mentions FR17 as a requirement but it's deferred)
- Printing or exporting character sheet

## AC Context

1. **Keyboard shortcut opens map:** Pressing M while the main window has focus shows the map overlay and hides the narrative panel.

2. **Escape closes overlay:** Pressing Escape while an overlay is visible hides the overlay and shows the narrative panel.

3. **"Back to story" button works:** Clicking the "← Back to story" button in any overlay has the same effect as pressing Escape.

4. **Character sheet shows current stats:** After a `PARTY_STATUS` update, opening the character sheet (C) shows the current player's correct name, HP, and stat values.

5. **Inventory lists items:** After a `PARTY_STATUS` with inventory data, opening the inventory (I) shows the item list with name and description.

6. **Map shows "No map available" gracefully:** When no world map has been set in game state, the map view shows "No map available for this area" rather than a broken image.

7. **Genre CSS applies to overlays:** The character sheet and inventory views use the genre colors (background, text, accent) from the injected genre CSS — they look like part of the same book.

8. **Narrative resumes after close:** After closing an overlay, the narrative panel reappears with all previous content intact (the overlay does not clear the narrative).

## Assumptions

- Character sheet data comes from the client's stored copy of the most recent `PARTY_STATUS` payload — no additional server request needed
- `PARTY_STATUS` is extended server-side to include `inventory` before this story's character sheet and inventory views are tested end-to-end
- The world map image URL is either delivered via `MAP_UPDATE` message or stored as a static asset URL in the `SESSION_EVENT loaded` payload — decide server-side
- Overlays are simple HTML, not interactive widgets — no form elements, no dragging, no JavaScript UI framework
