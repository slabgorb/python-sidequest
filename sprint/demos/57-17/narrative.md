# 57-17

## Problem

Problem: Players had no way to check their character's stats or inventory without interrupting the game flow. Why it matters: Breaking immersion to hunt through menus kills the narrative experience — especially during live sessions with real players watching.

---

## What Changed

We added two pop-up panels that players can summon instantly with a single keypress:

- **Press C** → A character sheet slides up showing your name, portrait, class, level, stats, abilities, and backstory
- **Press I** → An inventory panel shows everything you're carrying, grouped by type (weapons, armor, consumables), with equipped status and quantity counts
- **Press Escape or click outside** → Either panel vanishes, returning you to the game

The system is smart about context: it won't accidentally open a panel if you're typing in a chat box, and it won't let two panels fight for screen space at the same time.

---

## Why This Approach

**Keyboard shortcuts instead of buttons** — Players in the middle of a narrative shouldn't have to reach for a mouse. One key, instant result, back to the story.

**Overlay instead of sidebar** — A full-screen dimmed overlay keeps focus on the information without permanently stealing layout space. The game world stays visible underneath.

**Single panel policy** — Opening inventory automatically closes the character sheet. No stacking, no confusion about what's in front.

**Input-aware suppression** — If a player is typing a command, `C` and `I` are letters, not shortcuts. The system detects focused text inputs and silently ignores shortcut keys until focus leaves the field.

---
