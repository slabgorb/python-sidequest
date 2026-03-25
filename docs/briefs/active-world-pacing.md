# Product Brief: Active World Pacing

**Author:** BA (Moist von Lipwig)
**Date:** 2026-03-25
**Status:** Discovery Complete — Ready for Architecture

## Problem Statement

The world feels like a walking simulator. Players wander, talk to NPCs, look at things, but nothing *happens* unless they push hard. The SOUL.md principle "Living World" states that NPCs act on their own goals and the world doesn't pause — but in practice, faction agendas and NPC goals exist as passive narrator context, not as visible on-screen events. The world breathes, but it doesn't *move*.

This is especially acute for early-game players who haven't formed relationships or goals. They have no threads to pull, and the world offers no threads *to* them.

**Source:** Playtesting feedback (mutant_wasteland, Flickering Reach). Player observed extended sessions of puttering — exploring, chatting with NPCs, unable to distinguish important from background or pick up narrative threads.

## Core Insight

This is not about "plot intrusion" or railroading. It is about the Living World principle actually functioning. The world should be visibly doing things — faction plans executing, NPC agendas colliding, consequences unfolding — and the player should walk into scenes that are already in progress. The hook doesn't chase the player. The world is simply alive, and the player is standing in the middle of it.

The DM analogy: A good DM doesn't wait for players to find the plot. They don't force it either. They make the world active enough that the player is constantly presented with situations that demand a response — even if that response is "I walk away."

**If the player pushes back, we listen.** Agency is inviolable. The world acts; the player chooses.

## Requirements

### R1: World Events Are Active, Not Latent

Faction agendas, NPC goals, and trope escalations must produce **visible on-screen events**, not just context the narrator can reference. The Dome Syndicate isn't "plotting" as flavor text — they're doing something the player can see, hear, or stumble into.

**Acceptance Criteria:**
- Active faction goals generate observable events in the game world
- Events occur independent of player action (the world moves on its own)
- The narrator presents these events as part of the scene, not as optional flavor

### R2: Scenes Arrive In Progress

When a player enters a location or a new scene begins, it should already be mid-action. Not "here is a place, what do you do?" but "here is a situation already unfolding."

**Acceptance Criteria:**
- Scene descriptions include ongoing activity driven by NPC/faction agendas
- Players enter situations, not settings
- The narrator composes scenes with active verbs and present-tense conflict, not static description

### R3: Engagement Gradient

World activity has natural proximity to the player. This is not escalation-as-punishment — it is the world being alive at varying distances.

| World Activity | Player Experience |
|---|---|
| Background events | "You hear shouting from the docks" |
| Nearby events | "A fight breaks out at the next table" |
| Direct events | "Someone shoves past you, running" |
| Involving events | "They drop something at your feet" |

**Acceptance Criteria:**
- The system can vary the proximity/intensity of world events
- Proximity increases when player engagement is low (more happens near them)
- Proximity decreases when player is self-directing (they don't need the push)
- Player can always disengage — Agency is never violated

### R4: Early-Game Density

New players (no established relationships, no self-generated goals) need denser world activity around them. As players develop their own threads, the world can ease back. This is a dial, not a switch.

**Acceptance Criteria:**
- System can assess player's narrative maturity (relationships, active goals, trope involvement)
- World event density inversely correlates with player-driven narrative activity
- Early sessions present immediate concrete situations, not open sandboxes
- Late-game players experience a world that responds more than it initiates

### R5: Randomized Scenario Entrances

Scenarios can define multiple opening situations. The system selects one, providing variety on replay. Same world, same factions, different opening situation.

**Acceptance Criteria:**
- Scenario packs can define multiple entrance conditions
- System selects entrance randomly or by criteria
- Different entrances lead to meaningfully different early-game experiences
- Supports the scenario pack concept (repeatable bottle episodes)

## SOUL.md Alignment

| Principle | How This Serves It |
|---|---|
| **Agency** | World acts, player chooses. Player can always walk away. |
| **Living World** | Makes it real — NPCs visibly execute their agendas on screen |
| **Cut the Dull Bits** | Every scene has something happening; no empty "what do you do?" moments |
| **Diamonds and Coal** | Active events signal what matters; background stays background |
| **Cost Scales with Drama** | Event density scales with need — early game is expensive, late game is cheap |

## What This Is Not

- **Not railroading.** The world acts; the player is never forced to respond in a specific way.
- **Not a tutorial.** Early-game density is richer world activity, not hand-holding or instructions.
- **Not random encounters.** Events are driven by faction agendas and trope state, not dice rolls.
- **Not a new game mode.** This is how the world should always work — the current passive mode is the bug.

## Open Questions for Architecture

1. Where does event generation live? Trope engine expansion? New pacing agent? Narrator prompt enhancement? Some combination?
2. How does "engagement detection" work mechanically? Turn count without trope advancement? Conversation analysis? Simpler heuristic?
3. How do world events get injected into the narrator's context? New game state fields? Event queue? Direct prompt injection?
4. What's the world YAML schema change to support "active agendas" vs current "descriptive context"?
5. How does the engagement gradient dial work across sessions / character progression?

## Next Step

Route to Architect for technical design.
