# 24-3

## Problem

**Problem:** Characters in Sidequest could not grow or change during a game session. When an AI agent tried to record that a character had gained experience, learned something new, or leveled up, those updates were simply ignored — nothing happened. **Why it matters:** Without this, the AI Dungeon Master has no way to track character development. Players who earn milestones, improve skills, or gain levels see no effect in the game world. For a Sunday playtest session with real players, this made progression feel completely broken.

---

## What Changed

Think of `apply_patch` as the game's message router — when an AI agent says "update the world," this function decides what to do with each instruction.

Before this fix, the router handled things like health changes, quest updates, and NPC behavior — but had no rule for "character grew." Those messages arrived and were silently discarded.

This fix added a new routing rule for progression updates. Now when an agent sends a message like "Aragorn's swordsmanship improved" or "Gandalf leveled up," the router knows exactly what to do:

- **Skill progress:** Adds experience toward a skill tier (`+10` increments add to whatever was there; a bare number sets it directly)
- **Milestone tracking:** Appends new achievements to a character's record — and ignores duplicates so the same milestone can't appear twice
- **Level-up:** Bumps the character's level and fully recalculates their hit points based on their class (Fighters gain more HP per level than Wizards, for example)

Bad data is handled gracefully — if a message is malformed or references a character that doesn't exist, the system silently skips it rather than crashing.

---

## Why This Approach

The existing `apply_patch` function already had a clear pattern for routing updates: check what kind of change it is, find the right character, apply the change, notify the UI. This fix follows that exact same pattern rather than inventing something new — consistency means any developer reading the code immediately understands how progression fits in.

The `+N` increment syntax (used for skill progress) was chosen because AI agents need to say "add 10 to swordsmanship" without knowing the current value. An absolute-set option was kept for cases where agents need precise control. The deduplication on milestones prevents the same achievement from being recorded multiple times across a long session.

Full HP on level-up (rather than rolling dice) was a deliberate simplicity choice for this story — it keeps the math predictable and avoids introducing randomness into the infrastructure layer.

---
