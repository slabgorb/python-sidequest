# 57-33

## Problem

Problem: The game's UI panels (party status, character details, inventory, map) were disconnected from the game's live data — they showed nothing, or stale placeholders, even when the game knew exactly what was happening. Why it matters: Players couldn't glance at their party's health, check their inventory, or see where they were without the game actively narrating it to them. The interface felt dead.

---

## What Changed

Think of the game's memory as a shared whiteboard in the middle of the table. Before this change, the panels around the table (party list, character card, bag of items, map) weren't looking at the whiteboard — they were just sitting there blank. Now they're all watching it. The moment the game updates the whiteboard (a character takes damage, picks up an item, moves to a new location), every panel instantly reflects it. No refresh needed. No manual wiring. Just live, consistent information everywhere the player looks.

Four panels were wired up:
- **Party Panel** — shows every character in the group with their current HP
- **Character Sheet** — shows a single character's full details: health, status effects, and inventory
- **Inventory Panel** — lists everything a character is carrying
- **Map Overlay** — shows the current location name

---

## Why This Approach

Rather than each panel fetching its own data or making its own requests, they all read from one central "state mirror" — a single shared snapshot of the game world held in memory. This is the same pattern used by professional trading dashboards and real-time analytics tools: one authoritative source, many readers.

The practical benefit: when the game engine updates the state (combat result, item pickup, location change), all four panels update simultaneously with zero extra work. There's no risk of the party panel showing 8 HP while the character sheet shows 10 HP — they're reading the same source.

An `initialState` hook was also added so the panels can be pre-loaded with data for testing and demo purposes without needing a live game session running.

---
