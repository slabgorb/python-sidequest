---
parent: 48-context.md
workflow: tdd
---
# Story 48-1: Windows PyInstaller build and CI pipeline

## Business Context

All players are on Windows gaming PCs. Before a single session can happen with the custom client, they need a runnable `.exe`. This story produces that artifact and the CI pipeline that regenerates it reliably whenever the client code changes.

The Windows build is the hardest of the three builds: PySide6's QWebEngineView bundles a Chromium binary, `sounddevice` requires PortAudio DLLs, and Windows Defender flags unsigned executables. Getting this right once in CI means every future build is automatic.

## Technical Guardrails

- **Create:** `sidequest/client/sidequest-client.spec` — PyInstaller spec file for the Windows client.
  - Entry point: `sidequest/client/cli.py`
  - Include: PySide6 hooks (via `pyinstaller-hooks-contrib`), QtWebEngineProcess, all DLLs from `sounddevice`
  - Mode: `--onedir` (not `--onefile`) for faster startup
  - Target: Windows x64

- **Create:** `.github/workflows/build-client-windows.yml` — GitHub Actions workflow.
  - Trigger: push to `main`, manual dispatch (`workflow_dispatch`)
  - Runner: `windows-latest`
  - Steps: checkout, setup Python 3.11, install dependencies, run PyInstaller, upload artifact as `sidequest-client-windows-x64.zip`

- **Modify:** `pyproject.toml` — add `pyinstaller` and `pyinstaller-hooks-contrib` to `[project.optional-dependencies]` under a `dist` extra. Add `faster-whisper` as a Windows-compatible Whisper backend.

- **Create:** `sidequest/discord/windows_whisper.py` (or handle in `whisper_transcriber.py`) — on Windows, `mlx_whisper` is unavailable (Metal only). Use `faster-whisper` (CTranslate2) as the backend. The transcription interface (`transcribe(audio) -> Transcript`) must be identical so callers don't branch on platform.

- **Pattern:** Platform detection via `sys.platform == "win32"` at import time. Prefer a factory function `create_transcriber()` that returns the correct implementation.

## Scope Boundaries

**In scope:**
- PyInstaller `.spec` file for Windows
- GitHub Actions workflow producing the zip artifact
- `faster-whisper` integration for Windows STT
- Verified: client launches on Windows, reaches connect screen, QWebEngineView renders, audio device enumerated
- `pyproject.toml` `dist` extra

**Out of scope:**
- Code signing (future — SmartScreen workaround documented in README)
- Auto-update mechanism
- macOS build (Story 48-2)
- First-run asset download (Story 48-3)
- CUDA acceleration on Windows (optional post-MVP: falls back to CPU)

## AC Context

1. **Artifact produced by CI:** The GitHub Actions workflow completes successfully on `main` and uploads `sidequest-client-windows-x64.zip` as a build artifact.

2. **Launches on clean Windows:** The `.exe` inside the zip launches on a Windows 10 machine with no Python installed. No "missing DLL" or "missing module" errors on startup.

3. **Connect screen renders:** The QWebEngineView-based narrative panel loads and renders HTML without errors. The connect/URL entry screen is visible.

4. **Audio device enumerated:** `sounddevice.query_devices()` returns at least one device when called from within the bundle. (Verifiable via debug log on startup.)

5. **Whisper available on Windows:** `create_transcriber()` on Windows returns a `faster-whisper`-backed transcriber. `transcriber.transcribe(audio, user_id=0)` returns a `Transcript` object. Model downloads on first call (acceptable — covered by Story 48-3's download UX pattern).

6. **macOS unaffected:** The existing macOS dev workflow (`pip install -e .`) and `mlx_whisper`-based `WhisperTranscriber` continue to work. The platform branch is invisible to callers.

## Assumptions

- The PySide6 client shell (Epic 42) is complete and `sidequest/client/cli.py` exists as the entry point.
- `pyinstaller-hooks-contrib` provides PySide6 + QtWebEngine hooks that handle Chromium binary inclusion automatically.
- Players have internet access to download the Whisper model on first push-to-talk use (not bundled — too large).
- GitHub Actions `windows-latest` runner has sufficient disk space for the PySide6/Chromium bundle (~400MB working space).
