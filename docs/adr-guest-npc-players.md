# ADR: Guest NPC Players — Asymmetric Roles via Inverted Perception Rewriter

**Status:** Proposed
**Date:** 2026-03-25 (retrospective — design documented, implementation planned)

## Context

Standard multiplayer has all players as protagonists — they share the world equally. But tabletop RPGs sometimes invite a guest to play a consequential NPC: the informant with partial knowledge, the rival with their own agenda, the traitor who knows the secret.

SideQuest already has the `PerceptionRewriter` for asymmetric narration — a blinded player gets different text than a sighted one. The guest NPC role inverts this: instead of filtering *what a player perceives*, it enriches *what an NPC knows* and restricts *what they can do*.

## Decision

**Guest players can control consequential NPCs with enriched asymmetric narration via an inverted PerceptionRewriter. The NPC guest receives narration from the NPC's perspective — partial truths, hidden motives, faction knowledge — while protagonist players see the NPC's visible behavior only.**

### How It Works

1. The narrator assigns a guest player to an NPC role (e.g., "the guild informant").
2. The PerceptionRewriter runs in *inverted mode* for that player: instead of filtering protagonist narration, it generates NPC-perspective narration.
3. The NPC guest sees what their character knows: faction allegiances, partial truths, hidden motives, their own agenda.
4. Protagonist players see only what the NPC says and does — not what they think or know.
5. The NPC guest types actions as that character. The NPC Agent incorporates their input alongside its own disposition system.

### Information Bubbles

Each NPC knows partial truths. Only the guilty party knows the full truth. Actions flow from perception, not puppet-mastering — the system tells the NPC guest what their character *believes*, and the guest decides what to do with that.

## Alternatives Considered

1. **Pure AI NPCs** (no guest control). Works fine for most NPCs, but misses the social deduction magic of a human playing the traitor.
2. **Full player-as-NPC** (guest has complete world knowledge). Rejected — breaks information isolation, the guest would metagame.
3. **Script-following NPC** (guest follows predetermined dialogue). Rejected — removes agency, no better than an AI NPC.

## Consequences

- PerceptionRewriter needs an "invert" mode that enriches rather than filters
- NPC disposition system must merge guest player input with AI disposition
- Narrator must handle mixed agency — some NPCs are AI-driven, some are guest-driven
- Scenario packs (ADR: Scenario Packs) can assign NPC roles to guest players
- Guest players see a different UI layout (NPC sheet instead of character sheet)
