# Epic 19: Integration Wiring Catch-Up

## Overview

Connect 20+ built-but-disconnected subsystems to live entry points across the SideQuest application. An audit revealed that agents, formatters, NPC archetypes, Discord flows, prompt composers, and pipeline stages were fully implemented and tested but never wired into the running game loop. Each story bridges one subsystem with minimal new code, transforming dead code into live functionality.

**Priority:** P1
**Repo:** sidequest
**Stories:** 19 (47 points) — 9 done, 10 remaining

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **PRD: Discord Multiplayer** (`sprint/planning/prd-discord-multiplayer.md`) | FR-38 through FR-40 (session QoL); character creation flows referenced by 19-8 |
| **ADR: Background-First Pipeline** (`docs/adr-background-first-pipeline.md`) | Defines the `asyncio.create_task()` pattern for 19-18 |

## Background

### The Disconnection Problem

SideQuest's development followed a build-first approach — subsystems were implemented and tested in isolation across multiple epics (agents in Epic 1, genre packs in Epic 2, render pipeline in Epic 3, audio in Epic 8, Discord in Epic 9, voice/TTS in Epic 13). Each subsystem works independently, but many were never connected to the orchestrator's `handle_player_input()` loop or the Discord bot's event handlers.

### Current State

The orchestrator (`sidequest/orchestrator.py`) is the integration nexus. It receives player input, classifies intent via `IntentRouter`, dispatches to agents, and fires render/audio/voice/state pipelines. However:

- **Agent context is incomplete:** `_build_agent_context()` uses `format_character_context()` and `format_combat_context()` but falls through to raw `state.to_json()` for NPC routing (19-2, 19-11)
- **NPC registry is empty:** `instantiate_npcs_from_genre_pack()` exists but is never called at session start (19-6)
- **Prompt structure is flat:** Agent prompts concatenate genre extensions without rule taxonomy or self-check blocks (19-1)
- **Render/audio/voice block the critical path:** All three pipelines are awaited inline instead of backgrounded (19-18)
- **Discord character creation is orphaned:** `CharacterCreationDM` and `CharacterSelector` are fully built but never imported by `SidequestBot` (19-8)
- **Slash commands bypass intent routing:** Discord slash commands are registered via nextcord decorators but there's no `SlashCommandRouter` to intercept `/`-prefixed input before LLM classification (19-13)
- **Subject extraction is regex-based:** `SceneInterpreter` uses pattern matching for visual subjects instead of LLM-quality descriptions (19-14)
- **Agent prompts are injection-vulnerable:** Player input is interpolated directly into agent context without sanitization or delimiters (19-19)

### What's Already Done (9 stories)

19-3 (SceneCache), 19-4 (Discord slash commands registered), 19-5 (audio pipeline for Discord), 19-9 (dead code cleanup), 19-10 (agency rules in prompts), 19-12 (test logging isolation), 19-15 (NullRenderer UX), 19-16 (render tier labels), 19-17 (tier-specific prompt framing).

## Technical Architecture

### Component Map

```
┌─────────────────────────────────────────────────────────────┐
│                    Discord / CLI Input                       │
│  SidequestBot.on_message()  |  main.py game loop            │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────────┐
│              Orchestrator.handle_player_input()               │
│                                                              │
│  IntentRouter.classify(input, state) → IntentRoute           │
│  _route() applies genre config (threshold, overrides)        │
│  _build_agent_context(agent_name) → formatted context        │
│  ClaudeAgent.send(context) → narrative response              │
│                                                              │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐   │
│  │ Narrator  │ │ Combat   │ │   NPC    │ │ World State  │   │
│  │  Agent    │ │  Agent   │ │  Agent   │ │    Agent     │   │
│  └──────────┘ └──────────┘ └──────────┘ └──────────────┘   │
│                                                              │
│  Post-response pipelines (currently inline, 19-18 → bg):     │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐   │
│  │  Render  │ │  Audio   │ │  Voice   │ │ State Update │   │
│  │ Pipeline │ │ Pipeline │ │ Pipeline │ │   (already   │   │
│  │ (inline) │ │ (inline) │ │ (inline) │ │     bg)      │   │
│  └──────────┘ └──────────┘ └──────────┘ └──────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

### Data Flow: Player Action → Response

1. **Input:** Discord message or CLI input arrives
2. **Intent classification:** `IntentRouter.classify(input, state)` → `IntentRoute(intent, agents[], confidence, trigger_art)`
3. **Genre routing:** `_route()` applies threshold, disabled intents, agent overrides from genre pack
4. **Context build:** `_build_agent_context(agent_name)` formats `[GAME STATE]\n{role-specific}\n\n[PLAYER ACTION]\n{input}`
5. **Agent call:** `ClaudeAgent.send(context)` invokes `claude -p` subprocess → narrative text
6. **Post-response:** Render, audio, voice, state-update pipelines fire (inline today, background after 19-18)
7. **Output:** Response + media sent to Discord channel or CLI

### Key Interface Contracts

**IntentRoute** (`agents/intent_router.py`):
```python
IntentRoute(intent: Intent, agents: list[str], confidence: float,
            reasoning: str, trigger_art: bool)
