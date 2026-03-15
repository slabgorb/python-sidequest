# 4-1

## Problem

**Problem:** Players had no visual interface — the game ran as a raw command-line script with no organized layout. **Why it matters:** A well-structured screen is the foundation everything else builds on; without it, features like the story narrator, party tracker, and image display have nowhere to live.

---

## What Changed

Think of this like building the frame of a house before adding rooms. We created a five-panel screen layout for the game:

- **Story Panel** — the big center area where the narrator's text appears
- **Party Status** — a sidebar showing who's in your party
- **Input Box** — where you type your commands
- **Image Panel** — reserved space for AI-generated artwork
- **Info Bar** — a footer strip for status messages and hints

The app now launches to a structured, styled screen instead of a blank terminal.

---

## Why This Approach

We used **Textual**, a Python framework purpose-built for rich terminal UIs, paired with a CSS stylesheet for layout. This mirrors how web developers build pages — separating visual structure from logic. The benefit: each panel can be developed and tested independently, the layout adapts to different terminal sizes, and the CSS file is easy to tweak without touching game code.

---
