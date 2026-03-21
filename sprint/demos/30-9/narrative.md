# 30-9

## Problem

Problem: Players had no visibility into whether the game's audio system was working efficiently — the "speculative pre-generation" feature (which predicts and pre-loads music before it's needed) was running silently in the background with no feedback. Why it matters: Without feedback, players and developers couldn't tell if pre-generation was helping, lagging, or broken — making it impossible to tune the experience or trust the system.

---

## What Changed

The audio status panel in the game's interface now shows a live **cache hit rate** — a simple percentage that tells you how often the system successfully predicted and pre-loaded audio before it was needed.

Think of it like a batting average for the music pre-loader. Before this change, the scoreboard was blank. Now, after every player command, the panel updates to show something like "Cache: 87% hit rate (14/16)" — so you can see at a glance whether the prediction engine is doing its job.

---

## Why This Approach

The pre-generation system (added in story 30-8) does speculative work in the background — it's making bets about what music will be needed next. Without a scoreboard, those bets are invisible.

Rather than building a separate debug screen or logging to a file, the team wired the metrics directly into the existing audio status widget that's already visible during play. This keeps the feedback lightweight (it's just a number update after each command), co-located with other audio info, and available without switching contexts. A dedicated `CacheSnapshot` data structure keeps the metrics clean and easy to extend later.

---
