---
name: Walkie-Talkie Voice Model
description: Push-to-talk voice input design for custom game client — hold key to talk to Narrator, release for group voice
type: project
---

Voice input for the custom game client uses the "Walkie-Talkie Model":

- **Hold key** → mic cut from group voice, routed to local Whisper STT, text sent to Narrator
- **Release key** → mic back on group voice channel, game stops listening
- Group voice channel is always-on casual chat; game never listens to it
- No utterance classifier — push-to-talk is the only input path to the game
- Silent asymmetry: with noise-cancelling headphones, brief silence is not a signal

**Why:** Push-to-talk is explicit, debuggable, and preserves information isolation. The utterance classifier was rejected because (1) it's hard to debug, (2) always-listening breaks asymmetric information since the system must process all player speech.

**How to apply:** V1 custom client uses push-to-talk exclusively. The utterance classifier is prior art in `sidequest/discord/` but not part of the new client architecture.
