# 47-2

## Problem

**Problem:** Players had no way to privately communicate with the Narrator — everything typed was visible to the whole table. **Why it matters:** Tabletop RPGs live and die on player secrets. A rogue palming a gem, a character hiding their fear, a player asking the Narrator a rules question mid-scene — these moments need a private channel, or the magic breaks.

---

## What Changed

Think of the input bar at the bottom of the game screen like a chat box. Before this change, it had one field: type your action, hit Enter, done.

Now, pressing **Shift+Enter** slides open a second, smaller field beneath the main one — styled in italics with the hint *"Note to Narrator..."* This is your private whisper line. Type your secret, hit Enter (or just hit Enter normally from the main field), and both your action and your note travel together to the Narrator — but only the action appears at the table. Press **Escape** to dismiss the note field without sending anything.

When there's nothing in the note field, it's as if it was never opened — the system sends `null`, not a blank, so the Narrator's software never sees ghost messages.

---

## Why This Approach

The note field is hidden by default because most turns don't need it. Showing it all the time would add visual noise and slow players down. The keyboard shortcut (Shift+Enter) is discoverable — it follows the same pattern as every other app that expands a "more options" area — and Escape to dismiss is universal muscle memory.

Keeping the note as a single line (rather than a second big text box) signals to players: *this is a brief aside, not an essay.* The italic styling visually separates it from the main action so there's no confusion about which field is "public."

The note rides inside the same network message as the action, so the Narrator receives both in one atomic packet — no risk of the action arriving without its secret context.

---
