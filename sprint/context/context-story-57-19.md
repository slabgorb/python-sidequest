---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-19: Responsive layout — collapsible sidebar, mobile-friendly breakpoints

## Business Context

The primary target is desktop browsers (1440px+), but players may join from tablets or smaller laptops. This story adds responsive breakpoints so the layout degrades gracefully: the sidebar collapses, the narrative panel fills the screen, and controls remain accessible. Not mobile-first — but mobile-functional.

The Primer metaphor actually benefits from responsive design: on smaller screens, the narrative panel dominates even more completely, reinforcing the illustrated book experience.

## Technical Guardrails

### Key Files to Create/Modify

| File | Purpose |
|------|---------|
| `client/src/styles/responsive.css` | Breakpoint media queries and layout adjustments |
| `client/src/components/App.tsx` | Layout grid responds to viewport width |

### Breakpoints

| Breakpoint | Width | Layout |
|---|---|---|
| Desktop | >= 1200px | Full layout: NarrativeView + PartyPanel sidebar + AudioStatus |
| Tablet | 768px - 1199px | Sidebar auto-collapses to icon strip, NarrativeView expands |
| Mobile | < 768px | No sidebar, NarrativeView full-width, InputBar stacks below, overlays are full-screen |

### Layout Strategy

Use CSS Grid with named areas:

```css
/* Desktop */
.game-layout {
  display: grid;
  grid-template-areas:
    "sidebar narrative"
    "sidebar input"
    "audio audio";
  grid-template-columns: 280px 1fr;
  grid-template-rows: 1fr auto auto;
}

/* Tablet */
@media (max-width: 1199px) {
  .game-layout {
    grid-template-columns: 48px 1fr;  /* icon strip */
  }
}

/* Mobile */
@media (max-width: 767px) {
  .game-layout {
    grid-template-areas:
      "narrative"
      "input"
      "audio";
    grid-template-columns: 1fr;
  }
  .party-panel { display: none; }  /* accessible via 'P' key overlay */
}
```

### Mobile PartyPanel Access

On mobile, the PartyPanel is not visible by default. Pressing 'P' opens it as a full-screen overlay (same OverlayManager from 57-17). The party data is still received and cached — just not always rendered.

### Touch-Friendly InputBar

On mobile breakpoints, the InputBar increases its touch target size and the aside toggle becomes a button instead of a keyboard shortcut.

### What NOT to Touch

- Server-side code — no changes
- NarrativeView content rendering — only layout adjustments
- PartyPanel data handling — only visibility changes
- Genre CSS theming — responsive CSS layers on top

## Scope Boundaries

**In scope:**
- CSS breakpoints for desktop, tablet, and mobile
- Grid layout that adapts to viewport width
- Sidebar auto-collapse on tablet
- Sidebar hidden on mobile, accessible as overlay
- InputBar touch-friendly sizing on mobile
- Full-screen overlays on mobile
- AudioStatus adapts to narrow widths

**Out of scope:**
- PWA (Progressive Web App) features
- Offline support
- Native mobile app
- Landscape/portrait orientation handling
- Print stylesheet

## Dependencies

- **57-1** (React shell) — base layout
- **57-2** (NarrativeView) — primary content area
- **57-3** (InputBar) — adapts to breakpoints
- **57-15** (PartyPanel) — sidebar that collapses
- **57-17** (OverlayManager) — mobile overlay access

## Integration Point

**Where does this get called?** The responsive CSS is imported globally in `client/src/index.css` or `App.tsx`. Media queries apply automatically based on viewport width. No JavaScript breakpoint detection needed — CSS Grid and media queries handle layout changes. The OverlayManager gains awareness of mobile mode for full-screen overlay behavior.

## AC Context

### AC-1: Desktop shows full layout

**What:** At 1440px width, the full layout renders: PartyPanel sidebar, NarrativeView, InputBar, AudioStatus.

**Verify:** Set viewport to 1440px. Assert sidebar is visible at 280px width. Assert narrative panel fills remaining space.

### AC-2: Tablet collapses sidebar

**What:** At 1024px width, the sidebar collapses to an icon strip (48px).

**Verify:** Set viewport to 1024px. Assert sidebar width is 48px. Assert only portrait icons are visible.

### AC-3: Mobile hides sidebar

**What:** At 375px width, the sidebar is hidden and the narrative panel is full-width.

**Verify:** Set viewport to 375px. Assert sidebar is not visible. Assert narrative panel is full-width.

### AC-4: Mobile PartyPanel accessible as overlay

**What:** On mobile, pressing 'P' opens the PartyPanel as a full-screen overlay.

**Verify:** At 375px width, press 'P'. Assert PartyPanel renders as a full-screen overlay.

### AC-5: InputBar is touch-friendly on mobile

**What:** On mobile breakpoints, the InputBar has larger touch targets.

**Verify:** At 375px width, assert InputBar input height is at least 44px (iOS minimum touch target).
