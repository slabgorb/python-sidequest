# ADR: RAG-Based Lore Retrieval for Game Agent Prompts

**Author:** Architect Agent
**Date:** 2026-03-19 (revised 2026-03-23)
**Status:** Proposed (revised after playtest data)
**Deciders:** Keith, Architect
**Related:** `docs/game-prompt-composer-design.md` (Prompt Composer Design)

## Context

All lore content is statically injected into every agent's system prompt at init time. The low_fantasy genre pack alone contributes ~810 tokens across agents.

**Playtest data (2026-03-22) invalidated the original scale assumptions:**

A single elemental_harmony session generated **197 `lore_established` entries** — player-canonized world facts, NPC details, elemental theory, plot developments, faction intelligence. This was with half the systems broken (tropes, combat agent never triggered). A fully operational session would generate 300-500+ entries.

| Corpus Source | Count | Growth Rate |
|--------------|-------|-------------|
| Static genre pack lore | 15-60 fragments | Fixed per genre |
| `lore_established` (per session) | 200-500 entries | 1-10 per turn |
| `lore_established` (per campaign) | 3,000-5,000 entries | Cumulative |
| Player world-building (Yes, And) | Unbounded | Players canonize locations, NPCs, backstory |

At this scale, static injection is impossible — 5,000 entries would consume the entire context window. The original ADR's keyword/tag approach is also unviable because these entries are generated dynamically during play with no opportunity for manual tagging.

## Decision

Replace static lore injection with **embedding-based retrieval** using local vector search. Skip the keyword/tag V1 — the corpus already exceeds its effective range.

### Key Changes from Original ADR

| Original (2026-03-19) | Revised (2026-03-23) | Why |
|----------------------|---------------------|-----|
| V1: keyword/tag matching | V1: embedding-based retrieval | 200+ dynamic entries can't be manually tagged |
| ~60 fragments estimated | 200-5000+ observed | Playtest data |
| In-memory only | SQLite-vec persistent store | Per-world persistence, survives restarts |
| Batch load at startup | Incremental async indexing | 1-10 writes per turn during play |
| External embedding API (voyage-3) | Local model (sentence-transformers) | No API calls, runs on M3 Max |

## What Stays Static vs. What Moves to RAG

### Stays in System Prompt (always present)

| Content | Why it stays | Est. tokens |
|---------|-------------|-------------|
| `world_name` | Every response needs this | 5 |
| 1-2 sentence `setting_anchor` | Anchors tone and genre truth | 20 |
| Genre tone from `prompts.yaml` | Identity — who this agent is | ~50 |

**Total static lore: ~75 tokens** (down from potentially thousands)

### Moves to RAG (retrieved per-turn)

| Content | Source |
|---------|--------|
| History, cosmology, geography | Genre pack `lore.yaml` (static, embedded at load) |
| Faction details | Genre pack `lore.yaml` (static, embedded at load) |
| Player-established world facts | `lore_established` in game state (dynamic, embedded per-turn) |
| NPC backstories and relationships | `npc_registry` entries (dynamic) |
| Quest context | `quest_log` entries (dynamic) |
| Location details | `points_of_interest` (dynamic) |

## Architecture

### Storage: SQLite-vec

One `lore.db` file per world save, alongside `state.json`:

```
~/.sidequest/saves/{genre}/{world}/
├── state.json
├── lore.db          ← vector index
└── backups/
```

**Why SQLite-vec over LanceDB:**

| Factor | SQLite-vec | LanceDB |
|--------|-----------|---------|
| Small frequent writes | Built for OLTP — single-row inserts are native | Columnar/append-only format, designed for batch |
| Dependency weight | ~2MB extension | ~50MB (pyarrow) |
| Persistence model | Single `.db` file | Directory of files |
| Backup/sharing | Copy one file with the save | Copy a directory |
| Already in ecosystem | Python ships with sqlite3 | New dependency |
| Metadata queries | Full SQL (join lore with metadata) | Custom query API |

### Embedding: sentence-transformers (local)

**Model:** `all-MiniLM-L6-v2` (22MB, 384-dim embeddings)

- Runs locally on M3 Max — no API calls, no network dependency
- Single sentence embed: ~10-30ms on CPU
- Batch embed (500 sentences): ~2-5s
- Cached after first download

### Data Flow

