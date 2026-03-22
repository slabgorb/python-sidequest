---
stepsCompleted: ['step-01-init', 'step-02-discovery']
inputDocuments:
  - sprint/planning/prd-discord-multiplayer.md
  - docs/architecture.md
workflowType: 'prd'
classification:
  projectType: discord_bot_integration
  domain: gaming
  complexity: high
  projectContext: brownfield
---

# Product Requirements Document — Voice Interaction

**Author:** Keith Avery
**Date:** 2026-03-21
**Status:** Draft — brainstorming phase
**Companion to:** prd-discord-multiplayer.md (extends Phase 2 audio)

## Executive Summary

SideQuest players currently interact with the AI Narrator via text messages in Discord DMs. Voice Interaction flips the primary input modality: players *talk* in a Discord voice channel, the bot transcribes their speech, routes it through the agent pipeline, and responds with voiced narration — all while posting images, maps, and mechanical info to the text channel.

**The insight:** Tabletop RPGs are spoken games. Text input is already a compromise. SOUL.md says "Tabletop First, Then Better" — voice input with AI narration output isn't a feature, it's closer to the real thing.

**The differentiator:** No existing Discord RPG bot does bidirectional voice. Avrae, RPBot, TupperBox — all text-only. A bot that *listens* to the voice channel and responds as a DM is genuinely novel.

**Target users:** Keith Avery + son + 2 friends. Sunday sessions. Cooperative, experienced players.

**Hardware:** M3 Max with 128GB RAM, already running Whisper large model locally (via Vibe). Proven latency: 1-10 seconds depending on utterance length.

**Key context:** This group already plays on Discord. They're upgrading from text input to voice input — same platform, same channel discipline. The transition is removing the typing step, not introducing a new platform. Players already have Discord voice etiquette (no talking over each other, natural turn-taking).

## The Experience

### What It Feels Like

You and your friends are in a Discord voice channel — where you already play. Instead of typing "I search the altar," you just say it. The Narrator says "Hmm, let me see..." (a quick thinking sound), then responds: "Your fingers trace the carved symbols along the altar's base. Behind the third rune, you feel a slight give..." Meanwhile, the text channel updates with your transcript, a scene illustration, and a perception check result.

The other players hear the narration too. One says, "While he's doing that, I'm watching the door." The Narrator acknowledges both. It feels like sitting around a table with a DM.

Between narrations, the players chat: "Oh man, that was a great picture." "Should we split up?" The Narrator listens but doesn't respond to table chatter — it waits for a natural lull, then addresses whatever was game-relevant.

### The Two-Channel Model

| Channel | Purpose | Analogy |
|---------|---------|---------|
| **Voice channel** | Conversation — player speech in, Narrator voice out | Talking at the table |
| **Text channel** | Visual display — images, maps, dice rolls, transcript echo, inventory, status, secret DMs | Looking down at the table |

Players never *need* to type. They can if they want to (text input remains supported), but voice is the primary interaction mode. The text channel is the "table surface" — you glance at it for visual information, but the game flows through voice. Players can also DM the bot for secret actions (passing a note to the DM).

### What Happens When Multiple People Talk

This group already plays on Discord and has natural turn-taking discipline. The bot matches that:

1. All voice streams are transcribed independently (per-user audio streams tagged by Discord user ID)
2. The bot uses a **debounce window**: after silence from all players for a few seconds, accumulated transcripts are batched and sent to the orchestrator
3. The LLM classifies each utterance into three tiers:
   - **Game action** ("I search the altar") → Narrator responds
   - **Meta-reaction** ("That was awesome!", "Great picture") → Logged as engagement signal, no verbal response
   - **Off-topic** ("Pass the chips") → Ignored
4. The Narrator responds to game actions, addressing players by character name
5. While the Narrator is speaking, other players' audio is still being captured — natural overlap

The Narrator can also address the group: "The door bursts open — a goblin war party. Thorin, you react first, your axe already in hand." No dice rolls are spoken aloud. Randomness happens behind the scenes; the Narrator presents results as story. This uses the existing barrier-sync mechanic from the multiplayer PRD, but triggered by voice instead of text.

## Technical Architecture

### The Pipeline

