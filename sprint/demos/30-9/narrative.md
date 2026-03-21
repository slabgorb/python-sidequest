# 30-9

## Problem

Problem: Players had no visibility into whether the game's voice and audio system was working efficiently behind the scenes. Why it matters: The game pre-generates audio during quiet moments so narration plays instantly when it's needed — but there was no way to know if that pre-generation was actually working, wasting compute, or falling behind. Without feedback, players and developers were flying blind.

---

## What Changed

Think of the audio system like a restaurant kitchen that prepares dishes in advance so your food arrives fast. Story 30-9 added a small scoreboard on the kitchen wall showing how often a pre-made dish was ready when the waiter asked for it.

In practice: a new "cache hit rate" now appears in the audio status display at the bottom of the game screen. It shows something like **Cache: 87% (14/16)** — meaning 14 out of the last 16 times the game needed audio, it was already prepared and waiting. No new infrastructure was built; the plumbing already existed. This story just connected the meter to the wall and turned it on.

---

## Why This Approach

The speculative pre-generation system (built in stories 30-1 through 30-8) was doing real work but reporting nothing. Rather than build a separate debug panel or logging system, the team wired the existing metrics directly into the existing audio status widget — one small data class (`CacheSnapshot`), one new display line in the mixer renderer, and one call after each player command to refresh the number.

This keeps the UI uncluttered: the cache line only appears when there's actual activity (it hides itself at 0/0), and the math is guarded so a fresh session never shows a divide-by-zero error. Eleven tests verify the display logic, the edge cases, and the wiring.

---
