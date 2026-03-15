# 4-13

## Problem

Problem: Players had no way to save their progress or return to a previous adventure — every time you launched the game, you started from scratch. Why it matters: Without save/load, the game is a one-session throwaway experience. Persistent sessions are the foundation of any game players will invest real time in.

---

## What Changed

We added a **Session Picker screen** — think of it like a save-game menu you'd see in any modern RPG. When you start the game, you now get a clean popup that lists all your saved adventures. Each entry shows you the session name, when you last played, which characters were in the party, and where they were in the world.

From that screen you can:
- **Load** a previous session and pick up exactly where you left off
- **Save** your current game under a name of your choosing
- **Start fresh** with a brand new adventure
- **Delete** sessions you no longer need

We also quietly added a security guard in the background: the system now validates that session file names can't be crafted to sneak outside the saves folder — a standard safety measure for any app that reads files by name.

---

## Why This Approach

The save screen is built as a **modal overlay** — it floats on top of the game without replacing it. This is the same pattern used by every major game UI toolkit because it keeps the game world "alive" in the background while you manage your saves.

Session metadata (characters, location, timestamp) is stored alongside each save file in a small companion file. This lets the picker display a rich preview without having to load the entire game state just to show the list — it stays fast even with many saves.

The path safety check uses a simple but effective technique: it confirms that any file name, no matter how it's constructed, resolves to a location inside the saves directory and nowhere else. This prevents a class of bugs where a malformed save name could theoretically access unintended files.

---
