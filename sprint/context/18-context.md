# E18: Character Personality Capture, Three-Mode Creation & Narrative Experience — Epic Context

## 1. Epic Overview

E18 started as "Character Personality Capture" — extracting and persisting character details from creation conversations. It has expanded to encompass the full **Narrative Experience** system and a **Three-Mode Character Creation** system. The narrative experience covers scene transitions, action sequences, player-initiated world building, and scene weight gating. The character creation expansion offers three paths (Quick Start, Guided, Freeform) to serve different player types while ensuring every character arrives in the world with lore hooks.

See `docs/prd-three-mode-character-creation.md` for the full creation mode PRD.

The unifying principle is **Cut the Dull Bits** from SOUL.md: the narrator is a film editor, not a security camera. Every scene earns its screen time through decisions, revelations, or rising stakes. Travel without complication is fast travel. Chases are three decision points, not ten skill checks. Player inventions get canonized into world state. Power grabs get the genie wish.

See `docs/prd-narrative-experience.md` for the full PRD.

### What "Done" Looks Like

- Character personality persists from creation and feeds into narrator prompts (18-1, 18-2)
- Player-introduced world details are canonized into persistent world state (18-3)
- Chases, heists, and escapes use a beat system with 3-5 branching decisions (18-4)
- The narrator uses film grammar transitions — smash cuts, dissolves, montages (18-5) ✅
- Travel scenes are auto-gated: no complication = fast travel, complication = full scene (18-6) ✅
- Rule of Cool power grabs receive ironic genie-wish consequences (18-7) ✅
- Genre packs provide beat vocabularies for action sequences (18-8)
- Narrator prompts include transition type injection based on scene context (18-9) ✅
- Players choose from three creation modes: Quick Start, Guided, or Freeform (18-10)
- Quick Start choices show mechanical previews (18-11)
- Freeform creation maps player concepts to mechanics and lore (18-12)
- Guided creation drives conversational character building (18-13)
- Every character exits creation with faction, NPC, and location anchors (18-14)
- Freeform inventions feed into world-shaping canonization (18-15)

## 2. Dependencies

### Hard Dependencies

| Dependency | Source | Status | Why |
|---|---|---|---|
| GamePromptComposer | Epic 27 | Done | Attention zones and `pacing_hint` provide the injection point for transitions and scene weight |
| World State Agent | Existing | Done | Needs `player_inventions` tracker for Yes, And canonization |
| Combat Agent | Existing | Done | Chase beat system extends or parallels combat resolution |
| Genre Pack Prompts | Existing | Done | Narrator prompts need transition hints and beat vocabularies |
| Trope Engine | Existing | Done | `tension_level` feeds scene weight calculation |

### Soft Dependencies

| Dependency | Source | Status | Why |
|---|---|---|---|
| Combat Pacing PRD | Existing PRD | Partial | `drama_weight` signal feeds scene weight detection |
| Cartography route danger | Existing | Done | Route danger levels inform fast travel gating |
| Audio pipeline | Existing | Done | Transitions could trigger music changes (smash cut = sting) |

## 3. Story Breakdown

### 18-1: Visual Identity Feedback Loop (5pts, P2)

**What:** When SDXL renders a player character, extract visual details and append to character description. Over time, the visual identity stabilizes — each render reinforces the description.

**Implementation touch points:**
- `sidequest/agents/narrator.py` — extract visual details from render prompts
- `sidequest/game/character.py` — `visual_description` field, append/override logic
- `sidequest/game/state.py` — persist visual description across sessions

**ACs:**
- [ ] Render prompts feed visual details back into character data
- [ ] Player corrections ("she doesn't have red hair") override auto-captured details
- [ ] Visual description feeds into future PromptComposer prompts for that character
- [ ] Convergence: 3+ renders of same character produce visually consistent results

---

### 18-2: Personality Extraction from Creation Conversation (5pts, P2)

**What:** During character creation, extract personality traits, backstory, tone preferences from the conversational flow. Persist alongside mechanical data. Feed into narrator prompts.

