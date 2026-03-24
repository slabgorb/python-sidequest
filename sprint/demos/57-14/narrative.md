# 57-14

## Problem

Problem: Players had no way to create a character in the web client — the game couldn't start. Why it matters: Character creation is the front door to every session. Without it, new players hit a blank screen and the game never begins.

---

## What Changed

We built the screen that guides a new player through creating their character — step by step, like a conversation. The game server sends a series of prompts ("What is your name?" / "Choose your path: Warrior or Mage?"), and the new screen handles each one appropriately: multiple-choice buttons for picking from a list, a text box for typing a name or backstory, and a progress indicator ("2 of 5") so players always know how far along they are. As the player makes choices, a live preview panel updates to show their character taking shape. When the final step completes, the screen hands off cleanly to the main game view.

---

## Why This Approach

The server already knew how to run character creation — it just needed the client to listen and respond. Rather than building a separate flow with its own state, the new component plugs directly into the existing WebSocket message stream. It watches for character creation messages, displays the latest scene, and sends responses back through the same channel everything else uses. This keeps the client thin and the server authoritative, which means the same logic works whether you're playing in the browser or eventually on Discord or mobile.

---
