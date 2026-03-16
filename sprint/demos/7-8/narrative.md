# 7-8

## Problem

Problem: The game's UI panels showed stale information until the player manually triggered a refresh — character stats, quest logs, and combat status all required a "poke" to update. Why it matters: Players were making decisions based on outdated information, breaking immersion and trust in the interface. A dungeon master that tells you your health is fine right after you were hit by a dragon is not a great dungeon master.

---

## What Changed

Think of the old UI like a whiteboard that only gets erased and redrawn when someone walks up and physically updates it. You had to ask "hey, is this still right?"

Now the whiteboard updates itself the moment anything changes. When a character gets hurt, the party status panel immediately shows the new health. When a quest is completed, the quest log updates on its own. When combat starts or ends, the combat display responds right away — no asking, no waiting.

Under the hood, the game's state now "shouts" a message whenever something important changes. The panels are always listening, and when they hear their message, they redraw themselves.

---

## Why This Approach

The team used a messaging system built into Textual (the UI framework powering the game's interface). Instead of panels constantly checking "did anything change?" every fraction of a second — which wastes computing power and causes lag — the state now sends a targeted notification only when it actually changes.

It's the difference between a smoke alarm (waits for something to happen, then acts) versus a person standing in the kitchen poking their head in every 5 seconds asking "is anything on fire?" The alarm approach is faster, quieter, and far more efficient.

---