```
┌──────────────────────────────────────────────────────────┐
│                      Game Startup                         │
│                                                          │
│  genre_pack/lore.yaml ──→ chunk into fragments           │
│                            ──→ embed (batch, ~2s)        │
│                            ──→ INSERT into lore.db       │
│                                                          │
│  state.json lore_established ──→ diff against lore.db    │
│                                  ──→ embed new entries   │
│                                  ──→ INSERT into lore.db │
└──────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────┐
│                     During Play                           │
│                                                          │
│  apply_patch(lore_established: [...])                    │
│       │                                                  │
│       ├──→ game state updated (sync, immediate)          │
│       │                                                  │
│       └──→ embed queue (async background)                │
│                 │                                        │
│                 └──→ embed text (~20ms)                   │
│                       └──→ INSERT INTO lore_vec           │
│                                                          │
│  Narrator needs context:                                 │
│       │                                                  │
│       ├──→ embed(player_input + location) (~20ms)        │
│       └──→ SELECT top-k from lore_vec (~1ms)             │
│             └──→ return fragments for prompt              │
└──────────────────────────────────────────────────────────┘
```

### Schema

```sql
CREATE TABLE lore_fragments (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,        -- 'genre_pack' | 'lore_established' | 'npc' | 'quest'
    content TEXT NOT NULL,
    metadata_json TEXT,          -- optional: location, npc_name, quest_id, etc.
    created_at TEXT DEFAULT (datetime('now')),
    token_estimate INTEGER
);

CREATE VIRTUAL TABLE lore_vec USING vec0(
    id TEXT PRIMARY KEY,
    embedding FLOAT[384]        -- all-MiniLM-L6-v2 dimension
);
```

### Retriever Interface

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class LoreFragment:
    id: str
    source: str                 # 'genre_pack' | 'lore_established' | 'npc' | 'quest'
    content: str
    score: float = 0.0          # similarity score from retrieval
    token_estimate: int = 0
    metadata: dict | None = None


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

    @abstractmethod
    async def index(self, fragment: LoreFragment) -> None:
        """Add a fragment to the index. Called during play."""
        ...


class StaticLoreRetriever(LoreRetriever):
    """Current behavior — returns all lore always. Drop-in default."""

    def retrieve(self, player_input, game_state, agent_name, budget_tokens=200):
        return self._all_fragments

    async def index(self, fragment):
        self._all_fragments.append(fragment)


class EmbeddingLoreRetriever(LoreRetriever):
    """Embedding-based retrieval via SQLite-vec."""

    def __init__(self, db_path: Path, model_name: str = "all-MiniLM-L6-v2"):
        self._db = sqlite3.connect(str(db_path))
        self._model = SentenceTransformer(model_name)
        self._ensure_schema()

    def retrieve(self, player_input, game_state, agent_name, budget_tokens=200):
        query = self._build_query_text(player_input, game_state)
        embedding = self._model.encode(query)
        rows = self._search(embedding, top_k=10)
        return self._select_within_budget(rows, budget_tokens)

    async def index(self, fragment):
        embedding = self._model.encode(fragment.content)
        self._insert(fragment, embedding)
```

The composer doesn't know or care which retriever it's using. `StaticLoreRetriever` is the default when no `lore.db` exists.

### Async Embedding Queue

Writes during play must not block the game loop:

```python
class LoreIndexWorker:
    """Background worker that embeds and indexes new lore entries."""

    def __init__(self, retriever: EmbeddingLoreRetriever):
        self._retriever = retriever
        self._queue: asyncio.Queue[LoreFragment] = asyncio.Queue()

    async def enqueue(self, fragment: LoreFragment) -> None:
        await self._queue.put(fragment)

    async def run(self) -> None:
        """Process queue forever. Started as asyncio.create_task at game init."""
        while True:
            fragment = await self._queue.get()
            try:
                await self._retriever.index(fragment)
            except Exception:
                logger.warning("Failed to index lore fragment: %s", fragment.id)
            self._queue.task_done()
```

Integration with `apply_patch`: when `lore_established` grows, the orchestrator pushes new entries to the worker queue. The embedding (~20ms) and insert (~1ms) happen in the background. The fragment is available for retrieval on the next turn.

## Composer Integration

The `GamePromptComposer` lore section becomes a dynamic slot:

```python
# In GamePromptComposer._get_lore()

def _get_lore(self, player_input: str, game_state: GameState, agent_name: str) -> str:
    if self._lore_retriever is None:
        # Fallback: static injection (current behavior)
        from sidequest.genre.lore import format_lore_context
        return format_lore_context(self._genre_pack.lore)

    fragments = self._lore_retriever.retrieve(
        player_input=player_input,
        game_state=game_state,
        agent_name=agent_name,
        budget_tokens=200,
    )
    if not fragments:
        return ""

    lines = ["[LORE — retrieved for this scene]"]
    for f in fragments:
        lines.append(f"- {f.content}")
    return "\n".join(lines)
