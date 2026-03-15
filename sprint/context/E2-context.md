# Epic E2: Genre Packs & Character Creation

## Epic Overview

E2 transforms Sidequest from a hard-coded low fantasy prototype into a genre-driven system where the game's personality, rules, and creative constraints are data, not code. It delivers three things:

1. **Genre Pack format** -- a structured data bundle that configures every agent (narrator tone, combat rules, NPC archetypes, art direction, voice presets) so you can swap "low fantasy" for "cosmic horror" or "weird west" without touching Python.
2. **Scene-based character creation** -- a narrative flow that walks the player through building a character by making choices in fiction ("You stand at a crossroads. The road north leads to the academy, south to the docks. Where did you grow up?") while assembling a mechanically complete `Character` under the hood.
3. **NPC persistence** -- NPCs that remember, react, and recur. A fence you burned in session 2 should refuse to deal with you in session 5.

### Why it matters

Without E2, every session starts with a blank `Character(name="...")` and every NPC is a disposable voice. The game has no onboarding, no world identity, and no persistent social consequences. E2 is the difference between a tech demo and something you'd actually want to play again.

---

## Dependencies

### What E2 needs from E1

| E1 Component | E2 Usage | Status |
|---|---|---|
| `Character` model (character.py) | Foundation for genre-aware character creation | Done |
| `NarrativeCharacter` / `NarrativeState` | Narrative identity fields that character builder populates | Done |
| `GameState` + `apply_patch` | NPC persistence writes through state patches | Done |
| `NarrativeLog` (persistence.py) | NPC memory reads from narrative log entries | Done |
| `SessionManager` | Character creation integrates with session save/load | Done |
| Agent system prompts (narrator, combat, npc, world_state) | Genre packs override/extend these prompts | Done |
| `Orchestrator` + `ClaudeAgent` | Character builder uses Claude agent for narrative flow | Done |
| LLM-based intent router (E1-6) | Not a hard dependency -- keyword router works for E2 | Backlog |

E1-6 (intent router) and E1-7 (team mode orchestration) are in backlog/in-progress. E2 should not block on E1-6 -- the keyword router is sufficient. E1-7 should land first since E2's character builder will spawn a Claude session.

### What downstream epics need from E2

| Epic | What it needs from E2 |
|---|---|
| **E3: Art Direction** | `genre_pack.visual_style` block -- palette, mood keywords, reference styles, scene composition hints. Art Director agent reads this to generate prompts for SDXL/FLUX. |
| **E4: Multiplayer** | Character creation flow must support multiple players creating characters in the same session. NPC persistence must handle multi-party reputation. |
| **E5: Procedural World** | Genre pack provides world generation constraints -- terrain types, settlement archetypes, faction templates, naming conventions. |
| **E6: Voice Synthesis** | `genre_pack.voice_presets` block -- default narrator voice, NPC voice archetypes mapped to personality types. Piper/XTTS need these at synthesis time. |

The critical path is the genre pack format. Get that schema right and E3/E5/E6 can develop their blocks in parallel without breaking each other.

---

## Key Design Decisions

### 1. Genre Pack Format

A genre pack is a directory, not a single file. This keeps sections maintainable and lets downstream epics add their own blocks without merge conflicts.

```
genre_packs/
  low_fantasy/
    pack.yaml           # Metadata: name, version, description, author
    lore.yaml           # World lore, history, factions, cosmology
    rules.yaml          # Mechanical tweaks: stat generation, class list, race list, HP formula, allowed spells
    prompts.yaml        # Agent prompt overrides/extensions per agent role
    archetypes.yaml     # NPC archetypes: "grizzled veteran", "nervous fence", "hedge witch"
    char_creation.yaml  # Character creation scene definitions and choice trees
    visual_style.yaml   # [E3 placeholder] Palette, mood, art references
    voice_presets.yaml  # [E6 placeholder] Narrator voice, NPC voice mappings
```

**Why YAML, not JSON?** These are human-authored creative content. YAML supports comments, multiline strings, and is more readable for prose-heavy blocks like lore and prompt extensions.

**Why a directory, not a monolithic file?** A 2000-line YAML is unmaintainable. Separate files let you edit lore without touching rules, and let E3/E6 own their blocks independently.

