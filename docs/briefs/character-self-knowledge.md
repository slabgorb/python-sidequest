# Product Brief: Character Self-Knowledge

**Author:** BA (Moist von Lipwig)
**Date:** 2026-03-25
**Status:** Discovery Complete — Ready for Architecture

## Problem Statement

Players create rich characters during character generation — backstory, abilities, mutations/magic, relationships, world knowledge — and then have no way to access that information during play. The result is gameplay amnesia: the player constantly asks "what do I know about X?" or "what can I do?" because the system told them once during creation and never again.

At a real table, the character sheet is in front of you. You know your abilities, your backstory, your connections. You don't ask the DM "am I a wizard?" — you look at your sheet. This game has no equivalent.

**Source:** Playtesting feedback. Player repeatedly found themselves saying "I review my knowledge about..." — essentially asking the system to replay information from chargen that should be permanently accessible.

## Core Insight

This is two problems wearing one trenchcoat:

**The reference problem:** Players can't look up their own character. No `/sheet`, no `/abilities`, no `/backstory`. The information exists in game state but isn't surfaced to the player.

**The narration problem:** The narrator doesn't proactively use character knowledge and abilities to shape what the player perceives. If your character has root-bonding mutations and you walk past a root network, the narrator should tell you that you sense something — without being asked. A DM would say "with your abilities, you'd notice..." automatically. The narrator should do the same.

The second problem is the bigger prize. Solving only the first means the player has to read their sheet and then tell the narrator what's relevant. Solving both means the character's identity is woven into every scene.

## Requirements

### R1: Character Sheet Access

Players must be able to review their character's full profile during play.

**What "full profile" means:**
- **Identity:** Name, appearance, personality traits from chargen
- **Abilities:** Mutations, magic, skills, special capabilities — what makes this character mechanically different from a commoner
- **Backstory:** Origin, history, formative events established during creation
- **Relationships:** Known NPCs, faction affiliations, personal connections
- **World Knowledge:** What this character would know based on their background (a former Syndicate courier knows smuggling routes; a Greenfolk herbalist knows root biology)
- **Session History:** Accumulated events, discoveries, relationships formed during play

**Acceptance Criteria:**
- Player can access their full character profile with a simple command
- Information is organized and readable, not a raw data dump
- Profile updates as the character grows (new relationships, discoveries, level-ups)
- Accessible at any point during play without breaking narrative flow

### R2: Narrator Uses Character Knowledge Proactively

The narrator must account for the character's abilities, knowledge, and background when composing scenes — without the player asking.

**Examples:**
- Character has heightened senses → narrator describes sensory details others would miss
- Character has faction history → narrator notes recognition ("you recognize the insignia")
- Character has magical/mutant abilities → narrator describes how the environment interacts with those abilities
- Character has relevant backstory → narrator connects current events to the character's past

**Acceptance Criteria:**
- Narrator prompt composition includes character abilities and knowledge as active context
- Character-specific perceptions appear naturally in scene narration
- Players do not need to ask "would I know about X?" — the narrator volunteers it
- Different characters in the same scene receive different narration based on their profile

### R3: Ability Comprehension Through Narrative, Not Rules

Players must understand what their abilities do — but the genre rulebook stays behind the screen. Abilities are surfaced through narrative framing: how the character experiences their own capabilities, not mechanical documentation.

**The principle:** You know your abilities the way you know your own body. A telepath knows "I can feel the shape of someone's thoughts — pressure, not words" and "if I push too hard, I get nosebleeds." Not "Telepathy Rank 2: Sense emotions within 30ft, concentration required."

**How players learn boundaries:** By trying things and getting narrated feedback. The narrator enforces the rulebook through play consequences, not exposition. Push past your limits? You taste copper. Try something your ability doesn't cover? It just... doesn't work, and the narrator tells you what you feel instead.

**Concrete example from playtesting:** A player with mental abilities made their character cross their eyes to "focus on other people's thoughts." This was a *hack* — the player performed an in-character physical action to trick the narrator into describing how the telepathy works. The narrator responded with rich sensory detail because the player gave it something to work with. Without the trick: vague or no response. With it: the narrator described the ability in action.

**What this reveals:** The narrator *can* deliver ability-aware narration — it just doesn't do it unprompted. Players shouldn't need to bait the narrator into explaining their own abilities. The system should know that this character crosses his eyes to focus, and the narrator should reference that physical tell automatically: "The crowd's thoughts press in. You squint instinctively — the old habit — and the noise narrows to a single thread. The guard is afraid."

**Critical requirement:** When a player establishes a physical tell or personal ritual for using an ability during play, that becomes permanent character knowledge. The narrator uses it in future sessions without being prompted.

**Acceptance Criteria:**
- Abilities are described in the character's experiential voice, not mechanical terms
- The genre rulebook is never exposed to the player directly
- Players can ask "what can I do with X?" and get an in-character, narrative answer
- Ability limits are communicated through narrated consequences, not rule citations
- The narrator enforces mechanical boundaries through story, not system messages
- Ability descriptions match the genre's tone (mutant abilities feel bodily and visceral; low fantasy magic feels ancient and costly)

### R4: Knowledge Grows With Play

Character knowledge isn't static. What the character knows at session 5 is more than session 1. Discoveries, conversations, faction encounters — all of these expand what the character knows and what the narrator should account for.

**Acceptance Criteria:**
- Character knowledge state updates based on in-game discoveries
- NPC conversations that reveal information get added to character knowledge
- Explored locations, encountered factions, and witnessed events become known
- The narrator references accumulated knowledge, not just chargen knowledge

## SOUL.md Alignment

| Principle | How This Serves It |
|---|---|
| **Agency** | Players can't exercise meaningful agency if they don't know their own capabilities |
| **Diamonds and Coal** | Character-specific perception makes important things visible to the right characters |
| **Living World** | Characters have persistent identity and memory across sessions |
| **Tabletop First, Then Better** | Tabletop has character sheets; this is the digital equivalent, then better (narrator uses it automatically) |
| **Cost Scales with Drama** | Character-aware narration adds cost only where it changes what the player perceives |

## What This Is Not

- **Not a tutorial.** The player doesn't need the system to teach them how to play. They need access to information about their own character.
- **Not an inventory screen.** Inventory is a separate concern (and already addressed via client-side state mirror). This is about identity, ability, and knowledge.
- **Not a stat block.** The character sheet should feel like a living document, not a spreadsheet. Tone matches the genre.

## Relationship to Active World Pacing

These briefs are complementary. Active World Pacing makes the world do things; Character Self-Knowledge ensures the player can respond meaningfully because they understand who they are and what they can do. A player who doesn't know their abilities can't engage with world events. A world that doesn't account for character abilities can't deliver personalized hooks.

## Open Questions for Architecture

1. Where does character knowledge live in game state? Is the current character model sufficient or does it need a knowledge/perception layer?
2. How does the narrator prompt composition integrate character abilities? The existing `format_character_context()` and `format_hooks_context()` may already do part of this — what's missing?
3. How is "what this character would know" determined? Static from chargen? Inferred from backstory by the narrator? Explicit knowledge graph?
4. How does accumulated play knowledge get persisted and surfaced? Session history is already tracked — does it need a structured "discoveries" layer?
5. What's the client-side UX for the character sheet? Full page? Quick-reference panel? Context-sensitive (show relevant abilities based on current scene)?

## Next Step

Route to Architect for technical design. Consider pairing with Active World Pacing — they share narrator prompt composition as a design surface.
