# ADR: Illustrated Book TUI — Inline Images with Narrative Text

**Status:** Superseded
**Date:** 2026-03-20 (retrospective)
**Superseded by:** [ADR: React Web Client](adr-react-web-client.md) — The illustrated book concept lives on in the React client's NarrativeView with inline images and genre CSS theming. The Textual TUI has been removed.

## Context

SideQuest is a text-first game — narrative prose is the primary output. But the media pipeline generates scene illustrations, character portraits, and maps. Where do these images go?

The initial approach was a dedicated image panel to the right of the narrative. This worked but felt disconnected — the image was "over there" while the story was "over here." It didn't feel like reading an illustrated book; it felt like looking at two separate screens.

The user's vision: "the TUI should feel like an illustrated book; images inline with narrative text."

## Decision

**Images are displayed inline within the narrative panel, positioned at the point in the story they illustrate. The TUI uses a Textual-based layout with responsive panels that prioritize the narrative + image reading experience.**

### Panel Layout

```
┌─────────────────────────────────────────────┐
│ Narrative Panel (scrollable)                │
│ ┌─────────────────────────────────────────┐ │
│ │ You step into the cavern...             │ │
│ │                                         │ │
│ │ ┌─────────────────┐                     │ │
│ │ │  [scene image]  │                     │ │
│ │ └─────────────────┘                     │ │
│ │                                         │ │
│ │ The stalactites drip overhead...        │ │
│ └─────────────────────────────────────────┘ │
├─────────────────────────────────────────────┤
│ Party Status │ Quest Log │ Audio Status     │
├─────────────────────────────────────────────┤
│ > Player input                              │
└─────────────────────────────────────────────┘
```

### Design Decisions

**1. Narrative panel is the primary real estate.**
The narrative panel takes the majority of the screen. Supporting widgets (party status, quest log, audio status) are compact and dockable. Empty panels are hidden automatically to reclaim space.

**2. Images render inline, not in a separate panel.**
When the render queue completes an image, it's inserted into the narrative panel at the current scroll position. The image becomes part of the story's visual flow, just like an illustration in a book.

**3. Responsive layout via `responsive.py`.**
The layout adapts to terminal size:
- **Wide terminal (>160 cols):** Side panels visible alongside narrative
- **Medium terminal (80-160 cols):** Panels below narrative
- **Narrow terminal (<80 cols):** Panels collapse to icons/hidden

**4. Genre-driven theming.**
The genre pack's `theme.yaml` controls UI colors, borders, and styling:

```yaml
# theme.yaml
colors:
  background: "#1a1a2e"
  text: "#e6e6e6"
  accent: "#c4a35a"
  combat_highlight: "#ff4444"
borders:
  style: "rounded"
  color: "#555555"
```

Different genre packs produce visually distinct experiences — dark tones for low fantasy, bright for comedy, muted for horror.

**5. Action bar and audio status dock to bottom.**
The action bar (combat actions) and audio status (now-playing indicator) are fixed at the bottom of the screen, accessible without scrolling. This follows the "always visible controls" pattern from game UIs.

**6. Combat mode transforms the layout.**
When combat starts, the TUI reconfigures:
- Turn order tracker appears
- Combat narrative replaces general narrative
- Action bar presents tactical options
- Party status shows HP prominently

When combat ends, the layout reverts.

### Key Widgets

| Widget | Purpose | Visibility |
|--------|---------|-----------|
| Narrative Panel | Story text + inline images | Always |
| Party Status | HP bars, character stats | When party exists |
| Quest Log | Active quests, filtered to active | When quests exist |
| Combat Narrative | Combat-specific display | During combat |
| Turn Order | Initiative tracker | During combat |
| Action Bar | Combat action selection | During combat |
| Image Panel | Standalone image overlay | On demand (view action) |
| Character Sheet | Detailed character overlay | On demand |
| Audio Status | Now-playing music | When music active |
| Session Picker | Save/load selection | On demand |

### Empty Panel Hiding

Panels with no content are automatically hidden. If there are no quests, the quest log disappears. If there are no party members yet (during character creation), party status is hidden. This prevents the "empty boxes" problem that makes the UI feel unfinished.

## Alternatives Considered

**1. Separate image panel (right side)**
Tried and rejected. User feedback: "I want it to feel like an illustrated book, not a dashboard." Images next to text feel disconnected from the narrative flow.

**2. Full-screen image overlay**
Available as an option (the Image Panel widget) but not the default. Breaking the reading flow for a full-screen image is disruptive for routine illustrations.

**3. Web-based UI**
Rejected. A terminal-based game has a distinct aesthetic. The TUI's constraints (text-primary, responsive to terminal size) match the tabletop-DM-amplified vision.

## Consequences

**Positive:**
- Images feel like part of the story, not a separate display
- Genre theming creates distinct visual identity per pack
- Responsive layout works in any terminal size
- Empty panel hiding keeps the UI clean during early game
- Combat mode transformation feels like the game responding to events

**Negative:**
- Terminal image support varies (iTerm2, Kitty, sixel) — some terminals can't display inline images
- Inline images disrupt text reflow on terminal resize
- The narrative panel handles both text and images — more complex widget code
- Genre theme authoring requires understanding Textual's styling system
