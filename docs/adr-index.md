# Architecture Decision Records

## Core Architecture

| ADR | Status | Summary |
|-----|--------|---------|
| [Claude CLI Only](adr-claude-cli-only.md) | Accepted | All LLM calls via `claude -p` subprocess, no Anthropic SDK |
| [SOUL Principles](adr-soul-principles.md) | Accepted | SOUL.md parsed and injected into every agent prompt |
| [Genre Pack Architecture](adr-genre-pack-architecture.md) | Accepted | Swappable YAML directories configure all game systems |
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
| [Flux Worker](adr-3-5-flux-worker.md) | Proposed | Flux schnell for text, dev for cartography |
| [Scene Interpreter](adr-scene-interpreter.md) | Accepted | Pattern-matching narrative text to structured stage cues |
| [Pre-Generated Audio](adr-pre-generated-audio.md) | Accepted | ACE-Step at build time, library playback at runtime |
| [Thematic Audio Variations](adr-thematic-audio-variations.md) | Accepted | Theme families with mood-intensity variation selection |
| [Voice Pipeline Dual Engine](adr-voice-pipeline-dual-engine.md) | Accepted | Piper (fast) + XTTS (quality) with per-character routing |

## Frontend

| ADR | Status | Summary |
|-----|--------|---------|
| [Illustrated Book TUI](adr-illustrated-book-tui.md) | Accepted | Inline images with narrative text, genre-themed responsive layout |
| [Discord Multiplayer](adr-discord-multiplayer.md) | Superseded | Core multiplayer logic (barrier-sync, perception rewriter) wired into WebSocket server. Discord transport removed; custom client planned. |
| [Custom Game Client](adr-custom-game-client.md) | Proposed | PySide6 + QWebEngineView Primer-inspired client, WebSocket server, walkie-talkie voice, silent asymmetry |

## Scenario System

| ADR | Status | Summary |
|-----|--------|---------|
| [Scenario Packs](adr-scenario-packs.md) | Proposed | Hidden-role scenario engine — assignment matrices, clue DAGs, NPC depth layers, cumulative memory, pacing via trope engine |

## Engineering Process

| ADR | Status | Summary |
|-----|--------|---------|
| [TDD & Enforcement Tests](adr-tdd-enforcement-tests.md) | Accepted | RED-GREEN workflow with codebase-scanning convention tests |
