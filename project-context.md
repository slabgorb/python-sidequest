# Project Context — Sidequest

Critical rules and design decisions that AI agents must follow. These are durable — they survive across epics and sprints.

## Architecture Invariants

### Pre-resolve configuration before agent delivery
Agents receive fully resolved content, never raw settings. The orchestrator and prompt composer resolve genre packs, lore, audio config, and character data into ready-to-use context *before* handing it to narrator/combat/NPC/world_state agents. Agents never select which genre pack to load, which lore to include, or which audio tracks to play — that's the orchestrator's job.

**Why:** When agents make configuration choices, their decisions are invisible to the player and to debugging. Config resolution is deterministic; agent output is not. Keep the deterministic parts deterministic.
