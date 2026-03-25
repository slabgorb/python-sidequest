# 57-29

## Problem

Problem: Players who want to speak their actions in the game had no way to do so — the microphone button existed but pressing it did nothing useful. Why it matters: Voice input is the most natural way to play a tabletop RPG, and without a working voice-to-action pipeline, players are stuck typing every command, which breaks immersion and slows down the game.

---

## What Changed

Think of it like a walkie-talkie that actually works now.

Before this story, all the individual radio parts existed (microphone, transmitter, receiver) but the wires between them hadn't been connected. Now they are.

Here's what happens when a player holds the Space bar:

1. **Mic goes "private"** — the player's live voice chat is muted so nobody hears them talking to the game while they record their action
2. **Recording starts** — their microphone captures what they say
3. **Space bar released** — mic chat unmutes instantly (they're back in the voice channel with their friends) while the recording is sent off to be transcribed
4. **Text preview appears** — a few seconds later, they see what the AI heard ("I search the room for traps")
5. **Confirm or discard** — they can approve it (which sends it as their game action) or throw it away

The input bar also now shows a small visual indicator while recording is active, so players always know when they're "on the mic."

Two safety nets were also added: if transcription takes longer than 30 seconds, the system gives up gracefully instead of hanging forever; and if the player releases the key before the microphone even finishes starting up, the recording is cleanly cancelled rather than creating a ghost recording in the background.

---

## Why This Approach

**Mute-first, unmute-immediately:** The voice chat mute happens the instant the key is pressed — before the microphone even starts recording. And unmute happens the instant the key is released — before transcription finishes. This keeps the player's voice channel experience smooth. They don't have to wait for the AI to process their speech before they can talk to their party again.

**Stable references for key listeners:** The keyboard listener is registered once and stays stable. Without this, every time the voice chat state changed, the listener would unregister and re-register itself, creating subtle bugs where a keypress might get missed during the gap. Using refs solves this cleanly.

**30-second timeout:** Transcription runs on local hardware, so it's fast — but hardware can hiccup. A hard 30-second ceiling means the UI never gets stuck in a "transcribing…" spinner with no escape.

**Cancel race protection:** There's a narrow window where a player could press and immediately release the Space bar before the browser finishes requesting microphone access. Without protection, this would leave a "zombie" recording running in the background. The cancellation flag closes that window.

---
