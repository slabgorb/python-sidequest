# 19-32

## Problem

**Problem:** The AI Dungeon Master was sending geography information to its agents twice in every single prompt — once buried inside the world lore block, and again as a standalone section. **Why it matters:** Every agent prompt is a call to a paid AI model. Duplicate content means we're paying to send the same paragraph twice, every turn, for every agent. It also bloats the context window, which limits how much useful game state the AI can hold in memory at once.

---

## What Changed

Think of the AI's instructions like a briefing packet handed to each game agent before every turn. Someone had accidentally stapled the "Regional Map" page into the packet twice — once in the "World Background" section where it belonged, and again as a loose sheet at the back.

The fix removes the duplicate loose sheet. Geography still appears exactly once, in its proper place inside the World Background section. Nothing the player sees changes — the fix is entirely behind the scenes.

---

## Why This Approach

The simplest fix is always the right one for a 1-point bug. Geography was already included by the `format_lore_context()` function, which builds the full `[LORE]` block. A separate `[GEOGRAPHY]` injection added later was redundant — there was no scenario where you'd want geography outside of lore context. Removing the extra injection is a one-line change with no risk of behavioral regression.

---
