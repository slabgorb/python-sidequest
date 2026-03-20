# Procedural Generation — Legacy Code Inventory & Integration Research

## 1. Executive Summary

Keith (GitHub: [slabgorb](https://github.com/slabgorb)) has 13+ years of procedural generation work spanning 6 languages (Objective-C, Ruby, CoffeeScript, Swift, Go, Python) across 10 repositories. The work converges on a single theme: generating consistent, interconnected RPG worlds — names, populations, geography, history, and heraldry — so that a game master can improvise without breaking verisimilitude.

The most mature implementation is **gotown** (Go, 305 commits, 2017–2023), which unifies population simulation, cartography, timeline, naming, and heraldry into a single system. The simplest drop-in is **fantasy-language-maker** (Python, 11 stars, already Python 3), a ~100-line Markov chain word generator.

These systems solve a problem that LLMs alone cannot: **structural consistency across a world**. An LLM can invent a name, but it can't ensure that name follows the same phonemic rules as every other name in that culture, or that two siblings share genetic traits, or that a map's topology is geometrically valid. The legacy code provides the deterministic scaffolding that agents can narrate around.

## 2. Repository Inventory

### 2.1 fantasy-language-maker

| Field | Value |
|-------|-------|
| **Language** | Python 3 (100%) |
| **Created** | April 2011 |
| **Last pushed** | February 2024 |
| **Stars** | 11 |
| **Commits** | ~20 |
| **Maturity** | Production-ready (small scope) |

**Purpose:** Character-level Markov chain generator that consumes text corpora (Project Gutenberg sources) and produces fantasy words that "sound like" the source language. Maps generated words against a real English dictionary to create fantasy↔English glossaries.

**Core algorithm:** Markov chain with configurable lookback (`-l` flag). Trains on character transition probabilities from corpus text. Generates candidate words, filters against dictionary for glossary mapping.

**Key files:**
- `markovchain.py` — Core chain implementation (~100 lines)
- `markov` — CLI entry point
- `corpus/` — Sample training corpora
- `dictionary.txt`, `small_dict.txt` — English reference dictionaries

**What makes it valuable:** Already Python 3. Tiny, self-contained, well-tested over 13 years of iteration. The corpus-based approach means genre packs can ship their own language flavor by including different training texts.

---

### 2.2 gotown

| Field | Value |
|-------|-------|
| **Language** | Go (98.5%), JavaScript (1.3%) |
| **Created** | April 2017 |
| **Last pushed** | November 2023 |
| **Stars** | 0 |
| **Commits** | 305 |
| **Maturity** | Production (comprehensive, most evolved) |

**Purpose:** Comprehensive procedural town and population simulator. The culmination of 5 earlier implementations. Generates interconnected NPCs with genetics, family trees, cultural naming conventions, heraldry, terrain maps, and timelines.

**Key packages and data structures:**

#### `inhabitants/being`
Full NPC model. A `Being` has species, culture, genetics (chromosome system), family relationships (parents, children, spouse), physical appearance derived from genes, personality traits, and a name generated from cultural templates.

#### `inhabitants/culture`
Defines cultural parameters that shape population behavior:
- **8 marital strategies:** monogamy, polygyny, polyandry, group marriage, walking marriage, line marriage, ghost marriage, endogamy
- **Naming conventions:** Template-based patterns like `"{given_name} {patronymic} of {adjective} {noun}"`
- **Social rules:** Who can marry whom, inheritance patterns, family structure

#### `inhabitants/genetics`
Chromosome → Gene → Trait system:
- Chromosomes carry genes with dominant/recessive alleles
- Gene expression determines physical traits (appearance, size, coloring)
- Children inherit from parents with crossover and mutation
- "Children resemble parents" is genetically enforced, not narratively asserted

#### `inhabitants/species`
Defines biological parameters:
- Age demographics (child/adolescent/adult/elder thresholds)
- Gender definitions (not hardcoded to binary)
- Lifespan distributions
- Compatible species for cross-species populations

#### `words/`
Dictionary + template pattern system:
- Word lists by category (adjectives, nouns, given names, family names)
- Template patterns: `"{given_name} {patronymic} of the {adjective} {noun}"`
- Culture-specific word pools feed into templates
- Produces internally consistent naming across an entire population

#### `locations/`
Hierarchical area system: nation → region → town → dwelling. Each location has coordinates, properties, and containment relationships.

#### `mapper/`
Voronoi-based terrain generation:
- Voronoi diagrams with Lloyd relaxation for natural-looking cell distribution
- Height map generation for terrain (mountains, valleys, coasts)
- Biome assignment based on elevation and moisture
- Renders to visual output

#### `timeline/`
Tick-based chronology engine:
- World advances in discrete ticks
- Events register callbacks (births, deaths, marriages, conflicts)
- Historical record accumulates over simulated time
- NPCs age, relationships form and dissolve

#### `heraldry/`
Procedural coat of arms generation:
- Escutcheon shapes (shield outlines)
- Field divisions (per pale, per fess, quarterly, etc.)
- Charges (lions, eagles, swords, stars — SVG-based)
- Tinctures (colors following heraldic rules: metal on color, color on metal)
- Renders to PNG and SVG

#### `web/`, `persist/`
Web interface (Go HTTP handlers) and data persistence layer. Infrastructure code, less relevant for sidequest integration.

---

### 2.3 town-o-matic

| Field | Value |
|-------|-------|
| **Language** | Ruby (100%) |
| **Created** | May 2013 |
| **Last pushed** | August 2023 |
| **Stars** | 0 |
| **Commits** | 70 |
| **Maturity** | Archived (superseded by gotown) |

**Purpose:** Ruby gem for instant RPG town generation. Published as a gem (`townomatic`). Earlier, simpler version of the population simulation.

**Key classes:**
- `Being` — NPC model with traits
- `Family::Member` — Family relationship tracking
- `Town` — Container for population and dwellings
- `Dwelling` — Physical structures
- `Language::Corpus` — Markov chain name generation (predecessor to fantasy-language-maker)
- `Language::Words` — Word list management

**Value for sidequest:** Reference implementation only. The algorithms evolved significantly in gotown. Useful for understanding the design lineage.

---

### 2.4 populinator-0

| Field | Value |
|-------|-------|
| **Language** | Ruby (57%), JavaScript (39%), CoffeeScript (4%) |
| **Created** | May 2012 |
| **Last pushed** | August 2023 |
| **Stars** | 1 |
| **Commits** | 497 |
| **Maturity** | Archived (prototype, superseded) |

**Purpose:** Sinatra web app + MongoDB for genetic population simulation. The earliest implementation of the "children resemble parents" concept using hex color codes for genetic representation.

**Key innovation:** Demonstrated that genetic inheritance could produce visually consistent family resemblance in generated NPCs — the core insight that drove all subsequent versions.

**Value for sidequest:** Historical reference only. The genetic simulation concept was refined through 4 subsequent implementations before reaching its final form in gotown.

---

### 2.5 maze-maker

| Field | Value |
|-------|-------|
| **Language** | Ruby (100%) |
| **Created** | February 2013 |
| **Last pushed** | October 2015 |
| **Stars** | 0 |
| **Commits** | ~15 |
| **Maturity** | Prototype |

**Purpose:** Procedural maze/dungeon generator using Prim's algorithm. Outputs images via ImageMagick. Configurable dimensions, colors, complexity, and density.

**Key features:**
- Algorithm selection (default: Prim's)
- Roman numeral room numbering
- Customizable visual output (colors, unit size)
- Reproducible generation via random seed

**Value for sidequest:** Dungeon generation could feed the combat agent and narrator with spatial layouts. Lower priority than population and cartography systems.

---

### 2.6 Reference-Only Repositories

| Repo | Language | Created | Purpose | Notes |
|------|----------|---------|---------|-------|
| `lango` | Go | Dec 2016 | Go port of fantasy-language-maker | 3 commits, minimal. Superseded by Python version. |
| `dialector` | Objective-C | Dec 2013 | iOS Markov chain word generator | 6 commits. Earliest language generator. Historical only. |
| `townomatic` | CoffeeScript/CSS/HTML | Sep 2015 | Web-based town generator | 160 commits. Browser UI for population sim. |
| `steading-o-matic` | CoffeeScript/HTML/CSS | Nov 2015 | Town generator variant | 127 commits. Similar to townomatic. |
| `Steadingomatic` | Swift | Feb 2016 | iOS town generator | 29 commits. Swift port, brief experiment. |

These repos represent intermediate evolutionary steps. Their algorithms are fully captured (and improved) in gotown.

## 3. Evolution Timeline

```
LANGUAGE GENERATION
───────────────────────────────────────────────────────────────────────
2013  dialector (ObjC)        iOS app, Markov chains on text blocks
  │
2013  town-o-matic (Ruby)     Language::Corpus module within town gem
  │
2016  lango (Go)              Standalone Go port, 3 commits
  │
2011→2024  fantasy-language-maker (Python)  ★ CURRENT — longest-lived repo
                              Markov chains, Project Gutenberg corpora
                              Already Python 3. Drop-in ready.

POPULATION SIMULATION
───────────────────────────────────────────────────────────────────────
2012  populinator-0 (Ruby)    Sinatra + MongoDB. Hex-code genetics.
  │                           "Children resemble parents." 497 commits.
  │
2013  town-o-matic (Ruby)     Being, Family::Member, Town, Dwelling.
  │                           Published as gem. 70 commits.
  │
2015  townomatic (CS)         Browser UI. 160 commits.
  │
2015  steading-o-matic (CS)   Variant. 127 commits.
  │
2016  Steadingomatic (Swift)  iOS port. 29 commits. Brief experiment.
  │
2017→2023  gotown (Go)        ★ CURRENT — most comprehensive.
                              305 commits. Full NPC model: culture,
                              genetics, family, species, naming,
                              heraldry, cartography, timeline.
```

**Key insight:** The population simulation was rewritten 6 times across 4 languages over 11 years. Each version refined the core model. gotown represents the accumulated design knowledge — it's not a first draft in Go, it's a sixth-generation system.

## 4. Integration Analysis

### 4.1 Language / Name Generation

| Dimension | Assessment |
|-----------|------------|
| **Source** | `fantasy-language-maker` (Python) |
| **What it gives sidequest** | Phonemically consistent fantasy words for NPC names, place names, item names, spell names, creature names. Each genre pack ships corpus files that define the "sound" of its world. The narrator and NPC agents use generated words instead of improvising names that drift stylistically. |
| **Integration effort** | **Drop-in.** Already Python 3. Core is ~100 lines. Wrap in a class, add type hints, expose as `sidequest/procgen/language.py`. |
| **Priority** | **Core loop.** Name consistency is immediately noticeable. Every NPC interaction, every location reveal, every item discovery benefits. |
| **Target location** | `sidequest/procgen/language.py` |
| **Genre pack integration** | `genre_packs/{pack}/corpus/` directory with `.txt` training files. `genre.yaml` references corpus files and configurable lookback depth. |
| **Dependencies** | None. Self-contained. |

### 4.2 Template Naming System

| Dimension | Assessment |
|-----------|------------|
| **Source** | `gotown/words/` (Go) |
| **What it gives sidequest** | Culture-specific name patterns: `"{given_name} {patronymic} of the {adjective} {noun}"` vs. `"{clan_name} {given_name}"` vs. `"{title} {family_name}"`. Combined with the Markov generator (4.1), this produces names that are both phonemically consistent AND structurally correct for their culture. |
| **Integration effort** | **Medium port.** The template engine is simple string interpolation with word-list lookups. The complexity is in defining good word lists and templates per culture. ~200-400 lines of Python. |
| **Priority** | **Core loop.** Templates give names cultural structure that raw Markov output lacks. "Kael'thar son of Morveth of the Grey Mountains" tells you about the culture just from its form. |
| **Target location** | `sidequest/procgen/naming.py` |
| **Genre pack integration** | `genre_packs/{pack}/cultures/` with YAML definitions: word lists, name templates, cultural parameters. |
| **Dependencies** | Language generator (4.1) for word pool generation. |

### 4.3 Population Simulation

| Dimension | Assessment |
|-----------|------------|
| **Source** | `gotown/inhabitants/` (Go) — `being`, `culture`, `genetics`, `species` packages |
| **What it gives sidequest** | Pre-generated, internally consistent populations where NPCs have family relationships, genetic traits, cultural affiliations, and life histories. The NPC agent gets a character sheet that includes "daughter of the blacksmith, takes after her mother's build, married into the merchant family" — not because the LLM invented it on the spot, but because the population simulation computed it deterministically. |
| **Integration effort** | **Medium-large port.** The genetics system (chromosome/gene/trait) is ~500 lines. Culture definitions with 8 marital strategies are ~300 lines. The Being model with family relationships is ~400 lines. Total: ~1200-1500 lines of Python, plus YAML configuration. |
| **Priority** | **Enrichment.** Powerful but not blocking the core game loop. The NPC agent can improvise relationships today — this gives it better scaffolding. Best introduced after naming (4.1, 4.2) is working. |
| **Target location** | `sidequest/procgen/population.py` (or `sidequest/procgen/population/` package if complexity warrants) |
| **Genre pack integration** | Species definitions, cultural parameters, and marital strategies as YAML in `genre_packs/{pack}/species/` and `genre_packs/{pack}/cultures/`. |
| **Dependencies** | Naming system (4.2) for NPC names. Language generator (4.1) transitively. |

### 4.4 Cartography / Mapping

| Dimension | Assessment |
|-----------|------------|
| **Source** | `gotown/mapper/` (Go) |
| **What it gives sidequest** | Voronoi-based terrain maps with Lloyd relaxation, height maps, and biome assignment. Directly addresses Epic 28 (World Cartography) which currently has no procedural generation — the PRD describes the *need* for world topology but doesn't specify how terrain is generated. |
| **Integration effort** | **Medium port.** Python has `scipy.spatial.Voronoi` for the geometric core. Lloyd relaxation is a standard iterative algorithm. Height map generation and biome assignment are straightforward. The Go implementation provides tested parameters (relaxation iterations, height noise, biome thresholds). ~600-800 lines of Python. |
| **Priority** | **Core loop (for Epic 28).** When world cartography ships, procgen maps are the foundation. Without them, maps must be hand-authored per genre pack — which doesn't scale. |
| **Target location** | `sidequest/procgen/cartography.py` |
| **Genre pack integration** | Terrain parameters (mountain density, water ratio, biome distribution) in `genre.yaml`. Genre packs define what their world *looks like*; the cartographer generates geometry that matches. |
| **Dependencies** | `scipy` for Voronoi computation. `numpy` for height maps. Both are standard scientific Python. |

### 4.5 Timeline / Chronology

| Dimension | Assessment |
|-----------|------------|
| **Source** | `gotown/timeline/` (Go) |
| **What it gives sidequest** | Tick-based world history engine. Events (births, deaths, marriages, wars, natural disasters) accumulate over simulated time. The world state agent gets a pre-computed history to reference — "the famine of year 412" isn't improvised, it's in the timeline with causes and consequences. |
| **Integration effort** | **Medium port.** The tick engine is simple (advance time, fire callbacks). The complexity is in defining meaningful event types and their causal chains. ~300-500 lines of Python for the engine; event definitions grow with genre packs. |
| **Priority** | **Enrichment.** Adds depth to the world state agent's context. Not critical for the core loop but transforms "this town has a history" from assertion to data. |
| **Target location** | `sidequest/game/timeline.py` |
| **Genre pack integration** | Event type definitions, historical era templates, and probability distributions in genre pack YAML. |
| **Dependencies** | Population simulation (4.3) if timeline events involve NPCs. Can operate independently with simpler event types. |

### 4.6 Heraldry

| Dimension | Assessment |
|-----------|------------|
| **Source** | `gotown/heraldry/` (Go) |
| **What it gives sidequest** | Procedural coats of arms: escutcheon shapes, field divisions, charges (SVG), tinctures following heraldic rules. Families, factions, and locations get unique, rule-compliant heraldic identifiers. |
| **Integration effort** | **Medium port.** SVG generation in Python is straightforward. The heraldic rule system (tincture rules, charge placement) is ~400-600 lines. Charge artwork (SVG paths) needs to be ported as data files. |
| **Priority** | **Stretch goal.** Beautiful for low fantasy and medieval genre packs. Not core loop. Best value when combined with population simulation (faction/family heraldry). |
| **Target location** | `sidequest/procgen/heraldry.py` |
| **Genre pack integration** | Genre-appropriate charge sets, tincture palettes, and escutcheon styles in `genre_packs/{pack}/heraldry/`. |
| **Dependencies** | SVG rendering library (e.g., `svgwrite`). Population simulation (4.3) for family/faction assignment. |

### 4.7 Maze / Dungeon Generation

| Dimension | Assessment |
|-----------|------------|
| **Source** | `maze-maker` (Ruby) |
| **What it gives sidequest** | Procedural dungeon layouts using Prim's algorithm. Room numbering, configurable complexity, reproducible seeds. Could feed the combat agent with spatial context for dungeon encounters. |
| **Integration effort** | **Medium port.** Prim's maze generation is well-documented and has many Python implementations. The value is in the specific parameterization for RPG use. ~200-400 lines. |
| **Priority** | **Enrichment.** Useful for dungeon-crawl scenarios but not all genres need dungeons. Genre-pack-specific value. |
| **Target location** | `sidequest/procgen/dungeons.py` (future) |
| **Dependencies** | None for generation. Image output would need `Pillow` or similar. |

## 5. Recommended Epic Structure

### Epic: Procedural Name Generation

**Scope:** Language generator + template naming system (subsystems 4.1 and 4.2).

**Why one epic:** Names are the most immediately visible procgen output. Every NPC interaction, location reveal, and item discovery uses names. The language generator and naming templates are tightly coupled — templates consume words from the generator.

**Stories:**
1. Port `fantasy-language-maker` core to `sidequest/procgen/language.py` with type hints and Pydantic config
2. Define corpus file format and genre pack integration (`genre_packs/{pack}/corpus/`)
3. Port `gotown/words/` template system to `sidequest/procgen/naming.py`
4. Define culture naming templates in genre pack YAML format
5. Wire language + naming into NPC agent (name generation on NPC creation)
6. Wire into world state agent (place names, faction names)
7. Wire into narrator agent (consistent use of generated names in prose)
8. Ship `low_fantasy` genre pack with corpus files and culture definitions

**Integration points:** NPC agent, world state agent, narrator agent, character creation.

---

### Epic: NPC Population Engine

**Scope:** Culture, genetics, family trees, species (subsystem 4.3). Optionally includes timeline (4.5).

**Why one epic:** The population subsystems are deeply interconnected — genetics depends on species, family formation depends on culture's marital strategy, naming depends on culture templates. They must ship together to be useful.

**Stories:**
1. Port species model to `sidequest/procgen/population.py` (age demographics, gender, lifespan)
2. Port genetics system (chromosome/gene/trait with inheritance and mutation)
3. Port culture model (marital strategies, social rules)
4. Port Being model (NPC with genetics, family, culture)
5. Population generator: create N interconnected NPCs for a location
6. Define species/culture YAML format for genre packs
7. Wire into NPC agent (generated NPCs as agent context)
8. Wire into world state agent (population as world state data)
9. Ship `low_fantasy` species (human, dwarf, elf) and cultures
10. *(Optional)* Port timeline engine for world history generation

**Integration points:** NPC agent, world state agent, character creation (player species/culture selection).

**Dependency:** Requires Name Generation epic to be complete (or at least stories 1-4).

---

### Integration with Existing Epics

#### Epic 28: World Cartography
Cartography subsystem (4.4) maps directly to Epic 28's needs. The cartography PRD describes the need for world topology but doesn't specify terrain generation. Recommended:
- Add procgen cartography as stories within Epic 28 rather than a separate epic
- Stories: Voronoi terrain generation, height maps, biome assignment, genre pack terrain parameters
- The procgen cartographer generates the *geometry*; Epic 28's world graph provides the *game mechanics* (adjacency, travel, fog of war)

#### Epic 26: Genre Alignment Axes
Genre axes (Epic 26) control tone; procgen controls content. They're complementary:
- A "grimdark" axis setting might increase the probability of war events in the timeline
- A "comedic" axis might select sillier word pools for the name generator
- Culture definitions could include axis-sensitive variants (e.g., marriage customs that shift with a "traditionalist↔progressive" axis)

This integration is a stretch goal — procgen should work with static genre packs first, then layer axis sensitivity on top.

---

### Stretch Epics (Future)

- **Heraldry System** (4.6): Best paired with the population engine. When factions and noble families exist as data, heraldry gives them visual identity. Low priority but high flavor value for medieval/fantasy genre packs.
- **Dungeon Generation** (4.7): Genre-specific. Valuable for dungeon-crawl packs, less so for political intrigue or wilderness exploration. Could be a single story within a genre pack epic.

## 6. Technical Considerations

### Language and Typing
All ports target Python 3.11+ with:
- Type hints throughout (PEP 484+)
- Pydantic models for configuration and data transfer objects
- Dataclasses for internal domain objects where Pydantic validation overhead isn't needed
- Enums for closed sets (marital strategies, tincture types, biome types)

### Genre Pack Integration
Procgen configuration lives in genre packs as YAML:
- `corpus/` — Training text files for language generation
- `cultures/` — Naming templates, word lists, marital strategies, social rules
- `species/` — Age demographics, gender definitions, genetic trait pools
- `terrain/` — Mountain density, water ratio, biome distribution parameters
- `heraldry/` — Charge SVGs, tincture palettes, escutcheon styles (stretch)

The `GenrePackLoader` already validates and loads YAML into Pydantic models. New procgen config extends this existing pattern.

### Performance
Procgen must not block the game loop:
- **Language generation:** Microseconds per word. No concern.
- **Name template resolution:** Microseconds. No concern.
- **Population generation:** Seconds for a town of ~100 NPCs. Run at session start or location discovery, not per-turn. Cache results in `GameState`.
- **Cartography:** Voronoi + Lloyd relaxation is O(n log n) per iteration. For game-scale maps (~100-500 cells), sub-second. Run once at world generation.
- **Timeline:** Linear in tick count. Pre-compute at session start. Incremental updates per turn are trivial.

None of these should approach the game loop's latency budget. The bottleneck remains LLM response time, not procgen computation.

### The Core Loop Test
> Does this give an agent something it couldn't just improvise?

| Subsystem | Passes? | Why |
|-----------|---------|-----|
| Language gen | **Yes** | LLMs can invent names but can't maintain phonemic consistency across hundreds of names in a world. |
| Template naming | **Yes** | Cultural name structure (patronymics, clan names, titles) drifts when improvised over a session. |
| Population/genetics | **Yes** | Family resemblance, inheritance, and cultural consistency across a population are impossible to improvise reliably. |
| Cartography | **Yes** | Geometric validity (Voronoi cells, height map continuity, biome coherence) requires computation, not narration. |
| Timeline | **Marginal** | LLMs can improvise history, but consistency across references degrades. Timeline provides a single source of truth. |
| Heraldry | **Yes** | Heraldic rules (tincture constraints, charge placement) are formal systems that LLMs approximate poorly. |
| Maze generation | **Yes** | Spatial layouts with guaranteed solvability require algorithms, not prose. |

### Porting Strategy
The Go→Python port of gotown is the largest effort. Recommended approach:
1. **Don't transliterate.** Go's interfaces and goroutines don't map to Python idioms. Redesign the API surface for Python while preserving the algorithms and data models.
2. **Start with data models.** Define Pydantic/dataclass models for Species, Culture, Being, Gene, Chromosome, Trait first. The models are the contract; implementation follows.
3. **Test with gotown's test cases.** The Go tests encode expected behavior. Port test expectations (not test infrastructure) to pytest as the specification.
4. **Ship incrementally.** Language gen → naming templates → population → cartography. Each layer adds value independently.
