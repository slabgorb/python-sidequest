# 18-17

## Problem

**Problem:** The audio controls panel in the game client — sliders for music, sound effects, and voice — were visually present but disconnected from the actual audio playback engine. Moving a slider did nothing. **Why it matters:** Players sitting at a table with different sound preferences (one person's voice narration too loud, another's sound effects too quiet) had no way to adjust their experience in real-time. A UI that looks interactive but does nothing erodes trust in the product.

---

## What Changed

Think of it like a TV remote that was previously just a prop on a movie set — it looked real, but pressing buttons did nothing. This story connected the remote to the actual TV.

The audio panel (the bar at the bottom of the game screen showing "Now Playing" plus sliders for Music, SFX, and Voice) is now live-wired to the audio engine. When you drag the Music slider to 30%, the music actually ducks to 30%. When you hit the mute button on Voice, narration actually goes silent. And when you refresh the page or reconnect, your saved settings are automatically restored from your browser's local storage — you don't have to re-tune every session.

The clever bit: this was almost entirely done already. Story 18-16 (audio mixer integration) had wired everything up while building the mixer itself. This story confirmed the wiring was complete and the 50 automated tests covering the behavior were all green.

---

## Why This Approach

The audio controls are a React component (`AudioStatus`) that receives its current values and change callbacks from the parent layout. That parent calls `useAudio()` — a hook that wraps the actual audio engine — and passes the engine's `setVolume` and `mute/unmute` functions down as callbacks.

This "props-down, events-up" pattern means the slider never knows it's talking to a Web Audio API node — it just calls a function. That separation makes the component easy to test in isolation (you mock the callbacks) and easy to swap out the audio engine later without touching the UI. The 50-test suite validates every slider interaction, mute toggle, local-storage restore, and edge case like dragging a slider while muted.

The fact that 18-16 completed this wiring as a side effect is a signal the stories were scoped at the right granularity — no rework needed, just validation and close.

---
