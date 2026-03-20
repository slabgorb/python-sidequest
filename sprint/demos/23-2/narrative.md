# 23-2

## Problem

**Problem:** When a player moved to a new location, the game's visual display updated before the location data had actually been saved — so the render engine read stale, outdated coordinates and showed the wrong room. **Why it matters:** Players were seeing mismatched descriptions (narrator says "you enter the barn" while the UI still shows "the inn"), and in some sessions the location got permanently stuck after a bad AI response. This broke immersion during live playtests and caused silent failures that were invisible to both players and developers.

---

## What Changed

Think of the game's "back office" as a set of workers who all spring into action the moment a player does something. Before this fix, two of those workers — the **Location Updater** and the **Screen Painter** — were racing each other to finish first. The Screen Painter kept winning and grabbing old information before the Location Updater had a chance to write the new one down.

The fix does three things:

1. **Makes the Screen Painter wait in line.** The Location Updater now always finishes before the Screen Painter is allowed to start.
2. **Adds a complaint form for garbled AI responses.** When the AI managing the world map sends back nonsense (broken formatting, HTML error pages, etc.), the system now logs exactly what it received instead of silently moving on.
3. **Adds a backup plan.** If the world map AI completely fails, the orchestrator scans the narrator's story text for location clues ("you step inside the barn") and uses that as a best-guess fallback rather than leaving the location frozen.

---

## Why This Approach

The root cause was that `asyncio.create_task()` — Python's way of running things "in the background at the same time" — was firing the renderer immediately alongside the state updater, with no guarantee of order. The simplest, safest fix was to `await` the state update first, then dispatch the renderer. This adds no meaningful latency (both steps are fast) but eliminates the entire class of "who finishes first" bugs.

The logging improvement follows a principle of "fail loud, not silent": a bad AI response should always leave a breadcrumb so engineers can diagnose it. The fallback location heuristic provides resilience — the game can keep running even when the world-state AI misbehaves, which matters because we're running real player sessions on Sunday.

---
