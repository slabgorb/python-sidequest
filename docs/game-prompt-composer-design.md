# Game Prompt Composer — Architecture Design

**Author:** Architect Agent
**Date:** 2026-03-19
**Status:** Design Draft

## Problem Statement

Game agent prompts are assembled via ad-hoc string concatenation across multiple files:

| Source | What it contributes | Where it lands |
|--------|-------------------|----------------|
| `agents/narrator.py` (etc.) | `*_SYSTEM_PROMPT` constants | Base prompt — hardcoded |
| `genre_packs/*/prompts.yaml` | Genre tone + rules per agent | Appended as `[GENRE CONTEXT]` |
| `genre/lore.py` | Lore, factions, geography | Appended after genre context |
| `orchestrator.py::_build_agent_context` | Character/state + player input | Per-turn message (not system prompt) |
| `SOUL.md` | Core agent principles | **Not injected at all** — human reference only |

**What already exists but isn't wired in:**

`sidequest/prompt_composer.py` (240 lines) already implements a **three-tier rule taxonomy** (critical/firm/coherence) with:
- `_BASE_CRITICAL`: agency, output-format, no-metagame, end-at-decision, no-invented-history
- `_BASE_FIRM`: per-agent rules (living-world, genre-truth, mechanical-grounding)
- `_BASE_COHERENCE`: per-agent guidelines (detail-weight, brevity, sensory-grounding)
- `<before-you-respond>` self-check block with WRONG/RIGHT examples and per-rule checklist
- Genre pack merge via `RuleTierConfig` in `PromptExtensions.rule_tiers`
- `assemble_system_prompt()` that builds base + genre context + tiered rules + self-check

**The disconnect:** The orchestrator (`orchestrator.py:329-372`) ignores this composer entirely and does its own ad-hoc string concatenation. The composer was built but never wired in.

**Consequences:**
- The well-structured rule taxonomy in `prompt_composer.py` is dead code
- Agency rules are duplicated 8 times: once in each base prompt + once in each genre prompts.yaml entry
- SOUL.md principles (Genre Truth, Cost Scales with Drama, Diamonds and Coal) never reach the model
- No visibility into the final assembled prompt or its attention distribution
- Critical rules (agency) can land in the attention valley depending on prompt length
- Adding a new instruction means editing scattered files with no impact feedback

## Design Goals

1. **Single assembly point** — all content flows through the composer; no more string concat in orchestrator
2. **Named, ordered sections** with a defined taxonomy
3. **Attention-aware placement** — critical rules in high-attention zones (top/bottom)
4. **Manifest + heatmap** — tooling to inspect what the model sees
5. **Genre packs plug in cleanly** — sections, not string blobs
6. **SOUL.md principles get injected** — parsed into a dedicated section
7. **Deduplication** — agency rules defined once, injected everywhere

---

## Section Taxonomy

Each section has a **name**, a **category** (for heatmap colouring), and a **zone** (where it should land in the attention curve).

### Categories

| Category | Icon | Purpose |
|----------|------|---------|
| `identity` | 🆔 | Who this agent is, its role |
| `guardrail` | 🛑 | Rules that must never be violated (agency, self-check) |
| `soul` | 💎 | SOUL.md principles — narrative philosophy |
| `genre` | 🎭 | Genre-specific tone, rules, and lore |
| `state` | 📋 | Game state, character data, scene context |
| `action` | ⚡ | Player input + routing context |
| `format` | 📝 | Output format instructions |

### Attention Zones

Based on Liu et al. 2023 "Lost in the Middle" U-curve:

```
Zone        Position    Attention    What goes here
─────────── ─────────── ──────────── ────────────────────────────
PRIMACY     0-15%       HIGH (0.8+)  Identity, guardrails
EARLY       15-35%      MODERATE     Soul principles, genre tone
VALLEY      35-65%      LOW (0.15+)  Lore, game state, context
LATE        65-85%      RISING       Format instructions
RECENCY     85-100%     HIGH (0.7+)  Self-check, player input
```