```

**Note:** `_get_lore()` signature changes to accept `player_input` and `game_state`. This is a breaking change to the internal API but not to the public interface — the composer already has both values in `compose_system_prompt()`.

## Token Budget Analysis

### Current Cost (Static — all lore injected)

```
Per agent (narrator):
  Genre pack lore:      ~185 tokens
  lore_established:     NOT INJECTED (too large)

  Problem: lore_established is ignored because it would add
  ~3,000-8,000 tokens of accumulated world facts.
  The narrator has no memory of what players established.
```

### With RAG (Dynamic — relevant fragments only)

```
Per agent per turn:
  Static setting anchor:     ~75 tokens (always present)
  Retrieved fragments (5-8): ~100-200 tokens (relevant only)
  Total:                     ~175-275 tokens

What changed:
  - Narrator now has access to ALL 5,000+ lore entries
  - But only sees the 5-8 most relevant per turn
  - lore_established is finally searchable — the narrator
    remembers what players said 50 turns ago
```

### Attention Quality

More important than savings: retrieved lore is **relevant** lore. When the player mentions Won Pyru, the narrator gets Won Pyru's backstory and teaching style — not the full history of the Sundering. The attention valley carries signal instead of noise.

## Genre Pack Migration

### Current format (`lore.yaml`) — unchanged, still works:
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

### Enhanced format (`lore.yaml`) — optional `setting_anchor`:
```yaml
world_name: "The Shattered Reach"
setting_anchor: >-
  A post-civil-war frontier where petty lords, merchant
  cartels, and dying magic vie for control of a fractured land.

# Existing fields auto-chunked into fragments at load time
history: >-
  Three generations ago...
cosmology: >-
  The gods, if they ever existed...
```

**Backwards compatibility:** If `setting_anchor` is absent, the retriever generates one from `world_name` + first sentence of `history`. Existing genre packs work unchanged.

**Auto-chunking:** The existing `history`, `cosmology`, `geography`, and `factions` fields are automatically split into fragments (by paragraph or entry) and embedded at load time. No manual `fragments` field needed — the old format is the input, the vector index is the output.

## Migration Path

### Phase 1: Retriever Interface + SQLite-vec Store

1. Add `sqlite-vec` dependency
2. Define `LoreRetriever` ABC, `LoreFragment` dataclass
3. Implement `StaticLoreRetriever` (wraps current behavior exactly)
4. Implement `EmbeddingLoreRetriever` with SQLite-vec backend
5. Wire into `GamePromptComposer` — lore section uses retriever
6. **Default: `StaticLoreRetriever`** — no behavior change until opted in

### Phase 2: Index Population + Background Worker

1. Auto-chunk genre pack lore fields into fragments at load time
2. Embed and insert static fragments into `lore.db` on game start
3. Implement `LoreIndexWorker` async queue
4. Wire `apply_patch` to push `lore_established` additions to worker
5. Add `setting_anchor` field to `Lore` model (optional)

### Phase 3: Activation + Tuning

1. Switch default retriever to `EmbeddingLoreRetriever`
2. Tune top-k and token budget per agent
3. Add retrieval metadata to heatmap for observability
4. Test with elemental_harmony campaign save (197 entries)

## Risks and Mitigations

| Risk | Mitigation |
|------|-----------|
| RAG misses relevant lore → narrative inconsistency | `setting_anchor` always present. Current-turn `lore_established` entries are still in game state context (world_state agent sees them). RAG supplements, doesn't replace. |
| Embedding model adds startup latency (~5s first load) | Model cached after first download. Startup embed of genre pack is ~2s for 60 fragments — acceptable. Show loading indicator. |
| sqlite-vec not available on all platforms | Pure Python fallback: numpy cosine similarity on in-memory arrays. Same interface, no native extension needed. |
| Embedding drift on long campaigns (early lore less relevant) | Token budget naturally prioritizes by similarity. Add optional recency boost: recent entries get +0.1 to similarity score. |
| `lore_established` entries are noisy (some are trivial) | World state agent already curates what goes into `lore_established`. Trust the upstream filter. Add minimum similarity threshold (0.3) to avoid injecting irrelevant fragments. |
| Multiple concurrent writes during fast play | SQLite handles concurrent writes with WAL mode. Async queue serializes embeds. No contention. |

## Dependencies

| Package | Size | Purpose |
|---------|------|---------|
| `sentence-transformers` | ~200MB (with model) | Local embedding |
| `sqlite-vec` | ~2MB | Vector similarity in SQLite |

**Total new dependency footprint: ~202MB** (mostly the embedding model, downloaded once and cached).

## Decision Outcome

Implement embedding-based RAG as the V1 approach, backed by SQLite-vec for persistent per-world storage and sentence-transformers for local embedding. The `LoreRetriever` interface supports future backend swaps without changing the composer integration. Static injection remains the default fallback for environments where the embedding model isn't available.
