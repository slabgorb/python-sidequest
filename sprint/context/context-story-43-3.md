---
parent: 43-context.md
workflow: tdd
---
# Story 43-3: Party status sidebar (portraits, HP, status effects)

## Business Context

Players need to know who is in the party, how they're doing, and what status effects are active. The party sidebar is a glanceable overview — not a detailed character sheet, just enough to track the party at a glance: name, portrait thumbnail, HP fraction, and any active status effect badges.

This is the right-side panel in the UI layout from the ADR: ~30% width, collapsible, always visible during play.

## Technical Guardrails

- **Create:** `sidequest/client/party_panel.py` — `PartyPanel(QWidget)`: a `QScrollArea` containing a vertical stack of `PartyMemberCard` widgets
- **`PartyMemberCard`:** `QWidget` with: portrait `QLabel` (square thumbnail, 64x64), name `QLabel`, HP bar (`QProgressBar` styled with genre colors), status effect badges (`QLabel` list, genre-appropriate text)
- **`PARTY_STATUS` message payload:** `{"characters": [{"id": str, "name": str, "hp": int, "max_hp": int, "status_effects": [str], "portrait_url": str | null}]}`
- **Server-side:** After every `NARRATION` delivery, send `PARTY_STATUS` to all clients with the current party state. Pull from `MultiplayerSession.players` — the `Character` objects have `hp`, `max_hp`, and `status_effects` fields. (Verify field names against `sidequest/game/character.py` before implementing.)
- **Portrait loading:** If `portrait_url` is present (set when portrait image was generated), load the image from the HTTP server via Qt network request. Until loaded (or if null), show a placeholder SVG silhouette.
- **Status effect badges:** Status effects are rendered as small `QLabel` badges with `border-radius: 3px` in the Qt stylesheet, using `var(--accent)` color (hardcode for now; proper CSS injection into Qt widgets is complex). Use the string value directly — it comes from the genre pack as in-fiction language.
- **Collapse:** A `QPushButton("◀")` on the right edge of the sidebar collapses it to 0 width (hide all party cards, show only the button). A second press restores it. Use `QSplitter` in the main window layout so collapse adjusts the narrative panel width naturally.
- **Integrate into main window:** `sidequest/client/app.py` — add `PartyPanel` as the right pane of a `QSplitter` (narrative panel left, party panel right, default ratio 70/30).

## Scope Boundaries

**In scope:**
- `PartyPanel` and `PartyMemberCard` widgets
- `PARTY_STATUS` handler updating all cards
- Portrait loading from HTTP URL (async via Qt network or `QNetworkAccessManager`)
- Placeholder portrait when URL is null or image fails to load
- HP bar with current/max values
- Status effect badge list
- Collapse/expand button
- Server-side `PARTY_STATUS` send after each narration delivery

**Out of scope:**
- Click-through to character sheet (43-5)
- Detailed tooltips on status effects (future)
- Animation on HP changes
- Portrait generation (that's part of 43-4's IMAGE message handling)

## AC Context

1. **Sidebar visible on connect:** After joining and selecting a character, the party sidebar is visible on the right side of the main window.

2. **Party cards update on PARTY_STATUS:** Receiving `PARTY_STATUS {"characters": [{"name": "Kael", "hp": 15, "max_hp": 20, ...}]}` shows a card with "Kael", an HP bar at 75%, and no status badges.

3. **HP bar reflects ratio:** HP bar fill percentage = `hp / max_hp`. At 10/20 HP, the bar is 50% filled.

4. **Status badges appear:** A character with `"status_effects": ["Charmed"]` shows a badge labeled "Charmed" on their card.

5. **Portrait placeholder shown:** When `portrait_url` is null, a placeholder silhouette is displayed in the portrait area.

6. **Portrait loads from URL:** When `portrait_url` is a valid HTTP URL, the portrait image loads and replaces the placeholder.

7. **Collapse works:** Clicking the collapse button hides the party panel and expands the narrative panel to fill the width. Clicking again restores the split.

8. **PARTY_STATUS sent after narration:** After a turn resolves and `NARRATION` is sent to all clients, the server also sends `PARTY_STATUS` reflecting the updated character states.

## Assumptions

- `Character` model has `hp`, `max_hp`, and `status_effects` fields — verify against `sidequest/game/character.py` before implementation
- Portrait URLs come from earlier `IMAGE` messages during character creation (stored on the Character object by the server after generation)
- Status effect strings are already in genre-appropriate in-fiction language (the PerceptionRewriter and StatusEffect system handle this)
- `QProgressBar` can be styled sufficiently with Qt stylesheets — no custom painting needed
