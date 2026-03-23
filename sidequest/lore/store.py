"""SQLite-vec backed lore store for semantic search over game lore."""

from __future__ import annotations

import asyncio
import json
import sqlite3
import struct
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Union

import sqlite_vec

from sidequest.lore.models import LoreFragment

EMBEDDING_DIM = 384


def _serialize_embedding(embedding: list[float]) -> bytes:
    """Pack a float list into a binary blob for sqlite-vec."""
    return struct.pack(f"{len(embedding)}f", *embedding)


class LoreStore:
    """SQLite-vec backed store for lore fragments with vector search."""

    def __init__(self, db_path: Union[str, Path]) -> None:
        self._db_path = Path(db_path)
        self._conn: sqlite3.Connection | None = None
        self._lock = threading.Lock()

    async def open(self) -> None:
        """Open database connection and create schema."""
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._open_sync)

    def _open_sync(self) -> None:
        if not self._db_path.parent.exists():
            raise FileNotFoundError(
                f"Parent directory does not exist: {self._db_path.parent}"
            )

        conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)

        conn.execute("PRAGMA journal_mode=WAL")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS lore_fragments (
                id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                content TEXT NOT NULL,
                token_estimate INTEGER NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            )
        """)

        conn.execute(f"""
            CREATE VIRTUAL TABLE IF NOT EXISTS lore_vec
            USING vec0(+id TEXT, embedding float[{EMBEDDING_DIM}] distance_metric=cosine)
        """)

        conn.commit()
        self._conn = conn

    async def close(self) -> None:
        """Close the database connection."""
        if self._conn is not None:
            conn = self._conn
            self._conn = None
            conn.close()

    async def __aenter__(self) -> LoreStore:
        await self.open()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()

    def _ensure_open(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("LoreStore is closed")
        return self._conn

    async def insert(self, fragment: LoreFragment, embedding: list[float]) -> None:
        """Insert or update a lore fragment with its embedding."""
        if len(embedding) != EMBEDDING_DIM:
            raise ValueError(
                f"Expected embedding of dimension {EMBEDDING_DIM}, got {len(embedding)}"
            )
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._insert_sync, fragment, embedding)

    def _insert_sync(self, fragment: LoreFragment, embedding: list[float]) -> None:
        with self._lock:
            self._insert_sync_inner(fragment, embedding)

    def _insert_sync_inner(self, fragment: LoreFragment, embedding: list[float]) -> None:
        conn = self._ensure_open()
        now = datetime.now(timezone.utc).isoformat()

        conn.execute(
            """
            INSERT INTO lore_fragments (id, source, content, token_estimate, metadata_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                source=excluded.source,
                content=excluded.content,
                token_estimate=excluded.token_estimate,
                metadata_json=excluded.metadata_json,
                created_at=excluded.created_at
            """,
            (
                fragment.id,
                fragment.source,
                fragment.content,
                fragment.token_estimate,
                json.dumps(fragment.metadata),
                now,
            ),
        )

        # vec0 doesn't support ON CONFLICT — delete then insert
        conn.execute("DELETE FROM lore_vec WHERE id=?", (fragment.id,))
        conn.execute(
            "INSERT INTO lore_vec(id, embedding) VALUES (?, ?)",
            (fragment.id, _serialize_embedding(embedding)),
        )

        conn.commit()

    async def search(
        self,
        embedding: list[float],
        top_k: int = 5,
        threshold: float = 0.0,
    ) -> list[tuple[LoreFragment, float]]:
        """Search for similar lore fragments by vector similarity."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None, self._search_sync, embedding, top_k, threshold
        )

    def _search_sync(
        self,
        embedding: list[float],
        top_k: int,
        threshold: float,
    ) -> list[tuple[LoreFragment, float]]:
        with self._lock:
            return self._search_sync_inner(embedding, top_k, threshold)

    def _search_sync_inner(
        self,
        embedding: list[float],
        top_k: int,
        threshold: float,
    ) -> list[tuple[LoreFragment, float]]:
        conn = self._ensure_open()

        rows = conn.execute(
            """
            SELECT v.id, v.distance
            FROM lore_vec v
            WHERE v.embedding MATCH ? AND k=?
            ORDER BY v.distance
            """,
            (_serialize_embedding(embedding), top_k),
        ).fetchall()

        if not rows:
            return []

        # Fetch fragment data in a second query
        ids = [r[0] for r in rows]
        distance_map = {r[0]: r[1] for r in rows}
        placeholders = ",".join("?" * len(ids))
        frag_rows = conn.execute(
            f"""
            SELECT id, source, content, token_estimate, metadata_json
            FROM lore_fragments
            WHERE id IN ({placeholders})
            """,
            ids,
        ).fetchall()

        results: list[tuple[LoreFragment, float]] = []
        for frag_row in frag_rows:
            frag_id, source, content, token_estimate, metadata_json = frag_row
            distance = distance_map[frag_id]
            similarity = 1.0 - distance
            if similarity < threshold:
                continue
            fragment = LoreFragment(
                id=frag_id,
                source=source,
                content=content,
                token_estimate=token_estimate,
                metadata=json.loads(metadata_json),
            )
            results.append((fragment, similarity))

        # Sort by descending similarity
        results.sort(key=lambda x: x[1], reverse=True)
        return results
