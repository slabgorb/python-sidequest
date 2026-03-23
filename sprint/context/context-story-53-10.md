---
parent: context-epic-53.md
workflow: trivial
---
# Story 53-10: Seed lore.db from elemental_harmony playtest save — validate with 197 entries

## Business Context

Before the RAG pipeline goes live in Sunday's session (2026-03-22), the lore database must be verified against real game data. The `elemental_harmony/shattered_accord` save at `~/.sidequest/saves/elemental_harmony/shattered_accord/state.json` contains 197 `lore_established` entries from actual play — proper nouns, faction politics, NPC motivations, and world geography that the narrator established turn-by-turn.

This story validates the full pipeline end-to-end: extract → embed → insert → query. If the similarity scores are good and latency is acceptable, the RAG approach is proven. If they're not, this story surfaces that before it's wired into the live game loop.

This is an integration test and validation story, not a feature. The deliverable is a populated `lore.db` and a report of benchmark numbers, not production code changes.

## Technical Guardrails

- **Save file location:** `~/.sidequest/saves/elemental_harmony/shattered_accord/state.json`
- **Entry count:** 197 `lore_established` strings confirmed — assert this count before proceeding.
- **lore.db location:** `~/.sidequest/lore/elemental_harmony/lore.db` (or a test path; document the chosen path clearly).
- **SQLite schema:** Use the schema established by the `LoreIndexWorker` store (53-6). If that schema is not yet defined, define it here as the canonical schema for the project:
  ```sql
  CREATE TABLE IF NOT EXISTS lore_fragments (
      id TEXT PRIMARY KEY,
      content TEXT NOT NULL,
      source TEXT NOT NULL,
      embedding BLOB,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
  );
  ```
- **Embedding model:** For V1 validation, use a local embedding approach (sentence-transformers `all-MiniLM-L6-v2` if available, or a deterministic hash-based stub). The goal is to validate retrieval quality, not to pick the production embedding model. Document which model was used in the validation output.
- **lore_established extraction:** Load `state.json`, extract `state["lore_established"]`, convert each to a `LoreFragment`:
  - `id = "lore_established:" + hashlib.md5(entry.encode()).hexdigest()[:8]`
  - `content = entry`
  - `source = "lore_established"`
- **Genre pack lore chunking:** Also load and chunk the `elemental_harmony` genre pack lore (history, cosmology, factions from `genre_packs/elemental_harmony/lore.yaml` and corpus files in `genre_packs/elemental_harmony/corpus/`). Auto-chunking: split on sentences (~50-100 tokens per chunk). Assign source `"genre_pack:elemental_harmony"`.
- **Corpus files:** `genre_packs/elemental_harmony/corpus/` contains text files by culture (air_nomad.txt, earth_kingdom.txt, etc.). Include these as additional lore fragments — they are relevant background content.
- **Validation queries:** Run at minimum these 4 queries and report top-3 results + cosine similarity scores:
  1. `"water shaping"` — should match elemental_harmony cosmology/water content
  2. `"Won Pyru"` — should match lore_established entries mentioning this NPC
  3. `"Jade Reclamation"` — should match lore_established entries about Jade Reclamation soldiers
  4. `"avatar prophecy"` — should match elemental_harmony lore/corpus content
- **Success criteria:** At least 3 of 4 queries return a relevant fragment in the top-3 results with cosine similarity >= 0.5.
- **Benchmark measurements required:**
  - Total embed time for all fragments (lore_established + genre pack chunks)
  - Per-query latency (average of 4 queries)
  - Final `lore.db` file size in KB
  - Total fragment count inserted
- **Implementation:** A standalone script `scripts/seed_lore_db.py` (not production code, not imported by the main app). Run with `python scripts/seed_lore_db.py` from the repo root.
- **ADR reference:** `docs/adr-rag-lore-retrieval.md` "Option B: Embedding-Based Retrieval" — this story validates that option before committing to it. The ADR notes: "Overkill for the current lore corpus (~2400 words)" — 197 entries plus corpus files will test this assumption.

## Scope Boundaries

**In scope:**
- `scripts/seed_lore_db.py` — one-off script to extract, embed, insert, and query
- SQLite schema definition for `lore_fragments` table
- Validation query output printed to stdout with similarity scores
- Benchmark measurements printed to stdout
- `lore.db` file written to the configured path

**Out of scope:**
- Production wiring of the SQLite store into `LoreIndexWorker` (separate story)
- Choosing or finalizing the embedding model for production
- Re-seeding on every game launch (the script is run once for validation)
- CI/CD integration of this script (not a pytest test)
- Querying via the `LoreRetriever` interface (direct DB query is fine for this validation)

## AC Context

**AC1: 197 lore_established entries are extracted**
- Script loads `state.json`, asserts `len(lore_established) == 197`, and converts all 197 to `LoreFragment` objects.
- If count differs, script prints the actual count and exits with a non-zero status.

**AC2: All fragments embedded and inserted**
- Script completes without error. `lore.db` contains all lore_established fragments plus genre pack chunks.
- `SELECT COUNT(*) FROM lore_fragments` returns >= 197.

**AC3: Validation queries run and output similarity scores**
- All 4 required queries (`"water shaping"`, `"Won Pyru"`, `"Jade Reclamation"`, `"avatar prophecy"`) are run.
- Top-3 results per query are printed to stdout in the format:
  ```
  Query: "Won Pyru"
    [1] (0.87) Won Pyru has traveled widely and is flush with coin from those travels
    [2] (0.74) Won Pyru introduced himself as a merchant from the eastern ports
    [3] (0.61) The Ping Bridge is a known waypoint for merchants like Won Pyru
  ```

**AC4: Success threshold met**
- At least 3 of 4 queries return a relevant fragment in the top-3 with similarity >= 0.5.
- If this threshold is NOT met, the script still completes and prints a FAIL summary with the actual scores.

**AC5: Benchmarks are printed**
- Total embed time (seconds), per-query latency (ms), db file size (KB), fragment count — all printed to stdout at the end of the script.

**AC6: lore.db is written and readable**
- `~/.sidequest/lore/elemental_harmony/lore.db` (or documented path) exists after script completion.
- Can be opened with `sqlite3` and queried directly.

**AC7: Script is idempotent**
- Running the script twice does not duplicate entries. Use `INSERT OR REPLACE INTO lore_fragments` (upsert) keyed on `id`.

## Assumptions

- The playtest save at `~/.sidequest/saves/elemental_harmony/shattered_accord/state.json` is accessible and contains exactly 197 lore_established entries (verified: count is 197 as of 2026-03-23).
- Sample lore_established entries include NPC-specific facts like "Won Pyru has traveled widely and is flush with coin" and "Jade Reclamation soldiers patrol the bridge checkpoint in grey uniforms" — these are the query targets.
- An embedding library (sentence-transformers or similar) is available in the dev environment. If not, the script falls back to TF-IDF cosine similarity for validation purposes (document the fallback clearly).
- `genre_packs/elemental_harmony/corpus/` files (air_nomad.txt, earth_kingdom.txt, fire_nation.txt, etc.) are the primary source of rich elemental_harmony lore. Include all `.txt` files found in that directory.
- The SQLite schema defined here becomes the canonical schema for the `LoreIndexWorker` store — coordinate with 53-6 if it defines a different schema.
- This story's output (validation report + benchmark numbers) will inform whether to proceed with the embedding retriever path or fall back to keyword retrieval as specified in the ADR.
