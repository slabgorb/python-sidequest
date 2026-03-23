# PRD: Three-Mode Character Creation

*Serve the frozen, the curious, and the anarchists — and hook them all into the world.*

## Problem Statement

Character creation is currently menu-driven: genre packs define scenes with numbered choices, and the CharacterBuilder state machine walks the player through them. This works, but it's opaque — players don't know what they're going to end up with. Choosing "The Ironbound Pact" doesn't tell you whether you'll be a fighter or a caster. That's fun for players who enjoy surprise, but it freezes others and frustrates the ones who already have a character concept in mind.

Three distinct player types need three distinct experiences:

1. **The Frozen Player** — overwhelmed by blank-slate freedom. They want guardrails. "Just pick, we'll explain what you got." The current menu system serves them, but needs more transparency about what choices produce.

2. **The Tweaker** — wants guidance but with control. "Show me a starting point, let me adjust." A guided conversation where the system proposes and the player reacts.

3. **The Anarchist** — has a character concept and wants to play it. "I'm a one-armed alchemist who was exiled for poisoning a duke." They'll rip up the rulebook, but the game should weave their wild ideas back into the world's fabric.

All three modes must produce the same output: a Character with stats, abilities, hooks, personality, and — critically — **lore tie-ins**. No character should arrive in the world disconnected from it. The anarchist's one-armed alchemist needs to have poisoned a *specific* duke from a *specific* faction in *this* world.

### SOUL.md Alignment

> **Yes, And.** When a player introduces something into the world, canonize it. (Mode 3 is pure Yes, And.)

> **Rule of Cool.** Lean toward allowing creative flavor. Power grabs get the genie-wish treatment. (Mode 3 inventions get hooks, not refusals.)

> **Diamonds and Coal.** Detail signals importance. (Mode 1 explains which choices are diamonds.)

## Target User

Same as main PRD — Keith running sessions for family and friends. One player freezes on character creation. Others want creative control. The current one-size-fits-all approach serves the middle but not the extremes.

## Current Architecture

### What Exists

- **CharacterBuilder** (`sidequest/game/character_builder.py`) — state machine walking through `CharCreationScene` entries from genre packs. Handles both numbered choices and freeform text input per scene.
- **Genre pack scenes** (`genre_packs/*/char_creation/`) — YAML defining scenes with prompts, choices, and mechanical_effects per choice.
- **Hook extraction** — `_extract_hooks()` maps mechanical_effects keys to `HookType` enum values (ORIGIN, TRAIT, GOAL, etc.). Unknown keys default to TRAIT.
- **Hook refinement** — optional LLM pass (`HookRefiner`) synthesizes raw hooks into narrative-quality hooks via Claude subprocess.
- **Personality fragments** — collected per-scene, joined into `Character.personality` string during `build()`.
- **Freeform input** — `freeform_inputs` list captures raw text per scene when no numbered choice is made. Already supported by the state machine.

### What's Missing

- No mode selection at creation start
- No transparency about what menu choices produce mechanically
- No guided conversation mode (back-and-forth with the system)
- No freeform-to-lore connector (system that finds lore hooks for player inventions)
- No mechanical archetype preview ("this faction tends toward fighters")

## Design

### Mode Selection

At character creation start, before the first scene, the system asks:

```
How would you like to create your character?

1. Quick Start — Choose from options, we'll explain what you get
2. Guided — We'll work together, back and forth
3. Freeform — Tell us who you are, we'll find your place in the world
```

All three modes use the same `CharacterBuilder` state machine and produce the same `Character` output. The difference is how scenes are presented and how input is captured.

### Mode 1: Quick Start (Menu-Driven, Improved)

**Current system, plus transparency.**

Each scene's choices gain a `preview` field:

```yaml
# genre_packs/low_fantasy/char_creation/02_faction.yaml
scene: faction
prompt: "Three factions have sent envoys..."
choices:
  - text: "The Ironbound Pact — warriors who speak with steel"
    preview: "Melee-focused. High Strength and Constitution. Abilities: Shield Wall, Forge Strike."
    mechanical_effects:
      class_hint: warrior
      personality_trait: disciplined
  - text: "The Thornweave Circle — scholars of root and rune"
    preview: "Magic-focused. High Wisdom and Intelligence. Abilities: Verdant Ward, Root Snare."
    mechanical_effects:
      class_hint: caster
      personality_trait: curious
```