**Implementation touch points:**
- `sidequest/game/character_builder.py` — extract personality during creation scenes
- `sidequest/game/character.py` — `personality_traits`, `backstory_elements`, `tone_preference` fields
- `sidequest/agents/narrator.py` — include personality context in system prompt

**ACs:**
- [ ] Creation conversation produces personality data alongside mechanical stats
- [ ] Personality data persists in character save
- [ ] Narrator prompt includes personality context for each player character
- [ ] Narration voice matches the character the player actually created

---

### 18-3: Player-Initiated World Building (5pts, P2)

**What:** When a player introduces a world detail (location, object, backstory element), canonize it into persistent world state if it passes the Rule of Cool gate.

**Implementation touch points:**
- `sidequest/agents/world_state.py` — `player_inventions` tracker, promotion logic
- `sidequest/game/state.py` — persist player inventions across sessions
- `sidequest/agents/narrator.py` — reference canonized inventions in future narration

**Promotion Ladder:**
1. **Mentioned** (1 reference) → narrator plays along, not persisted
2. **Referenced** (2 references) → added to session world state
3. **Canonized** (3+ references or NPC engagement) → persistent world state
4. **Landmark** (recurring, plot-relevant) → cartography entry

**ACs:**
- [ ] World state agent tracks player-introduced details with reference counts
- [ ] Details at "Referenced" stage appear in session state
- [ ] Details at "Canonized" stage persist across sessions
- [ ] NPCs can reference canonized details naturally
- [ ] Rule of Cool gate: no mechanical advantage passes without genie-wish consequence

---

### 18-4: Chase Beat System (5pts, P2)

**What:** Replace skill-check-loop chases with branching decision sequences. 3-5 beats per chase, each presenting 2-3 options that use different stats.

**Implementation touch points:**
- `sidequest/agents/combat.py` — new `chase` mode or separate sequence handler
- `sidequest/agents/narrator.py` — beat descriptions fed to narrator
- `sidequest/agents/world_state.py` — track consequences (Heat, faction awareness)
- Genre pack `combat_design.md` — beat vocabulary per genre

**Beat types:** Obstacle, Fork, Escalation, Interference, Climax

**ACs:**
- [ ] Chase sequences resolve in 3-5 beats with player decisions
- [ ] Each beat offers 2-3 options using different stats
- [ ] Beats escalate: obstacle → hazard → interference → climax
- [ ] Environment participates (genre/world cartography informs obstacles)
- [ ] No distance tracking — decisions resolve the chase
- [ ] Consequences persist (Heat, damage, faction awareness)

---

### 18-5: Narrator Cinematography (5pts, P1)

**What:** Teach the narrator film grammar for scene transitions: smash cuts, dissolves, match cuts, cold opens, montages, fades.

**Implementation touch points:**
- Genre pack `prompts.yaml` — add `transition_hints` section to narrator prompt
- `sidequest/game/prompt_composer.py` — compute transition type from scene context
- `sidequest/agents/narrator.py` — respect transition injection

**Transition selection logic:**
- High tension → low tension = dissolve or fade
- Low tension → high tension = smash cut or cold open
- Large time skip = montage or fade to black
- Sensory echo between scenes = match cut or dissolve
- Session start = cold open (in medias res)

**ACs:**
- [ ] Narrator uses at least 3 different transition types per session
- [ ] Smash cuts land mid-action with no bridging narration
- [ ] Montages compress multi-day stretches into 2-3 sentences
- [ ] Cold opens start sessions in medias res
- [ ] No "you walk for a while" transitions — every transition communicates meaning

---

### 18-6: Scene Weight Detection (3pts, P1)

**What:** Auto-gate scenes based on dramatic weight. Below threshold = fast travel. Above threshold = full narration with complications.

**Implementation touch points:**
- `sidequest/game/prompt_composer.py` — `compute_scene_weight()` before narrator invocation
- `sidequest/agents/world_state.py` — complication injection based on route/trope/faction state
- `cartography.yaml` — route danger levels feed scene weight

