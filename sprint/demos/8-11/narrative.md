# 8-11

## Problem

Problem: Players going through character creation had no sense of how far along they were, and if they made a wrong choice, they were stuck with it — there was no way to go back. Why it matters: First impressions are everything in a game. A confusing or frustrating character creation experience causes players to quit before the adventure even begins.

---

## What Changed

Think of character creation like filling out a wizard form with multiple steps. Before this update:
- You couldn't see how many steps were left
- If you picked the wrong option, you had to start over from scratch
- After finishing character creation, the game would crash immediately

Now:
- A small "Scene 2 of 5" label appears in the corner so you always know where you are
- A "Previous" button lets you go back and change your mind — and it correctly undoes all the effects of that choice
- The game no longer crashes after you finish creating your character
- Slow readers won't lose previous narration when moving between scenes

---

## Why This Approach

The back navigation required careful bookkeeping: the system had to remember not just *what* you chose, but *what kind* of choice it was (a menu pick vs. free-form text), so it could undo exactly the right thing. Rather than redesigning the whole flow, we added a lightweight tracking list alongside existing data — minimal risk, clean undo.

The crash fix was a one-line async correction, but it was blocking all gameplay. The progress indicator adds polish with zero gameplay risk. The narration preservation (replacing a screen-clear with a visual divider) is a small quality-of-life improvement that required no structural change.

---
