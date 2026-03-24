---
parent: context-epic-58.md
workflow: tdd
---
# Story 58-8: Game lobby — server presents available saves and genre packs, client picks on connect

## Business Context

The game lobby is where players connect and make two critical decisions: which saved game to load and which genre pack to play in. The server must enumerate available saves (from 58-7's SessionManager) and installed genre packs, present them to the client, and handle the user's selection.

This story delivers the lobby API and server-side logic. Client UI (React) is out of scope (Epic 57 boundary).

**Prerequisites:** 58-2 (lazy genre binding), 58-7 (session manager with list_saves)

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/game/session.py` | **REFERENCE** — Use SessionManager.list_saves(), current session tracking |
| `sidequest/genre/loader.py` | **REFERENCE** — Use GenrePackLoader.list_available() to enumerate installed genres |
| `sidequest/orchestrator.py` | **ADD** — Lobby endpoints (list_saves, list_genres, select_save, select_genre) |
| Tests | **CREATE** — `tests/test_game_lobby.py` with happy path + error cases |

### Lobby API

The Orchestrator exposes lobby state + actions:

```python
# List available saves
def get_available_saves() -> List[SaveInfo]:
    """Returns list of all saves with metadata (genre, character, last_played)"""
    return self.session_manager.list_saves()

# List installed genre packs
def get_available_genres() -> List[GenrePackInfo]:
    """Returns list of installed genres with metadata (name, description, author)"""
    return self.genre_loader.list_available()

# Select save for current session
def select_save(save_id: str) -> SessionResult:
    """Load save, switch session, bind genre, return state + recap"""
    # 1. SessionManager.switch_session(save_id)
    # 2. Extract genre from save metadata
    # 3. bind_genre(genre_pack)
    # 4. Return SessionResult with current state

# Select genre for new game
def select_genre(genre_slug: str) -> GenrePackInfo:
    """Validate genre exists, bind it, store for new game creation"""
    # 1. Validate genre_slug exists in installed packs
    # 2. bind_genre(genre_pack)
    # 3. Return GenrePackInfo for confirmation
```

### Lobby Flow (Happy Path)

```
1. Client connects → transport layer calls get_available_saves() + get_available_genres()
2. Server returns JSON lists of saves and genres
3. Client displays lobby UI (out of scope)
4. User picks save OR picks genre for new game
5. Client sends select_save(save_id) OR select_genre(genre_slug)
6. Server switches session, binds genre, returns SessionResult (state, recap, etc.)
7. Game loop begins
```

### Save Directory Integration

The save index (from 58-7) includes genre metadata:

```json
{
  "saves": [
    {
      "id": "low_fantasy/default",
      "genre": "low_fantasy",
      "character_name": "Aldric",
      "last_played": "2026-03-24T12:00:00Z",
      "playtime_seconds": 3600
    },
    {
      "id": "mutant_wasteland/my_campaign",
      "genre": "mutant_wasteland",
      "character_name": "Rad-Roach",
      "last_played": "2026-03-20T15:30:00Z",
      "playtime_seconds": 7200
    }
  ]
}
```

### Genre Pack Enumeration

GenrePackLoader (from Epic 56) already has:
- `list_available()` → discovers all genre packs in `genre_packs/` directory
- Returns `GenrePackInfo` with name, description, author, slug

Use it directly.

### Critical Constraints

- `bind_genre()` (58-2) must be called before returning to client after genre selection
- `list_saves()` must handle missing saves gracefully (first-time player)
- Cannot select a save from a genre that isn't installed (validate at selection)
- Lobby should NOT initialize expensive pipelines (audio, TTS) — that happens on first turn
- Genre selection persists for the session; switching genres requires full session switch (not mid-game)

## Scope Boundaries

**In scope:**
- Lobby API endpoints in Orchestrator
- List saves + genres integration
- Save selection flow with bind_genre()
- Genre selection flow
- Error handling (save not found, genre not installed, corrupt save)
- Tests for happy path + error cases

**Out of scope:**
- React UI (Epic 57)
- New game character creation (covered in existing CharacterBuilder)
- Multiplayer lobby (MultiplayerSession is separate)
- Save deletion / management (future work)

## AC Context

1. `Orchestrator.get_available_saves()` returns list from SessionManager with genre, character name, last played
2. `Orchestrator.get_available_genres()` returns list of installed genres from GenrePackLoader
3. `Orchestrator.select_save(save_id)` loads save, binds genre, returns SessionResult
4. `Orchestrator.select_genre(genre_slug)` validates and binds genre, persists for new game creation
5. All validation errors are clear and actionable (missing save, uninstalled genre, etc.)
6. Tests verify full lobby flow: list → select save, list → select genre
7. No new dependencies introduced (uses existing SessionManager + GenrePackLoader)