### Section Definitions (Narrator Agent)

This is the canonical section order for the narrator. Other agents follow the same structure with role-specific content.

```
┌─────────────────────────────────────────────────────────────┐
│ PRIMACY ZONE — HIGH ATTENTION                               │
├─────────────────────────────────────────────────────────────┤
│  1. system_preamble        [identity]                       │
│     "You are the NARRATOR agent in SideQuest..."            │
│     Injection resistance clause                             │
│                                                             │
│  2. agency_rules           [guardrail]                      │
│     Unified agency rules — defined ONCE, shared by all      │
│     agents. Source of truth: single YAML/dict.              │
│     "NEVER control the player character..."                 │
│     "Do not speak for the player..."                        │
│     "Self-check: if your response includes..."              │
│                                                             │
│  3. role_definition        [identity]                       │
│     Agent-specific responsibilities                         │
│     "Describe environments... Advance the story..."         │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│ EARLY ZONE — MODERATE ATTENTION                             │
├─────────────────────────────────────────────────────────────┤
│  4. soul_principles        [soul]                           │
│     Parsed from SOUL.md:                                    │
│     - Genre Truth                                           │
│     - Tabletop First, Then Better                           │
│     - Cost Scales with Drama                                │
│     - Diamonds and Coal                                     │
│     - Living World                                          │
│                                                             │
│  5. genre_tone             [genre]                          │
│     From prompts.yaml — narrative voice and setting rules   │
│     "You narrate a gritty, low-magic world..."              │
│                                                             │
│  6. genre_rules            [genre]                          │
│     Genre-specific <rules> extracted from prompts.yaml      │
│     (living-world, detail-weight — NOT agency/self-check,   │
│      those live in agency_rules)                            │
│                                                             │
│  7. narrative_guidelines   [identity]                       │
│     Style: second person, character-aware, relationship-    │
│     driven narration                                        │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│ VALLEY ZONE — LOW ATTENTION (backgrounding info)            │
├─────────────────────────────────────────────────────────────┤
│  8. lore                   [genre]                          │
│     World lore, history, mythology                          │
│                                                             │
│  9. geography              [genre]                          │
│     Regions, landmarks, distances                           │
│                                                             │
│ 10. factions               [genre]                          │
│     Faction names, goals, relationships (NPC agent only)    │
│                                                             │
│ 11. active_tropes          [state]                          │
│     Currently active narrative tropes + tension guidance    │
│                                                             │
│ 12. game_state             [state]                          │
│     Location, time, quests, atmosphere, POIs, log           │
│                                                             │
│ 13. character_context      [state]                          │
│     PC data: stats, personality, backstory, inventory,      │
│     narrative state, relationships                          │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│ LATE ZONE — RISING ATTENTION                                │
├─────────────────────────────────────────────────────────────┤
│ 14. output_format          [format]                         │
│     "Respond ONLY with narrative description..."            │
│     Agent-specific format constraints                       │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│ RECENCY ZONE — HIGH ATTENTION                               │
├─────────────────────────────────────────────────────────────┤
│ 15. before_you_respond     [guardrail]                      │
│     Final self-check reminder:                              │
│     "Before returning: if your response includes the        │
│      player character doing something the player did not    │
│      ask to do, cut it."                                    │
│                                                             │
│ 16. user_input             [action]                         │
│     Sanitized player input (always last)                    │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### Per-Agent Section Variations

| Section | Narrator | Combat | NPC | World State |
|---------|----------|--------|-----|-------------|
| system_preamble | ✓ | ✓ | ✓ | ✓ |
| agency_rules | ✓ (shared) | ✓ (shared) | ✓ (shared) | ✓ (shared + authoritative) |
| role_definition | exploration, story | dice, tactics | dialogue, voice | JSON patches, memory |
| soul_principles | ✓ | ✓ | ✓ | ✓ |
| genre_tone | ✓ | ✓ | ✓ | ✓ |
| genre_rules | living-world, detail-weight | — | — | trope-awareness |
| narrative_guidelines | ✓ (full) | combat-specific | dialogue-specific | — |
| lore | ✓ | ✓ | ✓ | ✓ |
| geography | ✓ | ✓ | ✓ | ✓ |
| factions | — | — | ✓ | — |
| active_tropes | ✓ | — | — | ✓ |
| game_state | — | — | — | ✓ (full) |
| character_context | ✓ (narrative) | ✓ (mechanical) | ✓ (NPC-focused) | ✓ (all chars) |
| output_format | "Pure story" | "Narrative + dice" | "In-character" | "JSON only" |
| before_you_respond | ✓ | ✓ | ✓ | ✓ |
| user_input | ✓ | ✓ | ✓ | ✓ |

---

## Relationship to Existing PromptComposer

The existing `sidequest/prompt_composer.py` is **the foundation** — not throwaway code. The new `GamePromptComposer` extends it rather than replacing it:

| Existing PromptComposer | GamePromptComposer (new) |
|------------------------|--------------------------|
| Three-tier rule taxonomy | Keeps it — maps critical→PRIMACY, firm→EARLY, coherence→VALLEY |
| `assemble_system_prompt(agent, base, genre)` | Wraps it — adds section tracking, lore, SOUL.md, heatmap |
| `_format_before_you_respond()` | Reuses it — places in RECENCY zone |
| Genre pack `rule_tiers` merge | Keeps it — same merge semantics |
| No lore/geography/faction handling | Adds lore sections in VALLEY zone |
| No SOUL.md integration | Adds soul_principles section |
| No attention model | Adds U-curve scoring + heatmap rendering |
| No per-turn composition | Adds `compose_turn_message()` |

**Migration:** `GamePromptComposer` wraps `PromptComposer` internally. Existing tests for rule taxonomy and `<before-you-respond>` continue to pass unchanged.

---

## Composer API

```python
# sidequest/prompt_composer.py → extended

