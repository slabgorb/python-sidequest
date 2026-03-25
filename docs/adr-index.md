# Architecture Decision Records

## Core Architecture

| ADR | Status | Summary |
|-----|--------|---------|
| [Claude CLI Only](adr-claude-cli-only.md) | Accepted | All LLM calls via `claude -p` subprocess, no Anthropic SDK |
| [SOUL Principles](adr-soul-principles.md) | Accepted | SOUL.md parsed and injected into every agent prompt |
| [Genre Pack Architecture](adr-genre-pack-architecture.md) | Accepted | Swappable YAML directories configure all game systems |
| [Lazy Genre Binding](adr-lazy-genre-binding.md) | Accepted | Server starts genre-agnostic; genre is runtime context, not construction dependency |
| [Background-First Pipeline](adr-background-first-pipeline.md) | Accepted | Only text response is critical path; everything else backgrounds |
| [Graceful Degradation](adr-graceful-degradation.md) | Accepted | Fallback chains across all subsystems (daemon→subprocess→null, etc.) |
| [Unified Character Model](adr-unified-character-model.md) | Accepted | Narrative identity + mechanical stats in one Pydantic model |

## Prompt Engineering

| ADR | Status | Summary |
|-----|--------|---------|
| [Three-Tier Rule Taxonomy](adr-three-tier-prompt-taxonomy.md) | Accepted | Critical/Firm/Coherence rules with genre pack overrides |
| [Attention-Aware Prompt Zones](adr-attention-aware-prompt-zones.md) | Accepted | EARLY/VALLEY/LATE zones position content by attention priority |
| [RAG Lore Retrieval](adr-rag-lore-retrieval.md) | Accepted | Embedding-based retrieval with static fallback replaces full lore injection |

## Agent System

| ADR | Status | Summary |
|-----|--------|---------|
| [Intent-Based Agent Routing](adr-intent-based-agent-routing.md) | Accepted | LLM classifier routes player input to specialist agents |
| [World State JSON Patches](adr-world-state-json-patches.md) | Accepted | Agents emit patches, not full state replacements |
| [Music Director Agent](adr-music-director-agent.md) | Accepted | LLM selects music by narrative mood, not heuristics |
| [Agent Session Management](adr-agent-session-management.md) | Accepted | Persistent Claude sessions with stale recovery |
| [Inter-Agent Channel](adr-inter-agent-channel.md) | Accepted | File-based JSON message bus for agent communication |
| [Pacing Detection](adr-pacing-detection.md) | Accepted | Quiet turn counting + trope-aware escalation hint injection |

## Game Systems

| ADR | Status | Summary |
|-----|--------|---------|
| [Diamonds and Coal](adr-diamonds-and-coal.md) | Accepted | `narrative_weight` scales detail across all output systems |
| [Character Builder State Machine](adr-character-builder-state-machine.md) | Accepted | Genre-driven scene-based creation with narrative hooks |
| [Three-Mode Character Creation](adr-three-mode-chargen.md) | Accepted | Menu-driven, guided conversation, and freeform creation — all produce the same Character model |
| [Cinematic Chase Engine](adr-cinematic-chase-engine.md) | Accepted | Beat-based chases with Lead variable, multi-actor crews, rig-as-participant, cinematic narration |
| [Trope Engine](adr-trope-engine.md) | Accepted | Genre-defined narrative pacing via trope lifecycle |
| [Cartography Discovery](adr-cartography-discovery.md) | Accepted | Graph-based world topology with origin-seeded fog of war |
| [NPC Disposition System](adr-npc-disposition-system.md) | Accepted | Numeric disposition → qualitative attitude derivation |
| [Progression System](adr-progression-system.md) | Accepted | Four tracks: milestones, affinities, item evolution, wealth |
| [WorldBuilder Maturity](adr-world-builder-maturity.md) | Accepted | Campaign maturity states for in medias res starts |
| [Session Persistence](adr-session-persistence.md) | Accepted | JSONL narrative log + JSON state, "Previously On..." recap |
| [Reactive State Messaging](adr-reactive-state-messaging.md) | Accepted | GameState emits typed events via on_message callback |

## Media Pipeline

| ADR | Status | Summary |
|-----|--------|---------|
| [Renderer Daemon](adr-renderer-daemon.md) | Accepted | Persistent daemon with Unix socket and multi-model pool |
| [Flux Worker](adr-3-5-flux-worker.md) | Accepted | Flux schnell for text overlays, dev for scene art and cartography. SDXL removed. |
| [Scene Interpreter](adr-scene-interpreter.md) | Accepted | Pattern-matching narrative text to structured stage cues |
| [Pre-Generated Audio](adr-pre-generated-audio.md) | Accepted | ACE-Step at build time, library playback at runtime |
| [Thematic Audio Variations](adr-thematic-audio-variations.md) | Accepted | Theme families with mood-intensity variation selection |
| [Kokoro TTS](adr-kokoro-tts.md) | Accepted | Kokoro (primary, 54 voices, streaming) + Piper (fallback). Replaces XTTS. |
| [~~Voice Pipeline Dual Engine~~](adr-voice-pipeline-dual-engine.md) | Superseded | Piper + XTTS routing — superseded by Kokoro TTS |

## Frontend

| ADR | Status | Summary |
|-----|--------|---------|
| [React Web Client](adr-react-web-client.md) | Accepted | React + TypeScript + Vite, local Whisper STT, WebRTC voice, genre CSS theming |
| [Client-Side State Mirror](adr-client-state-mirror.md) | Accepted | Server piggybacks state on messages; slash commands resolve from local cache, zero round-trip |
| [~~Illustrated Book TUI~~](adr-illustrated-book-tui.md) | Superseded | Concept lives on in React NarrativeView; Textual TUI removed |
| [~~Discord Multiplayer~~](adr-discord-multiplayer.md) | Superseded | Core multiplayer logic wired into WebSocket server; Discord transport removed |
| [~~Custom Game Client~~](adr-custom-game-client.md) | Superseded | PySide6 plan replaced by React web client |

## Multiplayer

| ADR | Status | Summary |
|-----|--------|---------|
| [Guest NPC Players](adr-guest-npc-players.md) | Proposed | Guest players control consequential NPCs via inverted PerceptionRewriter |

## Scenario System

| ADR | Status | Summary |
|-----|--------|---------|
| [Scenario Packs](adr-scenario-packs.md) | Proposed | Hidden-role scenario engine — assignment matrices, clue DAGs, NPC depth layers, cumulative memory |

## Engineering Process

| ADR | Status | Summary |
|-----|--------|---------|
| [TDD & Enforcement Tests](adr-tdd-enforcement-tests.md) | Accepted | RED-GREEN workflow with codebase-scanning convention tests |