```
Discord Voice Channel
    │
    ├─ Player A audio stream ──→ [async] Whisper ──→ "I search the altar"
    ├─ Player B audio stream ──→ [async] Whisper ──→ "I watch the door"
    ├─ Player C audio stream ──→ [async] Whisper ──→ (silence — no transcript)
    │
    └─ All transcripts queue to Orchestrator
         │
         ├─→ Agent pipeline (narrator, combat, NPC, world_state)
         │     │
         │     ├─→ Text response ──→ TTS (Piper/XTTS) ──→ Voice Channel (spoken)
         │     ├─→ Images ──→ Text Channel (embedded)
         │     └─→ Mechanical output ──→ Text Channel (dice, status, inventory)
         │
         └─→ Per-player DMs still receive personal blocks (asymmetric info preserved)
```

### Key Components

#### 1. Voice Receive — Library Decision Required

**Current state:** The project uses **nextcord** (`SidequestBot(nextcord.Client)`) for Discord integration. The entire bot, slash commands, voice output adapter, and test suite are built on nextcord.

**The problem:** Voice *receive* (capturing audio from players) is not a standard feature in most discord.py forks. The options:

| Option | Pros | Cons |
|--------|------|------|
| **discord-ext-voice-recv** (extension) | Designed as a plug-in; may work with nextcord; `VoiceRecvClient` + `AudioSink` API | Experimental; nextcord compatibility unverified |
| **Pycord (py-cord)** | First-class `start_recording()` + sinks; most mature voice receive | Would require migrating from nextcord — significant effort |
| **Custom protocol handler** | Full control; no library dependency | Most engineering effort; must handle Opus decryption, RTP, per-user demux |
| **nextcord voice receive** | No migration needed | May not exist; needs investigation |

**Recommendation:** Investigate `discord-ext-voice-recv` compatibility with nextcord first (lowest risk). If incompatible, evaluate migration cost to pycord vs. custom implementation.

**Pycord's API (if we migrate or if extension works similarly):**
- `vc.start_recording(sink, callback)` captures audio from the voice channel
- `sink.audio_data` is a dict keyed by Discord user ID — speaker identification is free
- Supported sink formats: WAV, PCM, MP3, OGG
- Each user's audio stream is independent

**For continuous listening:** The recording API is batch-oriented (start/stop). For real-time streaming to Whisper, we need a custom sink that routes audio chunks as they arrive rather than accumulating to a file. The `AudioData.write(data)` method receives chunks — subclass to pipe them to Whisper.

#### 2. Speech-to-Text (Whisper, local)

Already validated on target hardware (M3 Max 128GB):
- Whisper large model running locally via Vibe
- Observed latency: 1-10 seconds scaling with utterance length
- Typical player utterance (1-2 sentences): 1-3 second transcription
- Long player speech (negotiation, planning): 5-10 seconds

**Options for optimization:**
- `faster-whisper` (CTranslate2 backend) — 4x faster than vanilla Whisper on Apple Silicon
- `whisper.cpp` — native C++ implementation optimized for Metal/Apple Silicon
- `mlx-whisper` — Apple's MLX framework, native Apple Silicon

**MVP:** Use whatever Whisper implementation is already running. Optimize later if latency is a problem.

#### 3. Voice Activity Detection (VAD)

How does the bot know a player has finished talking?

**MVP approach:** Silence detection with a threshold (1-1.5 seconds of silence = utterance complete). This is the standard approach in conversational AI and what most Discord voice bots use.

**Considerations:**
- Too short (< 0.5s): cuts off mid-thought pauses
- Too long (> 2s): adds unnecessary latency
- Configurable per-session: some groups talk faster than others

**Future:** WebRTC VAD (libwebrtc) can detect voice vs. silence at the frame level. More sophisticated than raw silence detection, but the simple approach should work for 4 players.

#### 4. Speaker → Character Mapping

Discord provides the user ID for each audio stream. The existing multiplayer PRD already defines player-to-character mapping (FR7, FR8). Voice interaction uses the same mapping:

```
Discord User ID → Player → Character
```

When a transcription completes, the system knows which character is speaking. The orchestrator receives: `{"character": "Thorin", "player": "Keith", "utterance": "I search the altar"}`.

