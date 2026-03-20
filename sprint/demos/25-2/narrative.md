# 25-2

## Problem

**Problem:** Players could not save or load game sessions from inside the game. The game's session picker screen existed but was disconnected — like having a save button that wasn't plugged in. Additionally, the auto-save system was writing files to the wrong location, making it invisible to the session browser. When a player did manage to load a saved game, the AI Dungeon Master didn't know about it and continued as if no game state had been loaded.

**Why it matters:** Without reliable save/load, every game session must start from scratch. For a game meant for real players on Sunday sessions, losing progress kills immersion and wastes setup time. It also makes the game unplayable for multi-session campaigns.

---

## What Changed

Three broken connections were rewired:

1. **Save/Load buttons now actually work.** When a player types `/save` or `/load` in the game, the session picker screen now opens correctly, letting them save their current game or restore a previous one.

2. **The AI knows when you've loaded a game.** After loading a saved session, the AI Dungeon Master and all on-screen panels (party status, quest log) now refresh with the restored game state. Previously, the AI would ignore the loaded state entirely.

3. **Auto-save files are now findable.** The game's automatic save was writing a single flat file in a location the session browser couldn't see. Now auto-saves are stored in a proper subfolder (`autosave/`) alongside manual saves, so they show up in the load screen.

---

## Why This Approach

The fix was surgical — only one file changed (`app.py`, the main TUI application). All three gaps were addressed by connecting existing, already-built components rather than rewriting anything. This kept risk low and the change minimal. The auto-save format change to a subdirectory mirrors how manual saves already work, so no special cases are needed. The AI reinitalization on load follows the same pattern already used when a character is first created, keeping the codebase consistent.

---
