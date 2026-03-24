# 57-19

## Problem

**Problem:** Players on smaller screens — 13-inch laptops, tablets, or portrait-oriented displays — see a cramped interface where the party sidebar crowd out the story text, and some controls fall off screen entirely. **Why it matters:** This is a social game played in living rooms, at kitchen tables, and on whatever screen is nearby. A layout that only works at 1440px wide locks out a real share of sessions before a single word is narrated. When the story panel is squeezed to half its intended width, the narrative experience collapses.

---

## What Changed

Think of the game screen like a newspaper front page — headline story takes center stage, sidebars carry supporting info. Before this change, that layout was rigid: every panel always showed at full size, regardless of screen width. Now the layout breathes.

**Three modes, automatic:**

- **Big monitor (1200px and up):** Nothing changes. Full party sidebar alongside the full story panel — same as always.
- **Laptop or tablet (768–1199px):** The party sidebar shrinks down to a slim strip of icons. Still present, still functional, but no longer stealing space. The story panel expands to fill what it freed up.
- **Phone or small screen (under 768px):** The sidebar disappears entirely and the story takes the whole screen. Tap or press **P** to pop up a full-screen party panel overlay, then dismiss it when done.

Resize your browser mid-session and the layout adapts instantly — no page refresh, no jarring jump.

---

## Why This Approach

The team built this as a brand-new `GameLayout` component rather than editing the existing game screen. That's an intentional separation: the existing game code manages live socket connections, real-time message state, and data wiring — machinery that has nothing to do with how panels are arranged on screen. Mixing layout breakpoint logic into that code would have made both harder to understand and maintain.

Building it separately also meant the responsive behavior could be tested in complete isolation. Thirty-two automated tests now cover every breakpoint transition, every keyboard shortcut, every edge case in the overlay lifecycle. When `GameLayout` is wired into the live game — a one-story swap — those tests travel with it and catch regressions automatically.

The mobile party panel overlay was also kept independent from the existing overlay system (used for inventory and character sheets). That system is keyboard-triggered only. The party panel overlay has a different rule: it also appears and disappears based on screen size. Coupling the two would have created subtle, hard-to-trace conflicts. Separate systems, separate rules, clean behavior.

---
