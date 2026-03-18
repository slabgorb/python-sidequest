# 11-4

## Problem

**Problem:** The World State agent — SideQuest's "game memory" — could track where characters were, what they carried, and how much health they had, but it had no way to apply or remove condition effects like *blinded*, *poisoned*, or *charmed*. When a character got hit by a curse or shook off a spell, nothing recorded it. The AI simply had no slot to write that information down.

**Why it matters:** Status conditions are a core layer of storytelling and mechanical fairness in tabletop RPGs. If the AI can't track that Kael is *charmed by Lady Ashworth*, the Narrator will keep writing him as suspicious of her — breaking immersion and contradicting what just happened in the story.

---

## What Changed

Think of the game's memory as a filing cabinet with labeled drawers. Before this fix, the World State agent could update drawers labeled "location," "health," "inventory," and "quests" — but there was no drawer for *conditions*.

This fix added a `statuses` drawer to each character's folder. The World State agent can now send two types of instructions:

- **`statuses_add`** — "Kael is now *blinded* and *poisoned*."
- **`statuses_remove`** — "Remove *charmed by Lady Ashworth* from Kael."

Both operations are safe by design: adding a status that already exists does nothing (no duplicates), and removing one that isn't there also does nothing (no crashes). The agent's instruction manual (its system prompt) was also updated so it knows this drawer exists and how to use it.

---

## Why This Approach

The game state already had a flexible `character_updates` patch system for evolving relationship dynamics and emotional states. Rather than building a separate pathway for statuses, the team plugged the new `statuses_add` / `statuses_remove` operations directly into that existing channel.

This keeps the architecture consistent — one patch format covers all character evolution — and means all of the save/load, validation, and reactive-message plumbing already in place works for statuses without modification. The AI agent's prompt was the only other piece that needed updating; once it knows the vocabulary, it uses the infrastructure naturally.

---
