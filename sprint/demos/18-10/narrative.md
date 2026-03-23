# 18-10

## Problem

**Problem:** When a new player joined the game, Sidequest immediately launched into scene narration — there was no moment to choose *how* they wanted to create their character. **Why it matters:** Different players want different levels of hand-holding. A returning player just wants to jump in (Quick Start). A first-timer wants a guided conversation. A creative writer wants blank-page freedom. Without a mode selection step, everyone got the same experience regardless of their preference, which made the game feel rigid and unwelcoming to new players.

---

## What Changed

Before this story, starting a game meant character creation just... happened. Now, the moment before the first scene, the game pauses and asks: *How do you want to create your character?*

Three options appear:
- **Quick Start** — The default. Sensible choices are made for you; you're in the action fast.
- **Guided** — A friendly back-and-forth conversation builds your character step by step.
- **Freeform** — A blank canvas. Describe yourself however you like.

Under the hood, the character builder now knows which mode was chosen, remembers it for the whole session, and can save and restore it. Guided and Freeform aren't fully built yet — they'll gracefully say so rather than crashing. That full experience is coming in the next round of stories.

---

## Why This Approach

The engineering team added the mode as a property on the character creation engine rather than a separate UI screen. This means:

1. **It's in the right place.** The mode lives with the character data, not in the display layer. Every downstream piece of the system (narrators, scene builders, serialization) can ask "what mode is this player in?" without any extra wiring.
2. **It's safe to ship early.** Quick Start works fully today. The "coming soon" modes tell the player honestly what's happening instead of breaking. This lets the team ship incrementally without waiting for the full feature.
3. **It's lockable.** Once a player picks a mode and starts, they can't accidentally change it mid-session. The mode is theirs for that character.

---
