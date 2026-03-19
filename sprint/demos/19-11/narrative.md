# 19-11

## Problem

**Problem:** When a player talked to an NPC (a non-player character like a shopkeeper or quest-giver), the AI powering that character was being handed the wrong information — it was receiving the player's own profile instead of the NPC's background, personality, and role. This meant NPCs couldn't stay in character, couldn't remember their own story, and couldn't respond in ways that felt authentic to who they were supposed to be.

**Why it matters:** NPCs are the heart of immersion. When the blacksmith forgets he's a blacksmith, the world falls apart. This bug caused NPCs to give generic, off-character responses, breaking the storytelling experience at the most human-facing layer of the game.

---

## What Changed

Think of it like a phone operator who was accidentally patching calls to the wrong desk. Before this fix, when a player said "I want to speak to the innkeeper," the system handed the innkeeper's phone to the player — so the innkeeper was answering using the player's notes, not their own.

Now, three things work together:

1. **The router reads the room.** When a player types something like "talk to Mira the herbalist," the system now extracts *who* they're talking to (name: Mira, role: herbalist).
2. **The orchestrator looks up the right file.** It finds Mira's actual NPC record — her backstory, her personality, her current mood — and passes that to the NPC agent.
3. **Smart fallback.** If the player's intent is vague and no specific NPC is identified, the system gracefully falls back to the full game world context rather than crashing or guessing.

---

## Why This Approach

The system already had all the right information — NPC profiles were fully defined and stored. The bug wasn't missing data; it was a wiring problem. The fix was surgical: add one extraction step (who are we talking to?) and one lookup step (here's their file), rather than redesigning how NPCs work.

This approach is low-risk because it doesn't change how NPCs are defined or stored — it only changes how that information gets delivered at conversation time. The fallback behavior means edge cases degrade gracefully instead of breaking.

---
