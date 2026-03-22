# 32-13

## Problem

Problem: Six bugs in the Elemental Harmony game world were silently degrading the player experience — characters spawned dead (0 HP), background music never played, the image generator tried to paint pictures of dialogue quotes, and stale images from old turns kept appearing. Why it matters: With a real game session scheduled for Sunday, these issues would have made the game feel broken and unprofessional in front of live players.

---

## What Changed

Six separate problems were found and fixed during an interactive Discord debug session:

1. **No background music** — The Elemental Harmony world had an empty audio configuration file (literally just `themes: []`). We filled it with 8 mood categories (exploration, combat, tension, teahouse, spirit, sorrow, rest, triumph) and 61 individual music tracks.

2. **AI described dialogue instead of scenes** — When the narrator said something like *"Left three days ago," the merchant murmured*, the image system would try to paint a picture of those words. Now it recognizes dialogue (quotes, speech verbs like "said," "replied," "shouted") and skips them — only painting actual visual scenes.

3. **Characters spawned with 0 HP** — New characters created without going through the full creation flow started with zero hit points. Fixed so the default is 10/10 HP, meaning characters start alive and ready to play.

4. **No delivery confirmation logs** — When an image was successfully posted to the Discord game channel, nothing was logged. Added a log line showing which tier of image was delivered, to which channel, and the filename.

5. **Wrong field name in Mutant Wasteland** — A visual style configuration file used an old field name (`style_prompt`) that no longer matched what the code expected (`positive_suffix`). Renamed to match.

6. **Image prompts too long for the AI model** — Image generation models like Stable Diffusion have a hard limit of 77 "tokens" (roughly words). Prompts were sometimes exceeding this limit, causing silent truncation. The prompt composer now budgets within the limit.

---

## Why This Approach

All six fixes were surgical — each change touched only the specific file or function responsible for that bug, with no broader refactoring. This minimizes risk days before a live game session.

The dialogue filter uses a regular expression with word boundaries, which means it catches "said" as a standalone word but won't incorrectly reject a subject like "crusade" or "unsaid." The audio YAML was populated by hand-crafting realistic track entries that match the Elemental Harmony world's aesthetic (Asian-inspired titles like "Jasmine Steam," "Ancestral Whispers").

The HP fix chose the simplest safe default (10) rather than wiring up the full genre-rules lookup — correct behavior for the character creation path already handles genre-specific HP; this just prevents dead-on-arrival defaults.

---