@dataclass
class PromptSection:
    """A named, categorized section of an assembled prompt."""
    name: str
    category: str          # identity, guardrail, soul, genre, state, action, format
    zone: str              # primacy, early, valley, late, recency
    content: str
    source: str            # where the content came from (file path or "inline")
    tokens: int = 0        # estimated after assembly

class GamePromptComposer:
    """Single assembly point for all game agent prompts."""

    def __init__(self, genre_pack: GenrePack | None = None):
        self._genre_pack = genre_pack
        self._soul_principles = self._load_soul()       # parsed from SOUL.md
        self._agency_rules = self._load_agency_rules()   # single source of truth
        self._section_registry: dict[str, list[PromptSection]] = {}

    def compose_system_prompt(self, agent_name: str, game_state: GameState) -> str:
        """Assemble the full system prompt for an agent.

        Returns the prompt string with all sections in attention-optimal order.
        Side effect: populates section_registry for manifest/heatmap.
        """

    def compose_turn_message(self, agent_name: str, player_input: str,
                              game_state: GameState) -> str:
        """Assemble the per-turn message (context + player input).

        This is separate from the system prompt — it's the message content
        sent each turn.
        """

    def manifest(self, agent_name: str) -> list[PromptSection]:
        """Return the section manifest for the last-composed prompt."""

    def heatmap(self, agent_name: str) -> str:
        """Render a terminal heatmap of the last-composed prompt."""

    def diff(self, agent_name: str, old_sections: list[PromptSection]) -> str:
        """Show what changed between two compositions."""