The `preview` is shown when the player hovers or requests more info. It doesn't replace the atmospheric text — it supplements it for players who want to know what they're choosing.

**Implementation:**
- Add optional `preview: str` field to `CharCreationScene` choice model
- Client displays preview on request (tooltip, expandable section, or "?" option)
- No changes to CharacterBuilder logic — purely a presentation enhancement

### Mode 2: Guided Conversation

**Back-and-forth dialogue with system proposals and player adjustments.**

Instead of presenting numbered choices, the system describes a character concept and asks the player to react:

```
System: "Based on what you've told me, I'm picturing someone raised in
the borderlands — tough, practical, a little suspicious of city folk.
Maybe trained by a local militia. Does that resonate, or would you
take it in a different direction?"

Player: "Yeah but she's not suspicious of city folk — she's fascinated
by them. She joined the militia to get *out* of the borderlands."

System: "Love it. So she's optimistic, drawn to novelty, using
military discipline as a means to an end rather than an identity.
That puts her closer to the Thornweave Circle — scholars and seekers
rather than the Ironbound warriors. Want to lean into that, or keep
the military backbone?"
```

**Implementation:**
- New `GuidedCreationAgent` (or mode within CharacterBuilder) that uses Claude subprocess to drive the conversation
- System prompt includes genre pack's char_creation scenes as background — the agent knows what mechanical choices exist and steers toward them
- After each player response, the agent selects the closest matching scene choice and applies its `mechanical_effects`
- When all required scenes are covered conversationally, the agent maps accumulated choices to `CharacterBuilder.choose()` calls
- Hooks are extracted from the conversation, not just from scene choices — richer personality data (connects to Story 18-2)

**Key constraint:** The guided conversation must still map to the same scene/choice structure. The genre pack defines what's mechanically possible; the conversation is how the player navigates it, not how they bypass it.

### Mode 3: Freeform

**Player writes a character concept. System finds the lore hooks.**

```
System: "Tell me about your character. Anything goes — appearance,
backstory, personality, goals. I'll find their place in the world."

Player: "She's a one-armed alchemist who was exiled for poisoning
a duke. She's trying to find a cure for the poison because she
didn't actually mean to kill him — it was supposed to be a truth
serum."

System: "Brilliant. That duke — let's make that Duke Aldren of
House Ashworth, one of the Thornweave Circle's patrons. Your exile
came from the Circle itself, which means you have Thornweave training
but they've disavowed you. The 'truth serum gone wrong' gives you
Alchemy as a primary ability, but your reputation precedes you —
NPCs in Thornweave territory will recognize your name.

For the missing arm — was that the punishment, or did it happen
before? Either way, it gives you a Wound hook that the narrator
will weave into your story."

Player: "The arm was the punishment. They took it as payment for
the duke's life."

System: "Perfect. So we have:
- Origin: Thornweave-trained, exiled alchemist
- Wound: Arm taken as blood-price by the Circle
- Goal: Find a cure for Duke Aldren's lingering poison
- Trait: Meticulous (alchemist's precision), guilt-driven
- Relationship: Hostile — Thornweave Circle (exiled)

Mechanically, you're closest to a Thornweave caster with Alchemy
specialization. I'll give you their stat spread but swap one combat
ability for Alchemist's Craft. Sound right?"
```

**Implementation:**
- New `FreeformCreationAgent` using Claude subprocess
- System prompt includes: genre pack lore (factions, named NPCs, locations), mechanical options (stat spreads, abilities), hook types
- The agent's job: map player's freeform concept to the closest existing mechanical choices, AND create lore connections to named world elements
- For each lore connection created, the agent explains why: "Duke Aldren is from House Ashworth because..." — this validates the connection for the player
- Freeform inventions that don't map to existing lore become **player inventions** (Story 18-3) — tracked and promoted through the canonization ladder
- Rule of Cool gate: inventions that imply mechanical advantage get the genie-wish treatment. "I have a legendary sword" → yes, and it's cursed/broken/sentient-and-disagreeable

**Key constraint:** The freeform agent must produce the same `Character` fields as the other modes. It picks the closest mechanical archetype and adapts, rather than inventing new mechanics.

### Lore Hook Weaving (All Modes)