#### 5. TTS Response (Existing Infrastructure)

Already built or in-progress:
- Piper TTS for narration
- XTTS v2 for zero-shot voice cloning (distinct NPC voices)
- AudioMixer with 3-channel ducking
- PlaybackScheduler for speculative pre-gen
- FR34-36 from the multiplayer PRD cover the output side

The voice interaction pipeline connects player speech *input* to this existing *output* infrastructure.

#### 6. Existing Infrastructure Audit (What's Already Built)

The codebase exploration revealed the output pipeline is far more complete than expected:

| Component | Status | Location |
|-----------|--------|----------|
| Discord bot (nextcord) | Built | `sidequest/discord/bot.py` |
| Voice channel auto-join | Built | `SidequestBot.on_ready()` |
| DiscordVoiceAdapter | Built | `sidequest/discord/voice_adapter.py` |
| TTS → Opus → Discord streaming | Built | `voice_adapter.stream_voice()` |
| Piper TTS engine | Built | `sidequest/voice/piper.py` |
| XTTS v2 (voice cloning) | Built | `sidequest/voice/xtts.py` |
| SynthesisStream (concurrent TTS) | Built | `sidequest/voice/stream.py` |
| VoiceRouter (narrative → presets) | Built | `sidequest/voice/router.py` |
| AudioMixer (3-channel, ducking) | Built | `sidequest/audio/mixer.py` |
| Music ducking during speech | Built | `voice_adapter.set_ducking()` |
| Crossfade between tracks | Built | `voice_adapter.crossfade()` |
| MusicDirector agent | Built | `sidequest/agents/music_director.py` |
| AudioInterpreter | Built | `sidequest/audio/interpreter.py` |
| Perception filter | Built | `sidequest/discord/perception.py` |
| Slash commands (14+) | Built | `sidequest/discord/commands/` |
| Character creation via DM | Built | `sidequest/discord/character_create.py` |
| Image delivery | Built | `sidequest/discord/image_delivery.py` |
| Orchestrator ↔ voice wiring | Built | `orchestrator.voice_adapter` property |
| Full test suite | Built | `tests/test_discord_*.py`, `tests/discord/` |

**What needs to be built (this PRD):**
- Voice *receive* (audio input from players)
- Whisper integration (STT)
- VAD / silence detection
- Transcript → orchestrator routing
- Transcript echo to text channel

The scope is narrower than it appears. This is an input adapter, not a new system.

#### 7. Async Processing ("Side-channel the STT")

Each player's audio stream gets its own async transcription task. The bot does not block:

- Player A starts talking → audio chunks begin flowing to Whisper task A
- Player B starts talking → audio chunks begin flowing to Whisper task B (concurrent)
- Whisper task A completes → transcript queued to orchestrator
- Bot continues receiving audio from all players during processing
- Orchestrator response → TTS → voice channel

No component waits for any other. The voice channel remains responsive at all times.

## Product Scope

### MVP — "Talk to the DM"

