# E48: Custom Client: Cross-Platform & Distribution -- Epic Context

## 1. Epic Overview

Epic 48 makes the custom game client deliverable to players. Today the client runs in a development venv on Keith's Mac. After this epic, players on Windows gaming PCs can download a single `.exe`, double-click it, and connect to the game.

**Cross-platform is not a nice-to-have.** Keith runs macOS (M3 Max); all players run Windows 10+ PCs with NVIDIA GPUs. Both platforms must ship. This epic covers the full distribution pipeline:

1. **Windows client build** — PyInstaller bundle for Windows x64, CI pipeline to produce it.
2. **macOS client build** — PyInstaller bundle for Apple Silicon (Keith's own client build).
3. **First-run asset download** — genre pack audio files (50-200MB) download automatically from the game server via HTTP on first connect, while character creation runs in the background.

The client is outbound-only on player machines — no firewall ports to open, no IT involvement needed.

### What "Done" Looks Like

- `sidequest-client.exe` runs on a fresh Windows 10+ machine with no Python installed.
- `SideQuest.app` runs on Keith's M3 Max from a PyInstaller bundle.
- Player launches client, connects to server URL, and genre pack audio downloads automatically before they need it.
- Build artifacts are produced reproducibly by CI (GitHub Actions).

## 2. Dependencies

### Hard Dependencies

| Dependency | File/Epic | Status | Why |
|---|---|---|---|
| PySide6 client shell | Epic 42 | Must exist | PyInstaller bundles the client application |
| Local audio pipeline (client-side) | Epic 44 | Must exist | Audio files need to exist before client tries to play them |
| Genre pack HTTP server endpoint | `sidequest/server/app.py` | Must exist | Client downloads from server on connect |
| `pyproject.toml` client dependencies declared | `pyproject.toml` | Must exist | PyInstaller reads from installed package |

### Downstream Dependents

| Who | What They Need |
|---|---|
| All players | Windows build from 48-1 before first real session |
| Keith (host) | macOS build from 48-2 (optional — can run from venv, but bundled is cleaner) |
| Client first-run flow | 48-3 must land before players hit missing audio on first connect |

### External Dependencies

| Dependency | Details |
|---|---|
| GitHub Actions | CI/CD for automated Windows builds (cross-compile from macOS runner or Windows runner) |
| PyInstaller | `pip install pyinstaller` — no special licensing |
| PortAudio (Windows) | Bundled via `sounddevice` wheel; verify inclusion in spec file |
| Qt WebEngine binaries | Bundled by PyInstaller's PySide6 hook; large (~150MB) |
| Cloudflare Tunnel | Server-side only — client just connects to the tunnel URL |

## 3. Design Decisions

### 3.1. PyInstaller, Not cx_Freeze or Nuitka

PyInstaller is the standard for Python desktop app distribution. It has first-class PySide6 hooks (via `pyinstaller-hooks-contrib`), well-documented patterns for bundling audio libraries, and a large community for troubleshooting. cx_Freeze lacks PySide6 maturity; Nuitka adds compile complexity for marginal benefit at this scale.

### 3.2. One-File Mode Off — Directory Bundle

PyInstaller's `--onefile` mode is convenient but slower to start (extracts to temp dir on each launch). For a game client, startup latency matters. Use `--onedir` (default) — produces a directory with all binaries. Distribution: zip the directory, players unzip and run the `.exe`.

### 3.3. Windows Build via GitHub Actions Windows Runner

Cross-compiling Python apps between platforms is unreliable. Build Windows artifacts on a Windows runner (`windows-latest`). macOS artifacts on a macOS runner (`macos-latest` with Apple Silicon). Both triggered by the same workflow on `main` branch push or manual dispatch.

### 3.4. First-Run Download: HTTP from Game Server, Not CDN

Genre pack audio files live on Keith's server (M3 Max). The server already serves them via HTTP (part of Epic 50's `GameServer`). On first connect, the client checks a manifest (`/assets/manifest.json`), diffs against local cache, and downloads missing files. Downloads happen in a background thread so character creation can proceed simultaneously.

Cache location: platform-appropriate app data dir (`%APPDATA%\SideQuest\` on Windows, `~/Library/Application Support/SideQuest/` on macOS).

### 3.5. TTS Models Bundled; Whisper Downloaded on First Use

Piper TTS (~50MB per voice) bundles with the installer — voice narration works out of the box. XTTS/Kokoro (~1-2GB) are optional and download on first use if selected. Whisper STT (~1.5GB large model) downloads on first push-to-talk use, with a progress dialog. On Windows, Whisper uses CPU (`faster-whisper` / CTranslate2) or CUDA if an NVIDIA GPU is detected.

### 3.6. No Auto-Update in MVP

Auto-update (Sparkle, custom HTTP check) adds complexity. MVP: download link. Keith updates the link when there's a new build. Players download and replace.

## 4. Story Breakdown

| Story | Points | Priority | Description |
|---|---|---|---|
| 48-1 | 3 | P1 | Windows PyInstaller build and CI pipeline |
| 48-2 | 2 | P1 | macOS PyInstaller build |
| 48-3 | 2 | P1 | First-run genre pack asset download over HTTP |

**Total: 7 points**

48-1 is the critical story — players are on Windows. 48-2 is lower risk (same Python, same PyInstaller, native platform). 48-3 can be worked in parallel with 48-1 and 48-2.

## 5. Risk & Mitigation

| Risk | Severity | Mitigation |
|---|---|---|
| PySide6 + QWebEngineView binary size | High | Expected ~250-400MB bundled. Acceptable for a desktop game client. Document in player setup notes. |
| PortAudio DLL missing on Windows | High | Verify `sounddevice` wheel includes PortAudio. If not, include `libportaudio.dll` explicitly in PyInstaller spec `binaries`. |
| Windows Defender flags unsigned `.exe` | Medium | Known PyInstaller issue. Workaround: instruct players to allow through SmartScreen. Long-term: code signing certificate (future). |
| mlx-whisper is macOS/Metal only | High | On Windows, substitute `faster-whisper` (CTranslate2 backend). Conditional import by platform in `whisper_transcriber.py` — or a separate `WindowsWhisperTranscriber`. |
| First-run download blocked by Windows firewall | Low | Client connects to Cloudflare Tunnel URL (HTTPS). Outbound 443 is always open on gaming PCs. |
| QWebEngine sandbox on Windows | Medium | PyInstaller may need `--noupx` and `QtWebEngineProcess.exe` included. Test on a clean Windows VM. |
| CI Windows runner cost | Low | GitHub Actions free tier includes Windows runner minutes. Monitor usage. |

## 6. Testing Strategy

**Story 48-1 (Windows build):**
- CI workflow produces `sidequest-client-windows-x64.zip` artifact on every run.
- Smoke test: launch the bundled `.exe` on a clean Windows 10 VM, reach the connect screen, confirm no missing DLL errors.
- Verify `sounddevice`, PySide6, and QWebEngineView all function.

**Story 48-2 (macOS build):**
- CI workflow produces `SideQuest-macos-arm64.zip` artifact.
- Smoke test: launch on M3 Mac, reach the connect screen.
- Verify Metal-accelerated Whisper works from bundle.

**Story 48-3 (asset download):**
- Unit tests: `AssetManager.check_manifest()` correctly identifies missing files; download is skipped when files are current; partial download resumes on retry.
- Integration test: spin up a local HTTP server with a mock manifest, connect the client, verify files land in the correct cache directory.
- Edge case: server unreachable — client proceeds without audio, logs a warning, does not crash.