**Scene weight formula:**
```
scene_weight = max(route_danger, active_trope_tension, faction_territory_flag, player_intent, complication_roll)
```
- `< 0.2` → fast travel ("You arrive. It's raining.")
- `0.2 - 0.5` → brief scene (one complication, one decision)
- `> 0.5` → full scene (multiple beats, full narration)

**ACs:**
- [ ] Travel without complication produces single-sentence arrival
- [ ] Route danger from cartography feeds scene weight
- [ ] Active trope tension feeds scene weight
- [ ] Faction territory crossings flag as potential complications
- [ ] >60% of routine travel is fast-traveled

---

### 18-7: Genie Wish Consequence Engine (3pts, P2)

**What:** When a player's invention crosses the mechanical advantage line, the narrator grants the wish with ironic consequences instead of refusing.

**Implementation touch points:**
- `sidequest/agents/narrator.py` — consequence generation guidance in prompt
- Genre pack `prompts.yaml` — genie wish examples and tone per genre
- `sidequest/agents/world_state.py` — flag items/inventions as "genie-wished" to prevent repeated exploitation

**Consequence categories:**
- **Backfire:** Works once, at the worst moment, on the wrong target
- **Attention:** Works but draws Heat, faction interest, or surveillance
- **Cost:** Works but demands something terrible in return
- **Curse:** Works permanently but with an ironic limitation

**ACs:**
- [ ] Power-grab inventions receive ironic consequences, never flat refusals
- [ ] Consequences are fun (generate laughter, not frustration)
- [ ] Genie-wished items are flagged to prevent repeated exploitation
- [ ] Genre packs provide tone-appropriate consequence examples

---

### 18-8: Beat Vocabulary per Genre Pack (2pts, P2)

**What:** Each genre pack gets a `sequences.yaml` (or section in `combat_design.md`) defining beat types for chases, heists, and escapes with genre-specific obstacles and environments.

**Implementation touch points:**
- Genre pack files — new `sequences.yaml` or extended `combat_design.md`
- `sidequest/agents/combat.py` — load beat vocabulary from genre pack

**Per-genre examples:**
- **Pulp Noir:** Market stalls, rain-slicked cobblestones, narrow bridges, Milieu territory
- **Neon Dystopia:** Franchise border checkpoints, drone pursuit, highway splits, Net interference
- **Low Fantasy:** Forest paths, river crossings, bandit ambushes, weather

**ACs:**
- [ ] Each genre pack has beat vocabulary for at least: chase, escape
- [ ] Beat obstacles reference world cartography (region-specific obstacles)
- [ ] Beat vocabulary loads at genre pack initialization

---

### 18-9: Narrator Transition Prompt Injection (2pts, P1)

**What:** The actual prompt engineering that injects film grammar into narrator system prompts. Makes the transition vocabulary actionable.

**Implementation touch points:**
- `sidequest/game/prompt_composer.py` — inject transition type into narrator prompt
- Genre pack `prompts.yaml` — transition examples per genre voice

**Injection format:**
```
[TRANSITION: smash_cut]
The previous scene ended with: {last_scene_summary}
Begin this scene mid-action. No bridging narration.
```

**ACs:**
- [ ] Transition type computed from scene context and injected into prompt
- [ ] Narrator respects injected transition type in opening narration
- [ ] Genre-specific transition voice (Noir = hard cuts and voice-over; Cyberpunk = glitch cuts)
- [ ] Transition injection is optional — narrator falls back to natural transitions if not injected

### 18-10: Mode Selection UI (2pts, P1)

**What:** Add a mode selection step before the first CharCreationScene. Player chooses Quick Start, Guided, or Freeform. `CreationMode` enum gates which presentation path the builder uses.

**ACs:**
- [ ] Mode selection prompt before first scene
- [ ] Default to Quick Start (backward compatible)
- [ ] Guided/Freeform stub gracefully until implemented

---

### 18-11: Quick Start Previews (3pts, P1)

**What:** Add optional `preview` field to scene choices showing mechanical implications. Client displays on request.