| Feature | Justification |
|---------|---------------|
| Bot joins voice channel and receives audio | Entry point for voice interaction |
| Per-player audio capture with per-user streams | Speaker identification (Discord user ID) |
| Self-hearing prevention (filter bot's own audio) | Prevent infinite transcription loop |
| Local mlx-whisper transcription (async) | STT on existing hardware; mlx-whisper for native Apple Silicon Metal GPU acceleration (faster-whisper is CPU-only on macOS) |
| Silence-based VAD (configurable threshold) | Detect end of utterance |
| Discord user → character mapping for voice | Route transcripts to correct character |
| Transcripts feed into existing agent pipeline | Reuse all existing game logic |
| LLM-based intent classification | Claude decides if speech is game-relevant vs. table chatter — no wake words |
| Narrator responds via TTS in voice channel | Bidirectional voice loop |
| Thinking sounds ("Hmm...", "Interesting...") | Immediate audio feedback while LLM processes; kills dead air naturally |
| Listening indicator in text channel | Visual feedback when bot detects player speaking (port from TUI 30-7) |
| Transcript echo in text channel | Show what the bot heard; player can correct via text within 10s |
| Images and mechanical output to text channel | Visual table surface |
| Text input remains supported alongside voice | Fallback, accessibility |
| Pipeline latency monitor | Per-stage timing log (VAD / STT / LLM / TTS) for debugging |

### Post-MVP — "The DM Reads the Room"

| Feature | Justification |
|---------|---------------|
| Narrator-initiated engagement | Track time-since-last-utterance per player; proactively address quiet players. Real use case: Keith has a quiet player who needs direct engagement |
| Emotion/sentiment analysis on audio | Lightweight classifier alongside Whisper; detect tone (nervous, excited, bored). Feed to Narrator for responsive narration — "your voice catches as you describe the prayer" |

### Future Enhancements

| Feature | Justification |
|---------|---------------|
| Streaming Whisper (chunk-by-chunk) | Reduce latency for longer utterances |
| Push-to-talk mode option | Alternative for noisy environments |
| Wake word ("Hey Narrator") | Distinguish game speech from table chatter |
| Per-player voice profiles | Improve transcription accuracy per speaker |
| Whisper language detection | Multilingual tables |
| Interrupt handling | Player cuts off Narrator mid-speech |

## User Journeys

### Journey V1: Normal Turn via Voice (Happy Path)

The party is in a dungeon. Keith says, "I want to check the door for traps." The bot captures his audio, transcribes it (2 seconds), routes to the orchestrator. The Narrator responds via voice: "You kneel beside the door and examine the frame..." (3 seconds to begin speaking). Total time from Keith finishing his sentence to hearing a response: ~5 seconds. Meanwhile, the text channel shows a trap-detection skill check result.

### Journey V2: Multiple Players Speak

Two players speak in quick succession. Player A: "I attack the goblin." Player B: "I cast shield on the fighter." Both utterances are transcribed concurrently. The Narrator addresses both: "Thorin's axe swings toward the goblin as Elara's shield spell shimmers into place around him..."

### Journey V3: Mixed Voice and Text

One player is in a noisy room and types their action in the text channel. The other three speak. The bot handles both input modes identically — text and transcribed speech both enter the same orchestrator queue.

### Journey V4: Table Chatter and Meta-Reactions

The Narrator just described a dramatic scene and the text channel showed an atmospheric illustration. Players react: "Oh man, that was cool!" "What a great picture!" "Should we go left or right?" "I think left, there was that thing the NPC said about the west corridor."

The bot transcribes all of this. The debounce window collects it during the chatter. When the table goes quiet for a few seconds, the batch goes to the LLM. The LLM classifies: the "cool" and "great picture" are meta-reactions (logged as engagement signal). The strategy discussion is player-to-player chatter. Nobody issued a game action yet. The Narrator stays quiet — or after a long pause, gently prompts: "The corridor stretches in both directions. What do you do?"

Then a player says "Okay, we go left." Game action. The Narrator responds.

**Decision (from brainstorm):** LLM-based three-tier classification. No wake words, no keywords. Claude decides what's game-relevant. Meta-reactions feed the engagement tracker without triggering a verbal response.

### Journey V5: Player Sends a Secret

A player wants to do something the others don't know about. They mute in the voice channel, open the bot's DM, and type: "While the others are searching the room, I hide the ruby in my pack." The bot processes this as a private action. The shared narration makes no mention of it. The player's DM gets confirmation: "The ruby disappears into your pack. No one notices."

This is "passing a note to the DM" — a fundamental tabletop mechanic, implemented via Discord's existing DM infrastructure.

## Latency Budget

| Stage | Expected Time | Notes |
|-------|--------------|-------|
| Player speaks | 2-5 seconds | Typical utterance |
| Debounce window | 3-5 seconds | Wait for table to settle |
| mlx-whisper transcription | 0.5-2 seconds | Short utterance on M3 Max with mlx-whisper (Metal GPU) |
| Thinking sound plays | ~0.5 seconds | "Hmm..." plays immediately while LLM processes |
| Agent pipeline (LLM) | 3-8 seconds | Claude processing (masked by thinking sound) |
| TTS generation | 1-3 seconds | Piper is fast; XTTS slower |
| **Total perceived** | **~5-12 seconds** | Player finishes → Narrator begins responding |

**Why this is acceptable:**
- The group already plays on Discord and accepts remote-play latency
- The thinking sound ("Hmm...", "Interesting...", "Let me think about that...") fills the gap between transcript completion and Narrator response, so the dead air is only the debounce + STT window
- Compare to a human DM: 3-10 seconds for simple responses, 10-20 seconds for complex scenes
- The speculative pre-gen from PlaybackScheduler (Epic 30) can reduce this further

## Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| Whisper misheard a player | Wrong action taken | Show transcript in text channel; player can correct via text |
| Table chatter floods transcription | Narrator confused | Start with "LLM decides relevance"; add wake word if needed |
| Multiple players talking over each other | Garbled transcription | Per-user streams handle this; Pycord separates by user ID |
| Latency too high for conversational feel | Frustrating pauses | Speculative pre-gen; optimize Whisper (faster-whisper); shorter narration |
| Background noise in player's environment | Bad transcription | Push-to-talk as fallback option |
| Whisper GPU contention with other models | Slower everything | Profile; schedule around TTS/image gen |
| Discord audio quality limitations | Poor transcription input | Discord sends 48kHz Opus; should be sufficient for Whisper |

## Dependencies

- **prd-discord-multiplayer.md** — Bot must be in a voice channel (Phase 2 audio output). Voice interaction extends this with input.
- **AudioMixer + TTS infrastructure** — Already built. Voice interaction is the input side of the same pipeline.
- **PlaybackScheduler (Epic 30)** — Speculative pre-gen reduces response latency. Not required for MVP but significantly improves experience.

## Open Questions

1. **~~Pycord vs. discord.py~~** → RESOLVED: Project uses **nextcord**. Need to investigate `discord-ext-voice-recv` compatibility with nextcord, or evaluate migration cost to pycord.

2. **Custom sink design:** Voice receive APIs are batch-oriented. For real-time streaming to Whisper, we need a custom sink that emits chunks as they arrive. How complex is this?

3. **Whisper model management:** Whisper large is already loaded in memory (via Vibe) for dictation. Can we share the model instance? Or do we need a separate Whisper process for the bot? If separate, does running two large models (Whisper + whatever else) fit in 80GB ML budget?

4. **Intent classification:** How does the Narrator distinguish "I attack the goblin" from "Hey Keith, pass the chips"? LLM-based classification? Keywords? Wake word? **Initial lean:** Let the LLM decide — Claude is good at this, and the orchestrator already interprets natural language input.

5. **Interrupts:** Can a player say "wait, stop" and interrupt the Narrator mid-speech? This is natural at a table but complex to implement (cancel TTS playback, re-route). The existing `SynthesisStream` has a `cancel()` method — foundation exists.

6. **Privacy/consent:** Bot shows as "in voice channel" which is standard Discord UX. Players consent by joining the channel. No additional consent mechanism needed for MVP.

7. **Asymmetric narration in voice mode:** Shared narration is spoken aloud (everyone hears). Per-player perception differences must be delivered privately (DM text or audio clip). See companion PRD: `prd-discord-asymmetric-narration.md`.

8. **Player secrets (inbound asymmetry):** Players can DM the bot text to communicate secretly. This is "passing a note to the DM." Voice is public, text DMs are private. See companion PRD.

## Research Sources

- [Pycord Voice Receive Guide](https://guide.pycord.dev/voice/receiving)
- [discord-ext-voice-recv](https://pypi.org/project/discord-ext-voice-recv/)
- [AssemblyAI: Discord Voice Bot Tutorial](https://www.assemblyai.com/blog/build-a-discord-voice-bot-to-add-chatgpt-to-your-voice-channel)
- [Voice Agent Latency Tuning](https://byondlabs.tech/blog/voice-agent-latency-the-sub-second-tuning-playbook)
- [Ultravox: Understanding Voice AI Latency](https://www.ultravox.ai/voice-ai/understanding-latency-in-voice-ai-systems)
- [Pycord Sinks API](https://docs.pycord.dev/en/v2.6.1/api/sinks.html)
- [discord.py Voice Receive RFC](https://github.com/Rapptz/discord.py/issues/1094)
