# ADR: RAG-Based Lore Retrieval for Game Agent Prompts

**Author:** Architect Agent
**Date:** 2026-03-19
**Status:** Proposed
**Deciders:** Keith, Architect
**Related:** `docs/game-prompt-composer-design.md` (Prompt Composer Design)

## Context

All lore content is statically injected into every agent's system prompt at init time. The low_fantasy genre pack alone contributes:

| Lore Section | Est. Tokens | Injected Into |
|-------------|-------------|---------------|
| History (~300 words) | ~100 | All 4 agents |
| Cosmology (~120 words) | ~40 | All 4 agents |
| Geography (~140 words) | ~45 | All 4 agents |
| Factions (4 entries) | ~80 | NPC agent only |
| **Total per agent** | **~185-265** | |
| **Total across agents** | **~810** | |

This content is mostly irrelevant on any given turn. When the player is haggling in a tavern, the full history of the Sundering and the cosmology of spirit worship are wasting tokens in the attention valley. Worse: as genre packs grow (more factions, deeper lore, regional detail), this static dump grows linearly and pushes useful content deeper into the valley.

## Decision

Replace static lore injection with **retrieval-augmented generation** — pull in only the lore fragments relevant to the current scene, turn, and agent.

## What Stays Static vs. What Moves to RAG

### Stays in System Prompt (always present)

These are small, identity-defining fragments that orient the model to the world:

| Content | Why it stays | Est. tokens |
|---------|-------------|-------------|
| `world_name` ("The Shattered Reach") | Every response needs this | 5 |
| 1-2 sentence setting summary | Anchors tone and genre truth | 20 |
| Genre tone from `prompts.yaml` | Identity — who this agent is | ~50 |

**Total static lore: ~75 tokens** (down from ~185-265 per agent)

### Moves to RAG (retrieved per-turn)

| Content | Retrieval Trigger |
|---------|-------------------|
| History paragraphs | Player mentions historical events, landmarks, ruins |
| Cosmology | Player encounters magic, temples, spirits, priests |
| Geography (regions) | Player travels, asks about distances, or enters new area |
| Faction details | Player interacts with faction members or hears faction names |
| NPC backstories | Player talks to or asks about specific NPCs |
| Established lore (from `lore_established` in game state) | Player revisits locations or references past events |

## Retrieval Strategy Options

### Option A: Keyword/Tag-Based Retrieval (Recommended for V1)

Lore fragments are tagged with keywords at authoring time. The retriever does exact/fuzzy keyword matching against the current turn context.

**Lore fragment format:**
```yaml
fragments:
  - id: "history-sundering"
    tags: ["sundering", "civil war", "iron accord", "kingdom", "collapse"]
    locations: ["heartland", "capital"]  # optional location affinity
    content: >-
      Three generations ago, the kingdom shattered in civil war...
    tokens: 45

  - id: "faction-ashen-veil"
    tags: ["ashen veil", "magic", "sorcery", "arcane", "mages"]
    content: >-
      The Order of the Ashen Veil are hunted practitioners...
    tokens: 30
```

**Retrieval logic:**
```python
def retrieve_lore(
    player_input: str,
    game_state: GameState,
    fragments: list[LoreFragment],
    budget_tokens: int = 200,
) -> list[LoreFragment]:
    """Retrieve lore fragments relevant to this turn.

    Scoring:
    1. Keyword matches in player_input (+3 per match)
    2. Location affinity — fragment.locations ∩ game_state.location (+2)
    3. NPC name match — fragment tags ∩ NPCs in scene (+2)
    4. Recency — fragment was retrieved in last 3 turns (-1, avoid repetition)

    Returns fragments sorted by score, truncated to budget_tokens.
    """
```

