# 4-11

## Problem

**Problem:** The game's interface broke or became unusable when players ran it in smaller terminal windows. **Why it matters:** Players use all kinds of setups — laptops, split-screen terminals, remote SSH sessions — and a UI that only works at full-screen width locks out a significant portion of the player base before the game even starts.

---

## What Changed

Think of the game screen like a newspaper layout. Before this change, the paper tried to print all its columns no matter how narrow the page — everything got squished and unreadable. Now, as the window shrinks, less important sections quietly disappear while the story text and your command prompt always stay front and center.

The screen now has four "modes" based on how wide your terminal is:

| Width | What you see |
|-------|-------------|
| 120+ columns | Everything: story, party, quests, images |
| 80–119 columns | Story, party status, input — images hidden |
| 60–79 columns | Story and input — sidebars collapse |
| Under 60 columns | Story and input only — bare essentials |

Resizing your terminal window triggers an instant, smooth rearrangement. During combat, the action bar stays visible at every size — because you still need to fight even on a tiny screen.

---

## Why This Approach

Rather than writing custom rules for every possible screen size, the team defined four clean breakpoints. This is the same pattern used by modern web design ("responsive design") — it's proven, predictable, and easy to extend. Each panel is ranked by importance, so when space runs out, the least critical panels disappear first. The story narrative and player input are always protected — those are the two things you can never play without.

Hiding panels completely (rather than squishing them) means the layout never looks broken — it just looks intentionally simpler.

---