```

### Assembly Flow

```
compose_system_prompt("narrator", game_state)
  │
  ├── 1. Build section list for agent
  │   ├── system_preamble   ← from agent module constant (stripped of context/input placeholders)
  │   ├── agency_rules      ← from _agency_rules (shared)
  │   ├── role_definition   ← from agent module
  │   ├── soul_principles   ← from _soul_principles
  │   ├── genre_tone        ← from genre_pack.prompts.{agent} (tone portion)
  │   ├── genre_rules       ← from genre_pack.prompts.{agent} (rules portion, minus agency)
  │   ├── narrative_guide   ← from agent module
  │   ├── lore              ← from genre_pack.lore (if enabled)
  │   ├── geography         ← from genre_pack.lore.geography
  │   ├── factions          ← from genre_pack.lore.factions (NPC only)
  │   ├── active_tropes     ← from game_state tropes
  │   ├── character_context ← from game_state via format_*_context()
  │   ├── output_format     ← from agent module
  │   └── before_you_respond ← shared self-check
  │
  ├── 2. Estimate tokens per section
  │
  ├── 3. Store in section_registry[agent_name]
  │
  └── 4. Concatenate with XML section tags and return
```

### XML Envelope

Each section is wrapped in named XML tags for clear boundary parsing:

```xml
<system>
<section name="system_preamble" category="identity">
You are the NARRATOR agent in SideQuest...
</section>

<section name="agency_rules" category="guardrail">
[AGENCY RULES — ABSOLUTE]
NEVER control the player character...
</section>

...

<section name="before_you_respond" category="guardrail">
[BEFORE YOU RESPOND]
If your response includes the player character doing something
the player did not ask to do, cut it.
</section>
</system>

<context>
{character_context}
{game_state}
</context>

<user-input>
{sanitized_player_input}
</user-input>
```

---

## Agency Rules — Single Source of Truth

Currently, agency rules are duplicated in:
- `narrator.py` NARRATOR_SYSTEM_PROMPT (lines 46-49)
- `combat.py` COMBAT_SYSTEM_PROMPT (lines 85-89)
- `npc.py` NPC_SYSTEM_PROMPT (lines 63-66)
- `world_state.py` WORLD_STATE_SYSTEM_PROMPT (lines 150-153)
- `genre_packs/low_fantasy/prompts.yaml` — 4 times (once per agent)

That's **8 copies** of essentially the same rules.

### Unified Agency Rules — Already Defined

The existing `PromptComposer._BASE_CRITICAL` already defines the canonical agency rules:

```python
# sidequest/prompt_composer.py (existing code)
_BASE_CRITICAL = [
    RuleDefinition(name="agency", text="NEVER write the player character acting..."),
    RuleDefinition(name="output-format", text="Follow the expected response structure..."),
    RuleDefinition(name="no-metagame", text="Never reference the system, game mechanics..."),
    RuleDefinition(name="end-at-decision", text="End your response at the decision point..."),
    RuleDefinition(name="no-invented-history", text="Do not invent character history..."),
]
```

And the `_format_before_you_respond()` method already generates the self-check block with WRONG/RIGHT examples. **No new code needed** for rule definition — only for wiring it into the orchestrator.

The `agency` and `self-check` `<rule>` tags in `prompts.yaml` become **redundant** — the composer injects the canonical versions via `_BASE_CRITICAL`. Genre packs can add _additional_ rules via `rule_tiers` but cannot override or remove critical rules (existing merge logic handles this).

---

## SOUL.md Integration

SOUL.md is currently a human reference doc. The composer parses it and injects relevant principles.

### Parsing Strategy

SOUL.md uses a consistent format: `**Principle Name.** Description text.`

```python
def _load_soul(self) -> list[dict[str, str]]:
    """Parse SOUL.md into named principles."""
    # Returns: [{"name": "Agency", "text": "The player controls..."}, ...]
```

### Injection

All agents get the full set of SOUL principles as a dedicated section in the EARLY zone (moderate attention — these are philosophy, not hard rules). The hard-rule versions (agency, self-check) live separately in PRIMACY and RECENCY.

---

## Genre Pack Integration

### Current State

Genre packs provide a single string blob per agent via `prompts.yaml`:

```yaml
narrator: >-
  You narrate a gritty world... <rules><rule name="agency">...</rule></rules>
