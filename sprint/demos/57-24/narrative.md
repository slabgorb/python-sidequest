# 57-24

## Problem

Problem: When the AI narrator revealed a key handout — a treasure map, a wanted poster, a mysterious letter — it appeared once in chat and was gone forever. Players who missed it or wanted to reference it later had no way to find it again. Why it matters: Handouts are story artifacts players are meant to study and return to. Losing them breaks immersion and forces players to scroll back through potentially hundreds of chat messages.

---

## What Changed

Think of it like a detective's evidence board that builds itself automatically.

Whenever the game delivers a special image marked as a "handout" — a letter, a map, a portrait — the client now quietly files it away in a personal journal. That journal lives in the browser's local storage, meaning it survives page refreshes, tab closes, and even computer restarts. The same image will never be filed twice, even if the server sends it more than once.

Players can browse their collected handouts two ways: type `/journal` in the chat to see a text list with dates, or open the Journal view for a visual gallery. In the gallery, clicking any thumbnail expands it to full screen. Pressing Escape or clicking the dark backdrop closes it.

---

## Why This Approach

The journal is built entirely on the client side — no server changes needed. The browser already has a built-in storage drawer (localStorage) that works like a sticky note that survives restarts. We put the journal there. This keeps the feature lightweight, fast, and independent of whether the game server is connected.

Images are identified by a unique fingerprint (`render_id`) so the same handout can never appear twice, even if network hiccups cause it to be delivered more than once. The gallery sorts newest-first so the most plot-relevant items are always at the top.

---
