# Turn Sequence Diagram

> How a single player action flows through the system — from keystroke to narration, art, music, and voice.

## Overview

A turn has three phases, each shown in its own diagram:

1. **[Intake & Routing](#1-intake--routing)** — receive, sanitize, batch (multiplayer), classify intent
2. **[Execute & Stream](#2-execute--stream)** — build context with RAG, call agent, stream response, validate continuity
3. **[Background Pipelines](#3-background-pipelines)** — state update, render, audio, voice, document detection (all parallel)

---

## 1. Intake & Routing

Player action arrives via WebSocket. In multiplayer, actions are batched by CollectWindow and gated by TurnManager before reaching the Orchestrator. Solo play skips straight through.

```mermaid
sequenceDiagram
    autonumber

    actor Player
    participant WS as GameServer<br/>(WebSocket)
    participant CW as CollectWindow<br/>(multiplayer only)
    participant TM as TurnManager<br/>(multiplayer only)
    participant Orch as Orchestrator
    participant IR as IntentRouter

    Player->>WS: WebSocket JSON<br/>{type: PLAYER_ACTION, action: "..."}
    WS->>WS: _dispatch() routes by message type

    alt Multiplayer (2+ players)
        WS->>CW: enqueue action (player_id)
        Note right of CW: Adaptive timer:<br/>solo = 0ms<br/>2–3 players = 3s<br/>4+ players = 5s
        CW-->>WS: broadcast PENDING_ACTIONS<br/>(UI: waiting for others)

        alt All players submitted OR timer expires
            CW->>TM: flush batched actions
            TM->>TM: barrier check<br/>(all players accounted)
            TM->>Orch: batched actions[]
        end
    else Solo play
        WS->>Orch: handle_player_input_streaming<br/>(action, player_id)
    end

    Orch->>Orch: _sanitize_player_input()<br/>(strip prompt injection)
    Orch->>Orch: playback_scheduler.on_player_input()<br/>(cancel speculative pre-gen)

    alt Slash command (/save, /map, etc.)
        Orch-->>WS: command result (short-circuit)
    else Speculative cache hit
        Orch-->>WS: cached response (short-circuit)
    else Normal action
        Orch->>IR: _route(player_input)
        Note right of IR: 1. Keyword match (combat terms)<br/>2. Active combat state check<br/>3. LLM classification fallback<br/>4. Confidence gate (≥ 0.4)
        IR-->>Orch: Intent + agent name<br/>(narrator / combat / npc / world_state)
    end

    Note over Player, IR: → continues in Execute & Stream
```

**Turn modes** affect how actions are collected. The narrator can inject `[TURN_MODE: X]` to switch:

| Mode | Behavior |
|------|----------|
| `FREE_PLAY` | Immediate processing, no batching |
| `STRUCTURED` | Blind simultaneous submissions (combat) |
| `CINEMATIC` | Narrator-paced scene transitions |

---

## 2. Execute & Stream

The Orchestrator builds a role-specific prompt using the 5-zone attention hierarchy, retrieves lore via RAG, and streams the agent's response chunk-by-chunk to the player. After the narrator responds, continuity validation catches drift.

```mermaid
sequenceDiagram
    autonumber

    participant Orch as Orchestrator
    participant PC as PromptComposer<br/>(5-zone builder)
    participant RAG as LoreRetriever<br/>(static or embedding)
    participant Agent as ClaudeAgent<br/>(narrator / combat / npc)
    participant CV as NarratorState<br/>Validator
    participant WS as GameServer
    actor Player

    Orch->>PC: _build_agent_context(role, state, player)

    Note right of PC: PRIMACY zone<br/>  active character sheet<br/>  narrative hooks<br/>  continuity corrections (prev turn)
    Note right of PC: EARLY zone<br/>  location, atmosphere<br/>  combat status, tropes<br/>  topology (regions/routes)
    Note right of PC: VALLEY zone<br/>  other PCs, wishes<br/>  lore fragments (from RAG ↓)
    Note right of PC: LATE zone<br/>  quest log<br/>  ability failure rules (Rule of Cool)
    Note right of PC: RECENCY zone<br/>  self-check reminder

    PC->>RAG: retrieve(player_input, location)
    Note right of RAG: Static impl: all fragments<br/>Embedding impl: sentence-transformer<br/>→ SQLite-vec similarity search<br/>Budget: ~200 tokens
    RAG-->>PC: lore fragments[]

    PC-->>Orch: assembled prompt (zone-ordered)

    alt quiet_turn_count ≥ threshold
        Orch->>Orch: inject pacing hints<br/>(trope-aware escalation)
    end

    Orch->>Agent: session.send_streaming(prompt)
    Note right of Agent: claude -p --output-format stream-json<br/>--resume {session_id}<br/>Model: sonnet | Timeout: 120s

    loop Streaming chunks
        Agent-->>Orch: text chunk
        Orch-->>WS: NARRATION_CHUNK
        WS-->>Player: chunk displayed in real-time
    end

    Agent-->>Orch: full response (accumulated)

    alt Agent was narrator
        Orch->>CV: validate(response, game_state)
        Note right of CV: Drift checks:<br/>• dead NPCs referenced alive<br/>• wrong location<br/>• inventory contradictions<br/>• wrong time of day
        CV-->>Orch: corrections[]<br/>→ stored for next turn's PRIMACY zone
    end

    Orch-->>WS: NARRATION_END

    Note over Orch, Player: → continues in Background Pipelines
```

**Per-agent context differences:**

| Agent | Context additions |
|-------|-------------------|
| Narrator | Full character + world + tropes + pacing hints |
| Combat | Character + banned spells enforcement + drama weight |
| NPC | Target NPC + merchant inventory (if applicable) + dialogue history |
| World State | Full game state + cartography for patch generation |

---

## 3. Background Pipelines

Five pipelines fire in parallel after the narrated response streams. None block the player — they update state, generate art, queue music, synthesize voice, and detect in-game documents. In multiplayer, a perception rewriter produces per-player narration variants afterward.

```mermaid
sequenceDiagram
    autonumber

    participant Orch as Orchestrator
    participant WSA as WorldState<br/>Agent
    participant GS as GameState
    participant SI as SceneInterpreter
    participant MD as MusicDirector
    participant VR as VoiceRouter<br/>(TTS)
    participant DD as Document<br/>Detector
    participant PR as Perception<br/>Rewriter
    participant WS as GameServer
    actor Player

    par 1 · State Update
        Orch->>WSA: _bg_state_update()<br/>(action + response → patch request)
        Note right of WSA: Returns WorldStatePatch:<br/>location, hp_changes,<br/>inventory_add/remove,<br/>npc_attitudes, quest_updates,<br/>atmosphere, combat, cartography
        WSA-->>Orch: WorldStatePatch (validated)

        Orch->>GS: apply_patch(delta)
        Note right of GS: Merge semantics:<br/>• HP: additive + clamped<br/>• Inventory: add/remove ops<br/>• NPCs: upsert by name<br/>• Quests: dict merge<br/>• Cartography: append regions/routes

        Orch->>GS: passive trope tick
        Note right of GS: Each ACTIVE trope:<br/>  progression += rate_per_turn<br/>  keyword accelerators/decelerators<br/>  escalation beat thresholds<br/>  fire achievements on status change

        Orch->>GS: event-driven trope activation
        Note right of GS: Scan (input + response)<br/>for trigger keywords →<br/>activate dormant tropes

        Orch->>GS: affinity tier-up check
        Orch->>GS: save(path, backup_dir)
        Note right of GS: state.json + backups/vN/<br/>+ narrative_log.jsonl (append)
        GS->>GS: _emit events<br/>(combat, stats, quests)

    and 2 · Render
        Orch->>SI: _bg_render()
        SI->>SI: should_generate()<br/>(beat filter — skip mundane)
        Note right of SI: Priority pattern match:<br/>1. Document → TEXT_OVERLAY<br/>2. Location change → LANDSCAPE<br/>3. Combat start → TACTICAL_SKETCH<br/>4. Character intro → PORTRAIT<br/>5. Magic/FX → SCENE_ILLUSTRATION<br/>6. Atmosphere → SCENE_ILLUSTRATION<br/>7. Fallback: visual noun extraction
        SI->>SI: distill()<br/>(strip mechanics, dialogue)
        SI-->>Orch: StageCue[] → render queue (Flux)

    and 3 · Audio
        Orch->>MD: _bg_audio()
        Note right of MD: MusicDirector (Claude subprocess):<br/>mood classification → track cue<br/><br/>Fallback: AudioInterpreter<br/>for SFX extraction
        MD-->>Orch: audio cues → AudioQueue<br/>(crossfade on mood change)

    and 4 · Voice
        Orch->>VR: _bg_voice()
        VR->>VR: speaker detection
        VR->>VR: digest processor<br/>(condense long narration)
        Note right of VR: TTS: Kokoro or Piper<br/>→ audio segments
        VR-->>Orch: voice audio →<br/>voice adapter
        Orch->>Orch: trigger speculative<br/>pre-gen for next turn

    and 5 · Document
        Orch->>DD: _bg_document()
        Note right of DD: Detect: "hands you a scroll",<br/>"terminal reads", quoted text<br/>→ extract title + body<br/>→ DocumentRenderer (template)
        DD-->>Orch: rendered document image
    end

    alt Multiplayer active
        Orch->>PR: rewrite(response, player_perceptions)
        Note right of PR: Per-character modifiers:<br/>blinded, deafened, charmed,<br/>dominated, invisible, frightened
        PR-->>Orch: dict[player_name → text]
        Orch-->>WS: per-player NARRATION (asymmetric)
    end

    WS-->>Player: CHARACTER_SHEET update
    WS-->>Player: INVENTORY update
    WS-->>Player: QUEST_LOG update
    WS-->>Player: MAP update (if cartography changed)
    WS-->>Player: rendered image (when ready)
    WS-->>Player: audio playback (when ready)
    WS-->>Player: voice playback (when ready)

    Note over Orch, Player: Turn complete. State saved. Awaiting next input.
```

---

## What's Wired vs. Not

| System | Status | Notes |
|--------|--------|-------|
| WebSocket server + dispatch | **Wired** | `server/app.py` handles all message types |
| Intent routing (keyword + LLM) | **Wired** | `agents/intent_router.py`, genre-configurable |
| 5-zone prompt composer | **Wired** | `prompt_composer.py`, attention-ordered sections |
| RAG lore retrieval (static) | **Wired** | `lore/static_retriever.py` — returns all fragments |
| RAG lore retrieval (embedding) | **Built** | `lore/embedding_retriever.py` — sentence-transformer + SQLite-vec, needs genre pack indexing |
| Streaming narration | **Wired** | `claude -p --output-format stream-json` |
| World state patching | **Wired** | `agents/world_state.py` → `GameState.apply_patch()` |
| Trope engine (passive + event) | **Wired** | Progression, escalation beats, achievements |
| Continuity validation | **Wired** | `agents/narrator_continuity.py` — corrections injected next turn |
| Scene interpreter → render | **Wired** | Beat filter + pattern matching → Flux queue |
| Music director | **Wired** | Claude subprocess, mood classification |
| Voice pipeline (TTS) | **Wired** | Kokoro/Piper, digest processor, voice adapter |
| Document detection | **Wired** | Template-based document rendering |
| Multiplayer barrier sync | **Wired** | `TurnManager` + `CollectWindow` |
| Perception rewriter | **Wired** | Per-player narration variants |
| Turn mode switching | **Wired** | FREE_PLAY / STRUCTURED / CINEMATIC |
| `on_message` event callbacks | **Partial** | Emitted by `apply_patch`, consumed by GM slash commands only — not yet wired to client UI |
| Speculative pre-generation | **Wired** | Cancelled on new input, cache lookup on match |
| Pacing detection + escalation | **Wired** | Quiet turn counter + trope-aware hints |
| File-based `Channel` (comms/) | **Built, unused** | `comms/channel.py` exists but not used in production turn loop |
| Auto-save + backup versioning | **Wired** | `state.json` + `backups/vN/` after every turn |

## Participant Reference

| Participant | File | Role |
|-------------|------|------|
| GameServer | `sidequest/server/app.py` | WebSocket dispatch, streaming relay |
| CollectWindow | `sidequest/server/collect_window.py` | Multiplayer action batching (adaptive timer) |
| TurnManager | `sidequest/game/turn_manager.py` | Multiplayer barrier sync |
| Orchestrator | `sidequest/orchestrator.py` | Central coordinator — routes, builds context, fires pipelines |
| IntentRouter | `sidequest/agents/intent_router.py` | Classifies input → agent (keyword + LLM) |
| PromptComposer | `sidequest/prompt_composer.py` | 5-zone attention-ordered prompt assembly |
| LoreRetriever | `sidequest/lore/retriever.py` | RAG interface (static or embedding impl) |
| ClaudeAgent | `sidequest/orchestrator.py` (ClaudeAgent class) | `claude -p` subprocess with persistent session |
| NarratorStateValidator | `sidequest/agents/narrator_continuity.py` | Drift detection (dead NPCs, wrong locations) |
| WorldState Agent | `sidequest/agents/world_state.py` | JSON patch generation for state deltas |
| GameState | `sidequest/game/state.py` | Pydantic model — apply_patch, save/load, trope state machine |
| SceneInterpreter | `sidequest/scene_interpreter.py` | Narrative → visual StageCues (beat filter + patterns) |
| MusicDirector | `sidequest/agents/music_director.py` | Claude subprocess for mood → audio cues |
| VoiceRouter | Voice pipeline | Speaker detection → TTS synthesis → voice adapter |
| DocumentDetector | Orchestrator `_bg_document()` | In-game document extraction → template render |
| PerceptionRewriter | `sidequest/agents/perception_rewriter.py` | Per-player narration variants (blinded, charmed, etc.) |