```

The composer treats the `<rules>` blocks as structure, not opaque text.

### New Contract

Genre packs can either:

1. **Continue using prompts.yaml** — the composer parses `<rules>` tags out, deduplicates agency/self-check, and places the remaining rules in the `genre_rules` section and the tone text in `genre_tone`.

2. **Use structured sections** (optional migration) — a new `prompts_v2.yaml` format:

```yaml
narrator:
  tone: >-
    You narrate a gritty, low-magic world where survival is never guaranteed...
  rules:
    living-world: >-
      NPCs have their own goals and act on them between scenes...
    detail-weight: >-
      Match description depth to narrative weight...
  # agency and self-check are NOT here — they're managed by the composer
```

The composer auto-detects which format is present and handles both.

---

## Heatmap Tool

### Implementation

Adapts the Pennyfarthing heatmap approach for game agents:

```python
def heatmap(self, agent_name: str) -> str:
    """Render attention heatmap for the last-composed prompt."""
    sections = self._section_registry[agent_name]
    total_tokens = sum(s.tokens for s in sections)

    # For each section, compute midpoint position and attention score
    running = 0
    for s in sections:
        mid = running + s.tokens / 2
        pct = mid / total_tokens
        attn = attention_score(pct)  # U-curve from heatmap.py
        # render row...
        running += s.tokens
```

### Output Example

```
═══════════════════════════════════════════════════════════════════════════════
  NARRATOR AGENT HEAT MAP — Section-by-Section with Attention Model
  Total: ~2,847 tokens across 16 sections
═══════════════════════════════════════════════════════════════════════════════

  Pos  Section                      Cat  Tokens   %Tot  Size             Attn  Heat
  ──────────────────────────────────────────────────────────────────────────────
    0  system_preamble              🆔     180   6.3%  ███░░░░░░░░░░░░  0.92  🟥🟥🟥
  180  agency_rules                 🛑     120   4.2%  ██░░░░░░░░░░░░░  0.83  🟥🟥🟥
  300  role_definition              🆔     150   5.3%  ██░░░░░░░░░░░░░  0.72  🟧🟧🟧
  450  soul_principles              💎     280   9.8%  ████░░░░░░░░░░░  0.55  🟨🟨🟨
  730  genre_tone                   🎭     200   7.0%  ███░░░░░░░░░░░░  0.38  🟩🟩🟩
  930  genre_rules                  🎭     150   5.3%  ██░░░░░░░░░░░░░  0.28  🟦🟦🟦
 1080  narrative_guidelines         🆔     180   6.3%  ███░░░░░░░░░░░░  0.22  🟦🟦🟦
 1260  lore                         🎭     350  12.3%  █████░░░░░░░░░░  0.18  🟦🟦🟦
 1610  geography                    🎭     120   4.2%  ██░░░░░░░░░░░░░  0.17  🟦🟦🟦
 1730  active_tropes                📋     100   3.5%  █░░░░░░░░░░░░░░  0.19  🟦🟦🟦
 1830  game_state                   📋     200   7.0%  ███░░░░░░░░░░░░  0.23  🟦🟦🟦
 2030  character_context            📋     300  10.5%  ████░░░░░░░░░░░  0.33  🟩🟩🟩
 2330  output_format                📝     100   3.5%  █░░░░░░░░░░░░░░  0.48  🟨🟨🟨
 2430  before_you_respond           🛑      80   2.8%  █░░░░░░░░░░░░░░  0.72  🟧🟧🟧
 2510  ──── per-turn message ────
 2510  context_block                📋     250   8.8%  ████░░░░░░░░░░░  0.82  🟥🟥🟥
 2760  user_input                   ⚡      87   3.1%  █░░░░░░░░░░░░░░  0.95  🟥🟥🟥

  CATEGORY SUMMARY:
  ──────────────────────────────────────────────────────────────
  Category       Tokens  % Total  Avg Attn  Verdict
  identity 🆔      510    17.9%     0.62    WELL-PLACED ✓
  guardrail 🛑     200     7.0%     0.78    WELL-PLACED ✓  ← agency in primacy + recency
  soul 💎          280     9.8%     0.55    attention dip ⚠️
  genre 🎭         820    28.8%     0.25    LOST IN MIDDLE — acceptable (backgrounding info)
  state 📋         850    29.9%     0.35    attention dip ⚠️ — expected for context
  format 📝        100     3.5%     0.48    attention dip ⚠️
  action ⚡          87     3.1%     0.95    WELL-PLACED ✓