# Intent enum: combat, dialogue, exploration, examine, inventory, world_query, meta
```

**Agent context format** — all agents expect:
```
[GAME STATE]
{role-specific formatted state via format_*_context()}

[PLAYER ACTION]
{raw player input}
```

**GenrePack → Orchestrator** — orchestrator reads: `prompts.*`, `lore`, `intent_routing` (threshold, disabled_intents, agent_overrides), `archetypes`, `visual_style`, `audio`, `theme`

### Wiring Status — Remaining Stories

| Story | Source (Built) | Target (Wire To) | Key Files |
|-------|---------------|-------------------|-----------|
| 19-1 | `prompts.yaml` rules, `compose_prompt()` | Rule taxonomy + self-check in agent prompts | `genre_packs/*/prompts.yaml`, all agent files |
| 19-2 | `format_*_context()` functions | `Orchestrator._build_agent_context()` | `orchestrator.py:613-628` |
| 19-6 | `instantiate_npcs_from_genre_pack()` | Session start in `main.py` | `main.py:325,142`, `npc.py:77-84` |
| 19-7 | Logging infrastructure | Cross-cutting: formatter, source labels | `main.py:87-97` |
| 19-8 | `CharacterCreationDM`, `CharacterSelector` | `SidequestBot` import + event routing | `discord/bot.py`, `discord/character_*.py` |
| 19-11 | `format_npc_context()` | `_build_agent_context("npc")` | `orchestrator.py:621-622`, `npc.py:96` |
| 19-13 | (new) `SlashCommandRouter` | Pre-route `/`-prefixed input before IntentRouter | `orchestrator.py:630`, `discord/bot.py` |
| 19-14 | `SceneInterpreter._extract_*_subject()` | LLM-based subject extraction | `scene_interpreter.py:108-158` |
| 19-18 | Inline render/audio/voice blocks | `asyncio.create_task()` background methods | `orchestrator.py:630-702` |
| 19-19 | Agent system prompts, `_build_agent_context()` | Input sanitization + XML delimiters | All agent files, `orchestrator.py:613-628` |

### Internal Story Dependencies

```
19-6 (NPC instantiation) ──→ 19-11 (NPC context routing)
19-2 (format context)    ──→ 19-11 (NPC context routing)
19-1 (rule taxonomy)     ──→ 19-19 (prompt injection hardening)
```

Stories 19-7, 19-8, 19-13, 19-14, 19-18 are independent.

## Cross-Epic Dependencies

**Depends on:**
- Epic 1 (Agents) — agent subprocess model, IntentRouter
- Epic 2 (Genre Packs) — genre pack schema, loader, models
- Epic 3 (Render Pipeline) — SceneInterpreter, RenderQueue, workers
- Epic 5 (Character Creation) — CharacterBuilder state machine
- Epic 8 (Audio Pipeline) — AudioMixer, AudioQueue, MusicDirector
- Epic 9 (Discord Bot) — SidequestBot, slash command registration
- Epic 13 (Voice/TTS) — VoiceRouter, SynthesisStream

**Depended on by:**
- Epic 14 (Discord Session QoL) — 19-8 enables per-player character creation for multiplayer
- Epic 16 (Trope Engine) — 19-1's rule taxonomy provides the prompt structure for trope injection
- Sunday game sessions — 19-18 (latency), 19-6 (NPCs), 19-8 (Discord character creation) are critical
- Future genre packs — 19-1 (rule taxonomy) and 19-19 (injection hardening) define the contract new packs must follow