**ACs:**
- [ ] `preview` field on choice model
- [ ] Low fantasy genre pack has previews for key choices
- [ ] Preview supplements atmospheric text, doesn't replace it

---

### 18-12: Freeform Creation Agent (5pts, P1)

**What:** LLM agent (Claude subprocess) that takes freeform character description and maps to closest mechanical archetype + lore connections. Explains each connection. Flags inventions for canonization.

**ACs:**
- [ ] Freeform concept maps to valid Character
- [ ] Lore connections reference existing world elements
- [ ] Inventions flagged for 18-3 canonization
- [ ] Conlang names used for all invented entities
- [ ] Power grabs flagged with genie-wish notes

---

### 18-13: Guided Creation Agent (5pts, P2)

**What:** LLM agent driving back-and-forth character creation dialogue. System proposes, player reacts. Maps conversation to scene choices. Converges within 8-12 exchanges.

**ACs:**
- [ ] Conversational flow covers all required scenes
- [ ] Player reactions adjust choice mapping
- [ ] Summary presented before build
- [ ] Rich personality data extracted from conversation

---

### 18-14: Lore Hook Weaving (3pts, P1)

**What:** Validate every character exits creation with minimum anchors: 1 faction, 1 NPC, 1 location. Prompt for missing anchors if needed.

**ACs:**
- [ ] Anchor validation at build() time
- [ ] Missing-anchor follow-up prompt
- [ ] Freeform inventions count as valid anchors
- [ ] All three modes produce anchored characters

---

### 18-15: World-Shaping Integration (2pts, P2)

**What:** Wire Mode 3 freeform inventions into 18-3's canonization ladder at Referenced stage (skipping Mentioned). Character creation is the first world-shaping opportunity.

**ACs:**
- [ ] Freeform inventions enter world state at Referenced stage
- [ ] Metadata includes player ID and source: "character_creation"
- [ ] Narrator sees inventions from first turn

---

## 4. Implementation Order

**Recommended sequence (dependencies flow downward):**

### Done
1. ~~**18-9** Transition prompt injection (P1, 2pts)~~ ✅
2. ~~**18-6** Scene weight detection (P1, 3pts)~~ ✅
3. ~~**18-5** Narrator cinematography (P1, 5pts)~~ ✅
4. ~~**18-7** Genie wish engine (P2, 3pts)~~ ✅

### Remaining — Narrative Experience
5. **18-2** Personality extraction (P2, 5pts) — independent
6. **18-1** Visual identity feedback (P2, 5pts) — independent
7. **18-3** Player world building (P2, 5pts) — needs world state agent changes
8. **18-8** Beat vocabulary (P2, 2pts) — can parallel 18-3
9. **18-4** Chase beat system (P2, 5pts) — needs 18-8

### Remaining — Three-Mode Creation
10. **18-10** Mode selection UI (P1, 2pts) — gate for all modes
11. **18-11** Quick Start previews (P1, 3pts) — depends on 18-10
12. **18-12** Freeform creation agent (P1, 5pts) — depends on 18-10
13. **18-14** Lore hook weaving (P1, 3pts) — depends on 18-10, validates all modes
14. **18-13** Guided creation agent (P2, 5pts) — depends on 18-10
15. **18-15** World-shaping integration (P2, 2pts) — depends on 18-3 + 18-12

**Total: 55 points across 15 stories (13 pts done, 42 pts remaining).**

## 5. Design Lineage

- **MUSH tradition** — collaborative world-building, player creativity absorbed into persistent state
- **Hitchcock** — "Drama is life with the dull bits cut out"
- **Film grammar** — transitions communicate meaning; the narrator has a cinematographic vocabulary
- **Tabletop DM instincts** — fast travel boring routes, linger on tension, improvise when surprised
- **RPG chase dissatisfaction** — every system from D&D to Cyberpunk RED gets chases wrong by simulating physics instead of cinema
- **Three player archetypes** — frozen (guardrails), tweaker (guidance + control), anarchist (freedom + hooks). All paths converge on the same Character output