```

### Key Insight: Guardrails Get the U-Curve

By splitting agency_rules (primacy) and before_you_respond (recency), the most critical rules occupy **both peaks** of the attention curve. This is the most important architectural choice — it means even if the model "loses" something in the middle, the agency rules are reinforced at both ends.

---

## Migration Path

### Phase 1: Wire Existing Composer + Extend (non-breaking)

1. Create `GamePromptComposer` in `sidequest/prompt_composer.py` that wraps existing `PromptComposer`
2. Add `PromptSection` dataclass and section registry for manifest/heatmap tracking
3. Add SOUL.md parsing and lore section assembly
4. Composer produces the **same output** as current string concat (verified by snapshot tests)
5. Add `--heatmap` flag to CLI for inspection
6. Wire composer into orchestrator behind a feature flag

### Phase 2: Activate Composer

1. Orchestrator delegates to `GamePromptComposer` instead of doing its own assembly
2. Remove `compose_prompt()` from individual agent modules (they're all identical)
3. Strip agency/self-check `<rule>` tags from `prompts.yaml` (existing `PromptComposer._BASE_CRITICAL` already defines them)
4. Activate SOUL.md injection
5. Move lore/geography/factions injection from orchestrator `__init__` into composer sections
6. Verify via heatmap that section placement matches design

### Phase 3: Structured Genre Packs (optional)

1. Support `prompts_v2.yaml` with per-section content
2. Genre packs can specify custom sections and placement hints
3. Heatmap tool becomes the standard review step for prompt changes

### Orchestrator Changes

```python
# Before (orchestrator.py __init__):
prompts["narrator"] = narrator_compose(base, genre_ext)
prompts["narrator"] += f"\n\n{lore_text}"
prompts["narrator"] += f"\n\n[GEOGRAPHY]\n{lore.geography}"

# After:
self.composer = GamePromptComposer(genre_pack)
# System prompts are composed lazily or at init:
prompts["narrator"] = self.composer.compose_system_prompt("narrator", self.state)

# Before (_build_agent_context):
return f"<context>\n{state_block}\n</context>\n\n<user-input>\n{sanitized}\n</user-input>"

# After:
return self.composer.compose_turn_message(agent_name, player_input, self.state)
```

---

## Duplication Eliminated

| What | Before | After |
|------|--------|-------|
| Agency rules | 8 copies across 4 agents + 4 genre entries | 1 source in `agency.py` |
| Self-check | 6 copies | 1 source, placed in recency zone |
| `compose_prompt()` | 4 identical functions | 0 — composer handles it |
| Lore injection | Inline in orchestrator `__init__` | Composer section |
| Setting description | Repeated in each base prompt | 1 genre_tone section |
| Injection resistance | Repeated in each base prompt | 1 in system_preamble |

---

## Open Questions

1. **System prompt vs. per-turn message boundary:** Currently the system prompt is set once at session creation and the per-turn message carries context + input. The composer needs to decide which sections are "static" (system prompt, set once) vs "dynamic" (change each turn). Proposed split:
   - **System prompt (static):** sections 1-7, 14 (identity through narrative guidelines + output format)
   - **Per-turn message (dynamic):** sections 8-13, 15-16 (lore through character context + self-check + input)
   - This means game_state and character_context are fresh each turn, while identity/rules/soul are set once

2. **Token budget:** Should the composer enforce a token budget and warn when sections push past a threshold? The attention valley gets worse as total length grows.

3. **Trope section placement:** Active tropes are currently in the valley. If a trope has high tension (>0.8), should the composer promote it to the LATE zone for better attention? This is a "cost scales with drama" application.

4. **Multi-player:** When multiple PCs exist, character_context grows. The composer should order characters by relevance to the current action (addressed PC first, others after).
