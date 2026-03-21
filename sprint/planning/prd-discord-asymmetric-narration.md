---
stepsCompleted: ['step-01-init']
inputDocuments:
  - sprint/planning/prd-discord-multiplayer.md
workflowType: 'prd'
classification:
  projectType: discord_bot_integration
  domain: gaming
  complexity: medium
  projectContext: brownfield
---

# Product Requirements Document — Asymmetric Narration & Player Secrets in Discord

**Author:** Keith Avery
**Date:** 2026-03-21
**Status:** Stub — needs full discovery
**Companion to:** prd-discord-multiplayer.md (FR15-FR17, FR29)

## Problem Statement

The original Discord multiplayer PRD defines asymmetric narration: players with perception-altering statuses receive rewritten narration (FR17, FR29). But the *delivery mechanism* has a gap:

- **Voice channel:** Everyone hears the same narration. You can't whisper different things to different players in the same voice channel.
- **Text channel (shared):** Same problem — one channel, one message, everyone sees it.
- **DMs:** The original PRD routes narration through DMs (FR15), which does solve per-player content. But with voice as the primary interaction mode, players may not be watching their DMs.

Additionally, the original PRD only handles *outbound* asymmetry (DM → player). It doesn't address *inbound* asymmetry — players secretly communicating actions to the DM that other players can't see/hear.

## Core Questions

### Outbound Asymmetry (Different Narration Per Player)

1. **Voice channel narration is shared.** If the Narrator speaks aloud, everyone hears the same thing. How do we deliver per-player perception differences?
   - Option A: Narrator speaks the *shared* version aloud. Player-specific additions go to DMs as text.
   - Option B: Narrator speaks the *shared* version aloud. Player-specific additions go to DMs as *audio clips* (private voice messages).
   - Option C: Per-player voice channels (one per player + a shared channel). Overengineered?
   - Option D: Shared voice for narration, perception-specific content delivered as Discord ephemeral messages or thread DMs with notification pings.

2. **How does the player know to check their DM?** If the Narrator says something aloud and one player gets extra info in their DM, do they get a notification? A ping? A sound effect? The "invisible" part of asymmetric info depends on other players not knowing a DM was sent — but the *receiving* player needs to know to look.

### Inbound Asymmetry (Player Secrets to the DM)

3. **Voice input is public.** If voice is the primary input, how does a player secretly tell the DM something?
   - Option A: DM the bot via text (alt-tab and type — "passing a note to the DM")
   - Option B: Whisper keyword — player says "secret:" prefix, bot doesn't echo transcript
   - Option C: Mute in voice, type in DM, unmute
   - Option D: Dedicated "whisper" text channel per player

4. **Is inbound asymmetry even needed for MVP?** The current play group isn't adversarial. But perception checks, secret knowledge discovery, and NPC private conversations all benefit from it.

### Perception Checks Specifically

5. **Current implementation:** `sidequest/discord/perception.py` exists — what does it do today? Does it already filter narration per-player in DMs?

6. **With voice narration:** A perception check result (e.g., "You notice the trap" vs. "You don't notice anything unusual") can't be split across a shared voice channel. The shared narration must be neutral ("You examine the door."), with per-player results delivered privately.

## Proposed Architecture (Sketch)

```
Narrator produces "true" narration
    │
    ├─→ Shared version (safe for all) ──→ Voice Channel (spoken aloud)
    │                                  ──→ Text Channel (with images)
    │
    └─→ Per-player deltas ──→ Individual DMs (text or audio clip)
         │
         ├─ Player A: "You notice the trap." (high perception)
         ├─ Player B: (no additional info)
         └─ Player C: "The symbols look familiar to you." (arcane knowledge)
```

**Inbound secrets:**
```
Player DMs bot: "I secretly pocket the gem"
    │
    └─→ Orchestrator processes as private action
         │
         └─→ Narration omits the gem theft from shared version
              Other players' narration: normal scene description
              Thieving player's DM: "The gem disappears into your pouch"
```

## Dependencies

- Voice Interaction PRD (companion) — defines voice as primary input mode
- Discord Multiplayer PRD — FR15-17 (DM delivery), FR29 (perception rewriter)
- Existing `perception.py` — needs audit for current capability

## Next Steps

- [ ] Audit `perception.py` and current DM delivery implementation
- [ ] Decide on outbound asymmetry delivery (DM text vs. audio clip vs. per-player channel)
- [ ] Decide on inbound secret mechanism for voice-primary mode
- [ ] Full PRD discovery pass
