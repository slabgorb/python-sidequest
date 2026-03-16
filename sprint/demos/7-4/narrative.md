# 7-4

## Problem

Problem: When players fought monsters, the game's combat display froze — health bars, turn order, and status effects didn't update as the battle progressed. Why it matters: A combat system that doesn't show real-time feedback breaks player immersion instantly. If you can't see your party's health dropping or whose turn it is, the game feels broken — because it is.

---

## What Changed

Think of the combat screen like a scoreboard at a sports game. Before this change, the scoreboard was painted on the wall — it showed the starting lineup and never changed. After this change, it's a live digital board: health points tick down as characters take hits, status effects (like "poisoned" or "on fire") appear and disappear as they take effect, and the turn order rotates so players always know who acts next.

Under the hood, the combat AI now hands the game a structured "patch" — a small, validated note that says "the warrior took 12 damage, the goblin is now poisoned, and it's the rogue's turn." The game reads that note and immediately refreshes the screen. Every hit, heal, and condition change the AI narrates is now reflected visually in real time.

---

## Why This Approach

Rather than having the AI rewrite the entire game state every turn (slow, error-prone), the team chose a "patch" approach — the AI only reports *what changed*. This is safer because each patch is validated before it touches the game: HP can't go below zero or above the maximum, effects are checked for proper format, and unknown fields are rejected. It's like the difference between handing someone a new spreadsheet every minute versus sending them a sticky note that says "update row 3, column B to 47." The sticky note approach is faster, harder to mess up, and easier to audit.

---
