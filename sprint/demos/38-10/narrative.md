# 38-10

## Problem

**Problem:** The AI narrator was silently producing no output during gameplay. **Why it matters:** Players were typing actions and getting nothing back — the game felt broken. The narrator, which drives all storytelling, was completely mute during streaming mode.

---

## What Changed

The narrator uses a special "streaming" mode to deliver narration word-by-word as it's generated, rather than waiting for the full response. That streaming mode calls the Claude command-line tool under the hood. 

Two things were broken:

1. **A required flag was missing.** The Claude CLI (version 2.1.81+) requires a `--verbose` flag when using streaming JSON mode. Without it, the CLI refuses to run and exits with an error — but that error was being silently swallowed.

2. **The code was reading the wrong part of the response.** The old code looked for a message format called `content_block_delta` — the format used by the direct API. The CLI actually sends responses wrapped in an `assistant` event with a `message.content` structure. The code was looking for data that was never there.

The fix adds `--verbose` to the CLI command and updates the event parser to read `assistant`-type events correctly, with a fallback to the `result` event when no streaming chunks arrive.

---

## Why This Approach

The Claude CLI and the Claude API speak slightly different dialects of the same streaming protocol. This project intentionally uses the CLI (not the API) because it runs on a subscription plan, not metered API credits. The cost of that choice is needing to track CLI-specific quirks like the `--verbose` requirement.

Parsing `assistant` events directly instead of `content_block_delta` is the correct approach for the CLI format — it's what the CLI actually emits. The result-event fallback ensures robustness: if for any reason the CLI skips the streaming events and goes straight to a final result, the narrator still delivers the response.

---