**Pros:** Fast, deterministic, no external dependencies, easy to debug. Authors control what matches.
**Cons:** Requires manual tagging. Misses semantic connections ("the old war" won't match tag "sundering").

### Option B: Embedding-Based Retrieval (V2)

Lore fragments are embedded at load time. Each turn, the player input + scene context is embedded and nearest-neighbor searched.

```python
class EmbeddingLoreRetriever:
    def __init__(self, fragments: list[LoreFragment], model: str = "voyage-3"):
        self._index = self._build_index(fragments)

    def retrieve(self, query: str, top_k: int = 5) -> list[LoreFragment]:
        query_embedding = embed(query)
        return self._index.search(query_embedding, top_k)
```

**Pros:** Catches semantic connections. No manual tagging needed.
**Cons:** Requires embedding API or local model. Adds latency (~50-200ms). Non-deterministic — harder to debug. Overkill for the current lore corpus (~2400 words).

### Option C: Scene-Graph Proximity (V2+)

Build a graph: `Location → [nearby lore]`, `NPC → [associated lore]`, `Quest → [related lore]`. Retrieval walks the graph from the current game state.

**Pros:** Leverages existing game state topology. Stable and predictable.
**Cons:** Requires maintaining the graph. More authoring overhead than tags.

### Recommendation

**V1: Keyword/tag-based.** The lore corpus is small enough (~60 fragments for a rich genre pack) that keyword matching is sufficient and avoids external dependencies. The tagging doubles as documentation for genre pack authors.

**V2: Add embedding retrieval** when lore corpora grow beyond ~200 fragments or when user-generated lore makes manual tagging impractical. The retriever interface is the same — swap implementation, not integration.

## Composer Integration

The prompt composer design (see `game-prompt-composer-design.md`) defines a `lore` section in the VALLEY zone. With RAG, this section becomes a **dynamic slot**:

```python
# In GamePromptComposer.compose_turn_message()

class GamePromptComposer:
    def __init__(self, genre_pack, lore_retriever=None):
        self._lore_retriever = lore_retriever or StaticLoreRetriever(genre_pack)

    def compose_turn_message(self, agent_name, player_input, game_state):
        sections = []

        # ... identity, guardrails, soul, genre sections (static) ...

        # Lore section — dynamic via retriever
        lore_fragments = self._lore_retriever.retrieve(
            player_input=player_input,
            game_state=game_state,
            agent_name=agent_name,
            budget_tokens=200,
        )
        if lore_fragments:
            lore_text = self._format_lore_fragments(lore_fragments)
            sections.append(PromptSection(
                name="lore",
                category="genre",
                zone="valley",
                content=lore_text,
                source="rag",
            ))

        # ... game_state, character_context, self-check, user_input ...
```

### Retriever Interface

```python
from abc import ABC, abstractmethod

class LoreRetriever(ABC):
    """Interface for lore retrieval — static or RAG."""

    @abstractmethod
    def retrieve(
        self,
        player_input: str,
        game_state: GameState,
        agent_name: str,
        budget_tokens: int = 200,
    ) -> list[LoreFragment]:
        ...

class StaticLoreRetriever(LoreRetriever):
    """Current behavior — returns all lore always. Drop-in default."""

    def retrieve(self, player_input, game_state, agent_name, budget_tokens=200):
        return self._all_fragments  # same as today

class KeywordLoreRetriever(LoreRetriever):
    """V1 RAG — keyword/tag matching."""

    def retrieve(self, player_input, game_state, agent_name, budget_tokens=200):
        scored = self._score_fragments(player_input, game_state)
        return self._select_within_budget(scored, budget_tokens)
```

The composer doesn't know or care which retriever it's using. The interface is the same.

## Token Budget Analysis

### Current Cost (Static)

```
Per agent (narrator):
  History:    ~100 tokens
  Cosmology:  ~40 tokens
  Geography:  ~45 tokens
  Total:      ~185 tokens in attention valley

Across 4 agents (per session init):
  ~810 tokens of static lore
```

### With RAG (Dynamic)

```
Per agent per turn:
  Static setting anchor:  ~75 tokens (always present)
  Retrieved fragments:    0-200 tokens (only when relevant)
  Typical turn:           ~75 + ~60 = ~135 tokens

Savings per agent:
  Best case (no lore relevant): 185 → 75 = 110 tokens saved (59%)
  Typical case:                 185 → 135 = 50 tokens saved (27%)
  Worst case (all lore relevant): same as today, no regression
```

The savings compound as genre packs grow. A pack with 5000 words of lore would save ~400 tokens per agent per turn in the typical case.

### Attention Quality Improvement

More important than token savings: **the lore that IS retrieved lands in a higher-quality attention position** because there's less valley content competing. With 50 tokens of relevant lore instead of 185 of everything, the relevant fragment gets a better attention score simply by occupying less of the valley.

## Genre Pack Migration

### Current format (`lore.yaml`):
```yaml
world_name: "The Shattered Reach"
history: >-
  Three generations ago, the kingdom shattered in civil war...
cosmology: >-
  The gods, if they ever existed...
geography: >-
  The Shattered Reach sprawls across...
factions:
  - name: "Merchant Consortium"
    description: "A loose alliance..."
    disposition: wary
```

### RAG format (`lore.yaml` — backwards compatible):
```yaml
world_name: "The Shattered Reach"
setting_anchor: >-
  A post-civil-war frontier where petty lords, merchant
  cartels, and dying magic vie for control of a fractured land.

# Old fields kept for backwards compatibility (StaticLoreRetriever uses them)
history: >-
  Three generations ago...

# New: tagged fragments for KeywordLoreRetriever
fragments:
  - id: "history-sundering"
    tags: ["sundering", "civil war", "iron accord"]
    locations: ["heartland"]
    content: >-
      Three generations ago, the kingdom shattered in civil war.
      The Iron Accord that ended it is fragile — a truce, not a peace.

  - id: "cosmology-dying-magic"
    tags: ["magic", "gods", "spirits", "arcane"]
    content: >-
      The gods, if they ever existed, are silent now. Magic is a fading
      ember. Those who practice it draw from something that feels like
      it's running out.

  - id: "geo-heartland"
    tags: ["heartland", "farmland", "capital", "central"]
    locations: ["heartland"]
    content: >-
      The heartland is fertile river-valley farmland, scarred by old
      battlefields. The ruined capital sits at its center.

  - id: "faction-ashen-veil"
    tags: ["ashen veil", "magic", "mages", "sorcery", "hunted"]
    content: >-
      The Order of the Ashen Veil are hunted practitioners of the old
      arts, operating from hidden sanctuaries. Most people fear and
      hate them.
    disposition: hostile

factions:
  - name: "Merchant Consortium"
    description: "A loose alliance..."
    disposition: wary
```

**Backwards compatibility:** If `fragments` is absent, `StaticLoreRetriever` falls back to the old behavior (inject everything). Existing genre packs work unchanged.

## Migration Path

### Phase 1: Retriever Interface (with Composer Phase 1)

1. Define `LoreRetriever` ABC and `LoreFragment` dataclass
2. Implement `StaticLoreRetriever` (wraps current behavior exactly)
3. Wire into `GamePromptComposer` — lore section uses retriever
4. **No behavior change** — `StaticLoreRetriever` returns everything, same as today

### Phase 2: Keyword Retriever

1. Add `fragments` field to `Lore` model (optional, backwards compatible)
2. Implement `KeywordLoreRetriever` with tag scoring
3. Tag existing low_fantasy lore content (~15 fragments)
4. A/B test via heatmap: show token savings and attention improvement
5. Activate behind feature flag

### Phase 3: Embedding Retriever (if needed)

1. Only if lore corpora grow beyond keyword retrieval's effectiveness
2. Implement `EmbeddingLoreRetriever` with same interface
3. Requires embedding model decision (local vs API)

## Risks and Mitigations

| Risk | Mitigation |
|------|-----------|
| RAG misses relevant lore → narrative inconsistency | `setting_anchor` always present. `StaticLoreRetriever` as fallback. World_state agent tracks `lore_established` for continuity. |
| Keyword tagging is tedious for genre pack authors | Keep tags optional — untagged content falls back to static. Provide a linting tool that warns about untagged fragments. |
| Latency increase from retrieval step | Keyword retrieval is <1ms (in-memory string matching). No latency concern for V1. |
| Over-retrieval wastes budget on marginally relevant lore | Token budget cap (200 tokens default). Diminishing score threshold — don't include low-scoring fragments. |

## Decision Outcome

Implement keyword/tag-based RAG as the V1 approach, integrated via the `LoreRetriever` interface in the prompt composer's lore section slot. Static injection remains the default for genre packs that don't define fragments.
