# E43: Custom Client: Game Flow -- Epic Context

## 1. Epic Overview

E43 completes the playable game experience on the custom client. Building on the transport layer (E50) and the client shell (E42), this epic adds: character creation over WebSocket, character selection with a "Previously on..." recap, the party status sidebar, inline scene illustrations, and the map/character sheet/inventory views.

After E43, the custom client fully replaces the Discord bot for gameplay: players create characters, the Narrator speaks, illustrations appear inline, and the party can track status and view their sheets — all without Discord.

The design reference remains the Illustrated Primer: each feature should feel like a natural part of a book, not a dashboard. The party sidebar is a bookmark ribbon. Character sheets are a found document in the narrative. Maps are illustrations, not grids.

### What "Done" Looks Like

- New players complete character creation through a series of genre-appropriate prompts in the client UI
- Returning players see a "Previously on..." recap and select their character
- Each player's book shows a portrait and status effects for all party members in the sidebar
- Scene illustrations appear inline in the narrative flow as they are generated
- Players can view their character sheet, inventory, and current area map via keyboard shortcuts or buttons

## 2. Dependencies

### Hard Dependencies (Must Exist Before E43 Work Starts)

| Dependency | Source | Status | Why |
|---|---|---|---|
| `NarrativeView.append_narration()` + `append_image()` | E42-2 | E42 | Character creation scenes and illustrations render here |
| `GameClient.send()` + message dispatch | E42-3 | E42 | Character creation responses sent as `SESSION_CONTROL` or `PLAYER_ACTION` messages |
| `ConnectScreen` → `SESSION_EVENT player_joined` | E42-4 | E42 | Character creation begins after join event |
| `CHARACTER_CREATION` message type | E50-1 | E50 | Protocol type used for all character creation messages |
| `IMAGE` message type + HTTP URL | E50-5 | E50 | Scene illustrations delivered as IMAGE messages |
| `CharacterBuilder` state machine | `sidequest/game/character_builder.py` | Done | Server drives it; client renders scenes and collects choices |
| `PARTY_STATUS` message type | E50-1 | E50 | Server sends party state; sidebar renders it |

### Downstream Dependents

No epics depend on E43 for MVP. E43 completes the MVP.

### External Dependencies

None beyond E50/E42 dependencies already established.

## 3. Design Decisions

### 3.1. Character Creation: Server Drives, Client Renders

The `CharacterBuilder` state machine runs on the server, unchanged. The server sends `CHARACTER_CREATION` messages containing the scene narration, available choices, and current state. The client renders the scene in the narrative panel and collects the player's choice (numbered selection or freeform text). The choice is sent back as a `SESSION_CONTROL {"command": "creation_response", "choice": ...}` message.

This mirrors the Discord DM pattern exactly — the bot sent scene text as a DM, the player replied, the bot called `apply_choice()`. The custom client is structurally identical, just with WebSocket instead of DMs and `QWebEngineView` instead of Discord embeds.

### 3.2. Character Selection: Part of the Join Flow

When a player joins an active session (with existing characters), the server immediately sends a `CHARACTER_CREATION {"state": "select", "characters": [...]}` message. The client shows a selection UI in the narrative panel (not a separate screen). After selection, the character sheet and sidebar populate. This integrates selection naturally into the narrative flow rather than interrupting it with a modal.

### 3.3. Inline Illustrations: Appended Immediately on IMAGE Message

When an `IMAGE` message arrives, `NarrativeView.append_image(url, description)` is called immediately. The image loads asynchronously via QWebEngineView's standard resource loading. No waiting, no loading spinner — the image appears as the Chromium engine fetches it from the HTTP server. This is the same behavior as any `<img>` tag in a web page.

### 3.4. Party Sidebar: Simple, Collapsible

The party sidebar shows portrait images (if available, generated during character creation), HP bars, and status effects. It uses standard Qt widgets (`QListWidget` or custom `QWidget` with `QPainter`) — not HTML. The narrative panel dominates at ~70% width; the sidebar gets ~30%. It collapses to an icon strip on demand.

### 3.5. Modal Views: Overlay on QWebEngineView

Map, character sheet, and inventory views are rendered as HTML pages injected into the `QWebEngineView` — not separate windows. A toggle shows the view by calling `runJavaScript` to swap the visible content. This keeps them genre-themed automatically (same CSS applies) and avoids multiple windows.

## 4. Story Breakdown

| Story | Points | Priority | Description |
|---|---|---|---|
| 43-1 | 3 | P1 | Character creation flow: `CHARACTER_CREATION` messages rendered in narrative panel, choices submitted back to server |
| 43-2 | 2 | P1 | Character selection (existing characters) and "Previously on..." recap display |
| 43-3 | 2 | P1 | Party status sidebar: portraits, HP bars, status effect badges |
| 43-4 | 2 | P1 | Inline scene illustration display: `IMAGE` message → `append_image()` → inline render |
| 43-5 | 2 | P1 | Map, character sheet, and inventory overlay views |

**Total: 11 points**

## 5. Risk & Mitigation

| Risk | Severity | Mitigation |
|---|---|---|
| `CharacterBuilder` scene format changes break client rendering | Low | The client renders whatever HTML is in the `scene.narration` field — it doesn't parse structure. Format changes are backward-compatible. |
| Portrait image URL unavailable at character announcement time | Low | Show a placeholder silhouette until the portrait `IMAGE` message arrives. |
| `QWebEngineView` runJavaScript timing: DOM not ready when image arrives | Low | Already handled by `loadFinished` pattern established in 42-2. |
| Party sidebar width fights narrative panel on small screens | Low | Sidebar collapsible from the start; test at 1024px width minimum. |
| Map view: game state has no map image for all genre packs | Medium | Map view shows "No map available" placeholder if `GameState.world_map` is not set. Always graceful. |

## 6. Testing Strategy

- **Unit:** Character creation flow — mock `GameClient`, send `CHARACTER_CREATION` messages, assert `NarrativeView.append_narration()` is called with scene text and choices are sent back correctly
- **Unit:** Party sidebar — construct `PARTY_STATUS` payload, assert sidebar widgets show correct names, HP values, and status badges
- **Unit:** `append_image()` — verify `<img>` tag appears in narrative with correct `src` and `alt`
- **Integration:** Full character creation round-trip with live `GameServer` — new player connects, `CharacterBuilder` runs to completion over WebSocket, character appears in `GameState`
- **Integration:** Session load with returning player — "Previously on..." recap appears, character selection completes
- **Visual:** Manual verification that genre CSS applies to overlay views (map, sheet)