Regardless of mode, every character should exit creation with at least:
- 1 **faction connection** (positive or negative relationship with a named faction)
- 1 **named NPC relationship** (a specific person the character knows, owes, or fears)
- 1 **location anchor** (a place in the world that matters to them)

Mode 1 gets these from scene choices. Mode 2 gets these from guided conversation. Mode 3 gets these from the freeform agent's lore weaving.

This directly connects to **Story 18-3 (Player-Initiated World Building)**: character creation is the *first* opportunity for players to shape the world. A Mode 3 player who invents "the Blind Alchemist's Guild" has just planted a seed that the canonization ladder can promote. A Mode 2 player who says "she's fascinated by city folk" has given the narrator a personality hook that colors every urban scene.

### World-Shaping at Creation

Character creation isn't just about the character — it's about the world the character exists in. Each mode offers different world-shaping opportunities:

| Mode | World-Shaping Mechanism |
|------|------------------------|
| **Quick Start** | Scene choices reveal world details via preview text. Choosing the Ironbound Pact teaches you about Ironbound culture. |
| **Guided** | Conversational exploration surfaces lore organically. "Tell me more about the borderlands" gets woven into character backstory. |
| **Freeform** | Player inventions become world facts. The one-armed alchemist's guild, the poisoned duke, the blood-price ritual — all enter the world. |

The key insight: **the more creative the player, the more world they build during character creation.** Mode 3 players are world-building engines. Mode 1 players are world-learning engines. Mode 2 players are somewhere in between.

## Data Model Changes

### CharCreationScene Extension

```python
# New optional field on choice
class CharCreationChoice(BaseModel):
    text: str
    mechanical_effects: dict[str, Any]
    preview: str | None = None  # Mode 1: what this choice produces
```

### CharacterBuilder Extension

```python
class CharacterBuilder:
    def __init__(self, genre_pack: GenrePack, mode: CreationMode = CreationMode.QUICK_START):
        self.mode = mode
        # ... existing init

    # Mode 2: guided agent drives this
    async def guided_step(self, player_input: str) -> GuidedResponse: ...

    # Mode 3: freeform agent produces a CharacterConcept, then maps to choices
    async def apply_freeform_concept(self, concept: CharacterConcept) -> None: ...
```

### CreationMode Enum

```python
class CreationMode(str, Enum):
    QUICK_START = "quick_start"    # Menu-driven with previews
    GUIDED = "guided"              # Conversational back-and-forth
    FREEFORM = "freeform"          # Player writes, system weaves
```

## Implementation Order

1. **Mode Selection UI** — add mode prompt before first scene (trivial, ~2pts)
2. **Quick Start previews** — add `preview` field to choices, display in client (3pts)
3. **Freeform Creation Agent** — LLM agent that maps concepts to mechanical choices + lore (5pts)
4. **Guided Creation Agent** — LLM agent that drives conversational creation (5pts)
5. **Lore Hook Weaving** — ensure all modes produce faction/NPC/location anchors (3pts)
6. **World-Shaping Integration** — connect Mode 3 inventions to Story 18-3 canonization (2pts)

**Recommended:** Start with Mode 1 improvements (preview field) since it's the simplest lift with immediate UX benefit. Mode 3 (freeform) is the most architecturally interesting and connects to the most SOUL.md principles. Mode 2 (guided) is the most complex to get right conversationally.

## Open Questions

1. **Can modes switch mid-creation?** A frozen player might start in Mode 1 and want to switch to Mode 2 after gaining confidence. Should this be supported?

2. **Genre pack authoring burden:** Mode 1 requires `preview` text for every choice. Mode 3 requires rich lore for the freeform agent to reference. How much extra genre pack authoring does this require?

3. **Freeform mechanical balance:** If Mode 3 lets players describe anything, how do we prevent power-level mismatches? The genie-wish is the narrative answer, but should there be a mechanical ceiling too?

4. **Guided conversation length:** How many back-and-forth exchanges before Mode 2 should converge? 5? 10? Should there be a "let's wrap up" nudge?

## Success Criteria

- All three modes produce mechanically valid Characters with hooks, personality, and stats
- Mode 1 players report understanding what their choices produced
- Mode 3 players find their inventions referenced in the first narration scene
- Every character exits creation with at least 1 faction tie, 1 NPC relationship, and 1 location anchor
- No mode takes more than 10 minutes for an experienced player
