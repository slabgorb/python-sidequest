# 57-10

## Problem

Problem: Players can't speak to the AI Narrator — they have to type every action, which breaks immersion and slows down the game. Why it matters: A tabletop RPG should feel alive and conversational. Requiring players to stop and type pulls them out of the story, especially for multiplayer sessions where one person typing creates dead air for everyone else.

---

## What Changed

Think of it like a walkie-talkie built into the game. Players now hold the **Space bar** to talk, release it to stop, and a small overlay pops up showing exactly what the AI heard — before anything is sent to the Narrator.

Here's the flow in plain steps:

1. **Hold Space** → a "Recording..." indicator appears
2. **Release Space** → the audio is processed locally ("Transcribing...")
3. **Preview overlay appears** → shows the words the AI heard, ready to edit
4. **Press Enter to confirm** (or Escape to throw it away)
5. The text goes to the Narrator exactly as shown

The player is always in control. If the AI mishears "I search the room" as "I search the rune," the player fixes it before it becomes part of the story.

---

## Why This Approach

Three reasons this was built the way it was:

**It stays local.** Audio never leaves the player's computer for transcription. This keeps the game fast (no round-trip to a cloud server) and avoids privacy concerns around recording gameplay audio.

**It doesn't get in the way.** The Space bar only activates voice when the player isn't typing in a text box. If someone is mid-sentence in the chat field, Space just types a space — no accidental recordings.

**Review before you commit.** Voice recognition isn't perfect. The edit-before-confirm step means a misheard word never corrupts the story. Players feel safe using voice because they always have a second look.

---
