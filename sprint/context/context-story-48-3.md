---
parent: 48-context.md
workflow: tdd
---
# Story 48-3: First-run genre pack asset download over HTTP

## Business Context

Genre pack audio files — background music tracks, SFX, ambient loops — are 50-200MB per pack and live on Keith's server. Players' bundled clients don't include them (too large to bundle per genre). On first connect, the client needs to download them automatically before the session starts.

The experience: player connects, character creation begins, genre pack audio downloads in the background. By the time the opening narration plays, the tracks are ready. No manual setup, no "copy this folder" instructions.

## Technical Guardrails

- **Create:** `sidequest/client/asset_manager.py` — `AssetManager` class.
  - `check_manifest(server_url: str) -> AssetManifest` — HTTP GET `{server_url}/assets/manifest.json`
  - `download_missing(manifest: AssetManifest, cache_dir: Path, progress_cb=None)` — downloads files not in local cache; calls progress callback with `(filename, bytes_downloaded, total_bytes)` per file.
  - `get_cache_dir() -> Path` — returns platform-appropriate dir: `%APPDATA%\SideQuest\assets\` on Windows, `~/Library/Application Support/SideQuest/assets/` on macOS.
  - Downloads are verified by file size or SHA256 hash from manifest.
  - Partial downloads are safe to resume (write to `.part` file, rename on completion).

- **Create/Modify:** `sidequest/server/app.py` — add a static HTTP endpoint at `/assets/manifest.json` and `/assets/{filename}`.
  - `manifest.json` format: `{"genre": "low_fantasy", "version": "1.0", "files": [{"path": "music/combat.mp3", "size": 1234567, "sha256": "abc..."}]}`
  - Files served from `genre_packs/{genre}/audio/` directory.

- **Modify:** `sidequest/client/connection.py` (or `app.py`) — after WebSocket connect, trigger `AssetManager.download_missing()` in a background `asyncio` task. The client does not block character creation or connection on this download.

- **Pattern:** Use `aiohttp.ClientSession` for async downloads (already a dependency from Epic 41). Write to a temp `.part` file, rename to final path on success. `pathlib.Path` for all path operations.

## Scope Boundaries

**In scope:**
- `AssetManager` class with manifest check and download
- Server-side `/assets/` HTTP endpoint and `manifest.json`
- Background download triggered on connect (non-blocking)
- Platform-appropriate cache directory
- File size or SHA256 verification
- Progress logging (no UI progress bar required in MVP — log to console/debug)
- Graceful failure: server unreachable or download fails → log warning, continue without audio

**Out of scope:**
- UI progress bar or download notification (post-MVP UX polish)
- Incremental genre pack updates (full re-download if version mismatch)
- Whisper model download (separate concern — triggered on first push-to-talk)
- TTS model download (Piper bundled; XTTS/Kokoro out of scope for this story)
- Serving from CDN (server serves directly for MVP)

## AC Context

1. **Manifest endpoint works:** HTTP GET `{server_url}/assets/manifest.json` returns a JSON document listing all audio files for the active genre pack, including their paths and sizes.

2. **Missing files download:** `AssetManager.download_missing()` downloads files listed in the manifest that are absent from the local cache directory. After the call, the files exist at the expected cache paths.

3. **Already-present files skipped:** Files already in the cache with matching sizes are not re-downloaded. A second call to `download_missing()` with the same manifest completes immediately.

4. **Non-blocking:** The download is triggered in a background task after WebSocket connect. The client's main UI (character creation, narrative view) remains responsive while the download proceeds.

5. **Server unreachable — no crash:** If `manifest.json` returns a network error or 404, `AssetManager` logs a warning and returns an empty manifest. `AudioMixer` falls back to silence gracefully (existing behavior).

6. **Correct cache directory:** On Windows, files land in `%APPDATA%\SideQuest\assets\`. On macOS, in `~/Library/Application Support/SideQuest/assets/`. The directories are created if they don't exist.

7. **Partial download safety:** If the process is killed mid-download, the incomplete `.part` file is not treated as a valid cached file. On the next launch, the download resumes from the beginning (or is restarted).

## Assumptions

- The server's `aiohttp` application already serves static files from a `StaticResource` — the assets endpoint follows the same pattern.
- Genre pack audio files are in `genre_packs/{genre}/audio/` on the server.
- The `AudioMixer` client-side already has a mechanism to locate audio files by path — `AssetManager` provides the local cache path to that mechanism.
- SHA256 verification is preferred but size-only verification is acceptable for MVP (easier to implement, sufficient for a 4-player group with trusted server).