**Loading:** A `GenrePack` Pydantic model validates the whole pack at load time. A `GenrePackLoader` class reads the directory, merges the YAML files, and returns a validated `GenrePack` instance. Invalid packs fail fast with clear errors.

**Prompt composition:** Genre packs do not replace agent system prompts wholesale. They provide `prompt_extensions` that the orchestrator appends to the base system prompt. This keeps agent behavior composable -- the base narrator prompt defines *how* to narrate, the genre pack defines *what* to narrate about.

### 2. Character Creation Flow

Scene-based, not form-based. The player never sees "Enter your STR score." Instead:

```
Scene 1: Origins
  "A child runs through the streets of [city]. Where did you grow up?"
  -> Choice maps to race/background hints

Scene 2: Crucible
  "The night everything changed. What happened?"
  -> Choice maps to class inclination + backstory

Scene 3: Companion
  "Who was with you when it mattered most?"
  -> Creates first relationship + personality hints

Scene 4: The Road
  "Why did you leave?"
  -> Sets goals, emotional state, motivation

Scene 5: Confirmation
  "Here is who you are..." (narrative summary + stat block)
  -> Player can accept, tweak stats manually, or freeform override
```

Each scene is defined in the genre pack's `char_creation.yaml`. The Claude agent narrates the scene, interprets player responses, and maps them to mechanical choices. A `CharacterBuilder` class holds intermediate state and produces a complete `Character` at the end.

**Freeform escape hatch:** At any point during creation, the player can type freeform text instead of picking a choice. The Claude agent interprets the freeform input and maps it to the closest mechanical option. If someone types "I was raised by wolves in the northern wastes," the builder should infer Ranger/Barbarian leanings, Outlander background, and generate appropriate stats. The player can also skip the scene flow entirely and describe their character in a single paragraph -- the builder parses it into a full `Character`.

**Stat generation:** The genre pack's `rules.yaml` defines the stat generation method (point buy, 4d6 drop lowest, standard array, etc.) and any genre-specific constraints (e.g., low fantasy caps Intelligence-based spellcasting).

### 3. NPC Persistence Model

NPCs need three kinds of memory:

1. **Identity** -- who they are (stored as `Character` instances, same model as PCs)
2. **Encounter history** -- what happened between this NPC and the party (derived from `narrative_log.jsonl` entries tagged with the NPC's name)
3. **Disposition** -- how they feel about each PC right now (a computed value based on encounter history, stored in `GameState` for quick access)

**Storage approach:**

- **NPC registry:** A `npcs.json` file in the session directory. Maps NPC name to their `Character` data + a `disposition` dict (`{"pc_name": score}`). This is the NPC's "personnel file."
- **Encounter tagging:** When the world_state agent logs a narrative entry involving an NPC, it tags the entry with `"npcs": ["barkeep", "guard_captain"]`. The NPC agent can query the log for all entries involving a specific NPC.
- **Disposition scoring:** Simple integer scale (-100 to +100). The world_state agent adjusts disposition after each NPC interaction. The NPC agent reads disposition to modulate dialogue tone.
- **Archetype seeding:** When a new NPC is needed, the NPC agent picks an archetype from the genre pack and generates a full identity. The archetype provides personality traits, typical inventory, stat ranges, and dialogue quirks.

**What this is NOT:** This is not a full social simulation. NPCs do not have autonomous goals, schedules, or inter-NPC relationships in E2. That is E5 territory. E2 gives NPCs memory and opinions about the player. That is enough.

---

## Acceptance Criteria

### Epic-level ACs

1. **Genre pack loads and validates.** A `GenrePack` can be loaded from a directory, validated by Pydantic, and its contents are available to all agents at runtime.
2. **Low fantasy pack exists and is complete.** Ships with lore, rules tweaks, NPC archetypes, character creation scenes, and prompt extensions. Visual style and voice preset blocks exist as stubs with documented schemas.
3. **Agents use genre pack context.** Each agent's system prompt includes genre-specific extensions loaded from the active pack. Changing the genre pack changes agent behavior without code changes.
4. **Character creation produces a valid Character.** The scene-based flow produces a `Character` instance that passes model validation, has populated narrative fields (backstory, personality, relationships, goals), and has legal mechanical stats per the genre pack's rules.
5. **Freeform escape hatch works.** A player can describe their character in plain text at any point and get a mechanically complete character.
6. **NPCs persist across sessions.** An NPC encountered in session N can be recalled in session N+1 with their identity, encounter history, and disposition intact.
7. **NPC disposition affects dialogue.** The NPC agent modulates its tone and willingness based on the NPC's disposition toward the current PC.
8. **NPC archetypes seed new NPCs.** When the narrative requires a new NPC, the system generates one from a genre pack archetype with a distinct personality, not a generic placeholder.

---

## Story Breakdown Recommendation

Stories are ordered by dependency. Points use Fibonacci (1/2/3/5/8).

### Phase 1: Genre Pack Infrastructure (must land first)

| ID | Title | Points | Priority | Rationale |
|---|---|---|---|---|
| E2-1 | Genre pack schema and loader | 5 | p0 | Everything else depends on this. Define `GenrePack` Pydantic model, `GenrePackLoader` class, directory structure. Include validation and error reporting. |
| E2-2 | Low fantasy genre pack -- lore and rules | 3 | p0 | First real pack. Write `lore.yaml`, `rules.yaml` with stat gen method, class/race restrictions, magic rules. This is creative work + data entry. |
| E2-3 | Agent prompt composition from genre pack | 3 | p0 | Wire `prompts.yaml` into the orchestrator so each agent gets genre-specific prompt extensions appended to its base system prompt. |

### Phase 2: Character Creation

| ID | Title | Points | Priority | Rationale |
|---|---|---|---|---|
| E2-4 | CharacterBuilder model and state machine | 5 | p0 | The `CharacterBuilder` class that holds intermediate creation state, processes scene choices, and emits a `Character`. Pure logic, no LLM. TDD-friendly. |
| E2-5 | Character creation scene definitions (low fantasy) | 3 | p1 | Write `char_creation.yaml` for the low fantasy pack. Define 4-5 scenes with choices and mechanical mappings. Creative work. |
| E2-6 | Character creation CLI flow | 5 | p0 | Wire the builder into `main.py` with Claude agent narration. Player sees narrative scenes, makes choices or types freeform, gets a character. |
| E2-7 | Freeform character escape hatch | 3 | p1 | Parse a freeform character description into a valid `Character`. Uses Claude to interpret prose and map to stats. Can be invoked at any point during creation or as standalone. |

### Phase 3: NPC Persistence

| ID | Title | Points | Priority | Rationale |
|---|---|---|---|---|
| E2-8 | NPC registry and persistence | 5 | p0 | `npcs.json` in session dir. CRUD operations for NPC `Character` instances + disposition tracking. Session save/load includes NPC data. |
| E2-9 | NPC archetype system | 3 | p1 | Load archetypes from genre pack. Generate new NPCs from archetypes with randomized personality traits and stats. |
| E2-10 | Encounter tagging in narrative log | 2 | p1 | Extend world_state agent to tag narrative log entries with involved NPC names. Add query method to retrieve entries by NPC. |
| E2-11 | Disposition-aware NPC dialogue | 3 | p1 | NPC agent reads disposition score and encounter history before generating dialogue. Hostile NPCs refuse deals, friendly ones offer discounts. |

### Phase 4: Integration

| ID | Title | Points | Priority | Rationale |
|---|---|---|---|---|
| E2-12 | End-to-end genre pack integration test | 3 | p1 | Load low fantasy pack, create a character, run a short session with NPC interaction, save, reload, verify NPC persistence. Not a unit test -- a smoke test for the whole E2 surface. |

**Total: 43 points across 12 stories.**

Phase 1 (11 points) is the critical path. Phase 2 and Phase 3 can run in parallel after Phase 1 lands. Phase 4 is cleanup.

---

## Technical Approach

### New code

| Path | Purpose |
|---|---|
| `sidequest/genre/` | New package for genre pack system |
| `sidequest/genre/models.py` | `GenrePack`, `Lore`, `RulesConfig`, `PromptExtensions`, `NpcArchetype`, `CharCreationScene`, `VisualStyle`, `VoicePresets` Pydantic models |
| `sidequest/genre/loader.py` | `GenrePackLoader` -- reads directory, merges YAML, returns validated `GenrePack` |
| `sidequest/game/character_builder.py` | `CharacterBuilder` state machine for scene-based creation |
| `sidequest/game/npc_registry.py` | `NpcRegistry` -- CRUD + disposition for persistent NPCs |
| `genre_packs/low_fantasy/` | First genre pack data directory |

### Existing code changes

| File | Change |
|---|---|
| `sidequest/orchestrator.py` | Accept `GenrePack` in constructor. Compose agent prompts from base + genre extensions. |
| `sidequest/agents/narrator.py` | Extract base prompt constant. Add `compose_prompt(base, genre_extension)` helper. |
| `sidequest/agents/combat.py` | Same pattern as narrator. |
| `sidequest/agents/npc.py` | Same pattern. Also accept NPC registry for disposition lookup. |
| `sidequest/agents/world_state.py` | Extend patch format to include `npc_disposition_changes` and `npcs_involved` tags. |
| `sidequest/game/state.py` | Add `npcs` field to `GameState` (or keep separate -- see open questions). |
| `sidequest/game/persistence.py` | Add `query_by_npc(name)` method to `NarrativeLog`. |
| `sidequest/game/character.py` | May need genre-aware validation (e.g., reject "Wizard" in a no-magic genre). Genre pack provides allowed classes/races. |
| `sidequest/main.py` | Add character creation flow before game loop. Load genre pack at startup. |

### Key libraries

- **PyYAML** (or **ruamel.yaml** for round-trip preservation) -- genre pack loading. Add to `pyproject.toml` dependencies.
- **Pydantic** -- already in use. Genre pack models follow the same pattern as `Character`.

---

## Risks & Open Questions

### Risks

1. **Prompt bloat.** Genre pack extensions + NPC encounter history + game state could exceed Claude's effective context window, especially in long sessions. Mitigation: summarize encounter history rather than dumping raw log entries. Set a token budget per context section.

2. **Character builder reliability.** The Claude agent interpreting freeform input and mapping it to stats is inherently fuzzy. "I grew up on a farm" could be Fighter, Ranger, or Druid. Mitigation: the builder should present its interpretation for player confirmation, not silently decide. Include a manual override step.

3. **NPC disposition drift.** Without careful calibration, disposition scores could swing wildly (+50 for buying a drink, -80 for a rude comment). Mitigation: define disposition change ranges in the genre pack. Small interactions = small changes.

4. **Genre pack schema stability.** E3, E5, and E6 will each want to add blocks to the genre pack. If the schema changes frequently, existing packs break. Mitigation: use `extra = "allow"` on the Pydantic model so unknown keys are preserved, not rejected. Define a versioning scheme from day one.

### Open Questions

1. **NPCs in GameState or separate file?** Keeping NPCs in `GameState` simplifies `apply_patch` but bloats the state JSON as NPC count grows. A separate `npcs.json` keeps state lean but adds a second file to save/load. **Recommendation: separate file.** NPCs are reference data, not session state. The disposition snapshot can live in GameState; the full NPC identity lives in the registry.

2. **How many character creation scenes?** Too few and the character feels shallow. Too many and the player gets bored. **Recommendation: 4 scenes + confirmation, with a "skip to freeform" option available from scene 1.** The sweet spot is 3-5 minutes of creation time.

3. **Should genre packs be pip-installable?** Community genre packs could be distributed as Python packages. This is a nice future, but over-engineering for E2. **Recommendation: local directories only for E2.** Add a `genre_packs_dir` config option and a `--genre` CLI flag.

4. **Stat generation: deterministic or random?** Point buy is predictable and balanced. 4d6-drop-lowest is traditional and exciting. **Recommendation: let the genre pack choose.** Low fantasy uses point buy (grounded, controlled). A "chaos" genre could use 3d6-in-order. The `CharacterBuilder` supports both methods; the genre pack's `rules.yaml` picks one.

5. **NPC encounter history summarization: when?** After every session? After N entries? On demand? **Recommendation: on load.** When a session resumes and loads an NPC's history, summarize entries older than the last session into a paragraph. Keep the last session's entries raw for freshness.
