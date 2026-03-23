# 45-4

## Problem

Problem: Players had no way to control how loud the music, sound effects, or narrator voice were during a game session — every audio channel played at a fixed volume with no way to adjust it. Why it matters: During real play sessions, different environments (headphones vs. speakers, quiet rooms vs. loud spaces) demand different balances. A narrator voice getting drowned out by background music, or SFX startling players, breaks immersion and creates friction right when the game should feel magical.

---

## What Changed

Think of the audio experience like a mixing board at a concert. Before this change, all three knobs — background music, sound effects, and the narrator's voice — were glued in place. After this change, a compact row of three sliders now lives in the client UI:

- **Music** — controls the ambient soundtrack volume (defaults to 80%)
- **SFX** — controls sound effects like combat hits and door creaks (defaults to 80%)
- **Narrator** — controls the AI voice reading the story aloud (defaults to 100%, since that's the most important)

Each slider is labeled, responds instantly as you drag it, and — crucially — **remembers your settings** the next time you launch the app. Your preferred mix is saved to a file on your machine and restored automatically every session.

---

## Why This Approach

Three reasons this was done as a compact status-bar widget rather than a settings screen buried in a menu:

1. **It's always visible.** Audio levels need to be adjustable in the moment — mid-combat, mid-narration — not by pausing the game to dig through preferences.
2. **It's non-disruptive.** Dragging a slider triggers a small 50-millisecond delay before the change fires, so rapidly scrubbing doesn't flood the audio engine with dozens of competing volume commands per second.
3. **It's durable.** Settings are written to a simple file (`~/.sidequest/client_prefs.json`). Even if the app crashes, your volume preferences survive.

---
