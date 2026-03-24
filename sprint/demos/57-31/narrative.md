# 57-31

## Problem

Problem: New players who connected to the game were dropped straight into the narrative with no character of their own — the character creation flow existed in isolation, disconnected from the live game session. Why it matters: Without this connection, the game can't know who you are, what you look like, or what your backstory is before the story begins — making every session feel generic and impersonal.

---

## What Changed

Think of the game like a hotel check-in. Before this change, the front desk (the server) would greet you, but the door to your room would open immediately regardless — skipping the check-in entirely.

Now the app listens carefully to what the server says when you first connect:

- **New player?** The app opens a guided character creation experience — a short, scene-by-scene conversation where you pick your origin, name, class, and background.
- **Returning player?** The app skips creation entirely and takes you straight to where you left off.
- **Mid-creation?** Every choice you make (clicking an option, typing your name, confirming your character) is sent back to the server in real time. A loading indicator shows while the server crafts the next scene.
- **Done?** The moment the server says "character complete," the creation screen fades away and the game world opens up.

The character creation screen itself is a new component that handles four interaction types: picking from a list of choices, typing freeform backstory, entering your character's name, and confirming your final sheet.

---

## Why This Approach

The game already had a well-defined message protocol (the "language" the browser and server use to talk). Rather than inventing a new communication channel, this work teaches the existing connection to recognize two new types of messages: `SESSION_EVENT` (which tells the app what kind of player you are) and `CHARACTER_CREATION` (which carries each scene of the builder back and forth).

Keeping a "session phase" variable (`connect → creation → game`) means the app always knows which screen to show and can safely ignore out-of-order messages — for example, if a stale creation message somehow arrives after you're already in the game, it gets ignored rather than kicking you back to the builder.

The entire flow is covered by 16 automated tests written before the feature was built (test-driven development), which means regressions will be caught automatically as the codebase grows.

---
